"""MCP 연결용 로그인(OAuth 2.1) — AI 앱이 길드원 대신 사이트를 쓸 수 있게 허락받는 절차.

흐름: 앱 등록(register) → 허락 요청(authorize) → 사이트의 /mcp/approve 에서 디스코드 로그인한 길드원이 허용
      → 앱이 코드를 토큰으로 교환(token). PKCE(S256) 필수, 코드는 한 번만 쓴다.
- 토큰·코드는 해시만 저장한다. 접근 토큰 1시간, 갱신 토큰 60일이고 갱신할 때마다 새로 바꾼다.
- 돌려보낼 주소는 아는 AI 앱과 내 컴퓨터(loopback)만 받는다. 남의 주소로 코드가 새지 않게 하려는 제한이다.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import sqlite3
import time
from typing import Optional
from urllib.parse import urlencode, urlsplit

SCOPE = "guild"
ACCESS_TTL = 60 * 60
REFRESH_TTL = 60 * 60 * 24 * 60
REQUEST_TTL = 10 * 60
CODE_TTL = 5 * 60
REFRESH_GRACE = 60            # 응답을 못 받은 앱이 옛 갱신 토큰을 다시 보내는 것을 봐주는 시간
MAX_GRANTS = 10               # 한 사람이 동시에 둘 수 있는 연결
MAX_CLIENTS = 5000
REDIRECT_HOSTS = {"claude.ai", "claude.com", "chatgpt.com"}
LOOPBACK = {"localhost", "127.0.0.1", "::1"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS mcp_clients (
    client_id TEXT PRIMARY KEY, name TEXT NOT NULL, redirect_uris TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS mcp_requests (
    id_hash TEXT PRIMARY KEY, client_id TEXT NOT NULL, redirect_uri TEXT NOT NULL, state TEXT,
    challenge TEXT NOT NULL, expires_at INTEGER NOT NULL, user_id INTEGER, code_hash TEXT
);
CREATE INDEX IF NOT EXISTS idx_mcp_requests_code ON mcp_requests(code_hash);
CREATE TABLE IF NOT EXISTS mcp_grants (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, client_id TEXT NOT NULL, client_name TEXT NOT NULL,
    access_hash TEXT NOT NULL, access_expires INTEGER NOT NULL,
    refresh_hash TEXT NOT NULL, refresh_expires INTEGER NOT NULL,
    old_refresh_hash TEXT, rotated_at INTEGER,
    created_at INTEGER NOT NULL, last_used_at INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_mcp_grants_access ON mcp_grants(access_hash);
CREATE INDEX IF NOT EXISTS idx_mcp_grants_user ON mcp_grants(user_id);
"""


class OAuthError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def ensure_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def is_loopback(uri: str) -> bool:
    return (urlsplit(uri).hostname or "") in LOOPBACK


def _valid_redirect(uri: object) -> bool:
    if not isinstance(uri, str) or len(uri) > 500 or re.search(r"[\s\\\x00-\x1f\x7f]", uri):
        return False
    try:
        parts = urlsplit(uri)
        parts.port  # 잘못된 포트면 ValueError
    except ValueError:
        return False
    if parts.fragment or parts.username is not None or parts.password is not None:
        return False
    if parts.hostname in LOOPBACK:
        return parts.scheme == "http"
    return parts.scheme == "https" and parts.hostname in REDIRECT_HOSTS and parts.port in (None, 443)


def _same_redirect(registered: str, given: str) -> bool:
    if registered == given:
        return True
    # 내 컴퓨터에서 도는 앱은 켤 때마다 포트가 달라진다(RFC 8252 7.3)
    a, b = urlsplit(registered), urlsplit(given)
    return a.hostname in LOOPBACK and (a.scheme, a.hostname, a.path, a.query) == (b.scheme, b.hostname, b.path, b.query)


def register(conn, data: object) -> dict:
    data = data if isinstance(data, dict) else {}
    uris = data.get("redirect_uris")
    if not isinstance(uris, list) or not 1 <= len(uris) <= 10 or not all(_valid_redirect(u) for u in uris):
        raise OAuthError("invalid_redirect_uri", "Only Claude, ChatGPT, and loopback redirect URIs are accepted.")
    name = re.sub(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", "", str(data.get("client_name") or "")).strip()[:60] or "이름 없는 앱"
    now = int(time.time())
    # 연결까지 가지 않은 등록은 하루 뒤 지운다
    conn.execute("""DELETE FROM mcp_clients WHERE created_at < ? AND client_id NOT IN (SELECT client_id FROM mcp_grants)
                    AND client_id NOT IN (SELECT client_id FROM mcp_requests WHERE expires_at > ?)""", (now - 86400, now))
    if conn.execute("SELECT COUNT(*) FROM mcp_clients").fetchone()[0] >= MAX_CLIENTS:
        conn.commit()
        raise OAuthError("temporarily_unavailable", "Too many registrations. Try again later.", 503)
    client_id = "mlc_" + secrets.token_urlsafe(18)
    conn.execute("INSERT INTO mcp_clients VALUES (?,?,?,?)", (client_id, name, json.dumps(uris), now))
    conn.commit()
    return {"client_id": client_id, "client_id_issued_at": now, "client_name": name, "redirect_uris": uris,
            "token_endpoint_auth_method": "none", "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"], "scope": SCOPE}


def _with_query(uri: str, issuer: str, **params) -> str:
    query = urlencode({k: v for k, v in {**params, "iss": issuer}.items() if v is not None})
    return f"{uri}{'&' if urlsplit(uri).query else '?'}{query}"


def _same_resource(value: Optional[str], resource: str) -> bool:
    return not value or value.rstrip("/") == resource


def start(conn, params: dict, issuer: str, resource: str) -> str:
    """허락 요청을 저장하고 다음에 보낼 주소를 돌려준다. 앱·주소가 틀리면 그 주소로는 보내지 않는다."""
    client = conn.execute("SELECT * FROM mcp_clients WHERE client_id=?", (params.get("client_id") or "",)).fetchone()
    if not client:
        raise OAuthError("invalid_client", "등록되지 않은 앱입니다. AI 앱에서 연결을 지우고 다시 추가해 주세요.")
    uri = params.get("redirect_uri") or ""
    if not _valid_redirect(uri) or not any(_same_redirect(u, uri) for u in json.loads(client["redirect_uris"])):
        raise OAuthError("invalid_request", "앱이 등록한 주소와 돌아갈 주소가 다릅니다.")
    state = params.get("state")
    error = None
    if params.get("response_type") != "code":
        error = "unsupported_response_type"
    elif params.get("code_challenge_method") != "S256" or not re.fullmatch(r"[A-Za-z0-9_-]{43}", params.get("code_challenge") or ""):
        error = "invalid_request"
    elif not _same_resource(params.get("resource"), resource):
        error = "invalid_target"
    elif state and len(state) > 2000:
        error, state = "invalid_request", None
    if error:
        return _with_query(uri, issuer, error=error, state=state)
    now = int(time.time())
    conn.execute("DELETE FROM mcp_requests WHERE expires_at < ?", (now,))
    request_id = secrets.token_urlsafe(24)
    conn.execute("INSERT INTO mcp_requests (id_hash, client_id, redirect_uri, state, challenge, expires_at) VALUES (?,?,?,?,?,?)",
                 (_hash(request_id), client["client_id"], uri, state, params["code_challenge"], now + REQUEST_TTL))
    conn.commit()
    return f"{issuer}/mcp/approve?request={request_id}"


def _pending(conn, request_id: str):
    row = conn.execute(
        """SELECT r.*, c.name FROM mcp_requests r JOIN mcp_clients c ON c.client_id=r.client_id
           WHERE r.id_hash=? AND r.expires_at > ? AND r.code_hash IS NULL""", (_hash(request_id), int(time.time()))).fetchone()
    if not row:
        raise OAuthError("invalid_request", "시간이 지났거나 이미 처리된 요청입니다. AI 앱에서 다시 연결해 주세요.", 404)
    return row


def describe(conn, request_id: str) -> dict:
    row = _pending(conn, request_id)
    return {"client_name": row["name"], "redirect_host": urlsplit(row["redirect_uri"]).hostname, "loopback": is_loopback(row["redirect_uri"])}


def answer(conn, request_id: str, uid: int, allow: bool, issuer: str) -> str:
    """uid 는 길드원 확인을 마친 사람이어야 한다."""
    row = _pending(conn, request_id)
    if not allow:
        conn.execute("DELETE FROM mcp_requests WHERE id_hash=?", (row["id_hash"],))
        conn.commit()
        return _with_query(row["redirect_uri"], issuer, error="access_denied", state=row["state"])
    code = secrets.token_urlsafe(32)
    done = conn.execute("UPDATE mcp_requests SET user_id=?, code_hash=?, expires_at=? WHERE id_hash=? AND code_hash IS NULL",
                        (uid, _hash(code), int(time.time()) + CODE_TTL, row["id_hash"])).rowcount
    conn.commit()
    if not done:
        raise OAuthError("invalid_request", "이미 처리된 요청입니다.", 409)
    return _with_query(row["redirect_uri"], issuer, code=code, state=row["state"])


def _tokens() -> tuple[str, str]:
    return "mla_" + secrets.token_urlsafe(32), "mlr_" + secrets.token_urlsafe(32)


def _token_response(access: str, refresh: str) -> dict:
    return {"access_token": access, "token_type": "Bearer", "expires_in": ACCESS_TTL, "refresh_token": refresh, "scope": SCOPE}


def token(conn, form: dict, resource: str) -> dict:
    if not _same_resource(form.get("resource"), resource):
        raise OAuthError("invalid_target", "Unknown resource.")
    kind = form.get("grant_type")
    if kind not in ("authorization_code", "refresh_token"):
        raise OAuthError("unsupported_grant_type", "Use authorization_code or refresh_token.")
    conn.execute("BEGIN IMMEDIATE")
    try:
        result, error = (_exchange if kind == "authorization_code" else _refresh)(conn, form)
        conn.commit()   # 거절할 때도 코드 폐기·연결 해제는 남긴다
    except Exception:
        conn.rollback()
        raise
    if error:
        raise OAuthError("invalid_grant", error)
    return result


def _exchange(conn, form: dict) -> tuple[Optional[dict], Optional[str]]:
    now = int(time.time())
    row = conn.execute(
        """SELECT r.*, c.name FROM mcp_requests r JOIN mcp_clients c ON c.client_id=r.client_id WHERE r.code_hash=?""",
        (_hash(form.get("code") or ""),)).fetchone()
    if not row:
        return None, "Unknown or used code."
    conn.execute("DELETE FROM mcp_requests WHERE id_hash=?", (row["id_hash"],))
    verifier = form.get("code_verifier") or ""
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    if (row["expires_at"] <= now or row["client_id"] != form.get("client_id") or row["redirect_uri"] != form.get("redirect_uri")
            or not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}", verifier) or not secrets.compare_digest(challenge, row["challenge"])):
        return None, "Code does not match this request."
    access, refresh = _tokens()
    conn.execute("DELETE FROM mcp_grants WHERE refresh_expires < ?", (now,))
    conn.execute(
        """INSERT INTO mcp_grants (user_id, client_id, client_name, access_hash, access_expires, refresh_hash, refresh_expires, created_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (row["user_id"], row["client_id"], row["name"], _hash(access), now + ACCESS_TTL, _hash(refresh), now + REFRESH_TTL, now))
    conn.execute("DELETE FROM mcp_grants WHERE user_id=? AND id NOT IN (SELECT id FROM mcp_grants WHERE user_id=? ORDER BY id DESC LIMIT ?)",
                 (row["user_id"], row["user_id"], MAX_GRANTS))
    return _token_response(access, refresh), None


def _refresh(conn, form: dict) -> tuple[Optional[dict], Optional[str]]:
    now, given = int(time.time()), _hash(form.get("refresh_token") or "")
    row = conn.execute("SELECT * FROM mcp_grants WHERE (refresh_hash=? OR old_refresh_hash=?) AND client_id=?",
                       (given, given, form.get("client_id") or "")).fetchone()
    if not row or row["refresh_expires"] < now:
        return None, "Refresh token is no longer valid."
    if row["refresh_hash"] != given and now - (row["rotated_at"] or 0) > REFRESH_GRACE:
        # 이미 바꾼 토큰이 다시 왔다 = 새어 나갔을 수 있다 → 연결을 끊는다
        conn.execute("DELETE FROM mcp_grants WHERE id=?", (row["id"],))
        return None, "Refresh token was already used."
    access, refresh = _tokens()
    conn.execute("""UPDATE mcp_grants SET access_hash=?, access_expires=?, old_refresh_hash=?, refresh_hash=?, refresh_expires=?, rotated_at=?
                    WHERE id=?""", (_hash(access), now + ACCESS_TTL, given, _hash(refresh), now + REFRESH_TTL, now, row["id"]))
    return _token_response(access, refresh), None


def verify(conn, access: str) -> Optional[dict]:
    now = int(time.time())
    row = conn.execute("SELECT id, user_id, client_name, last_used_at FROM mcp_grants WHERE access_hash=? AND access_expires > ?",
                       (_hash(access), now)).fetchone()
    if not row:
        return None
    if now - (row["last_used_at"] or 0) > 300:
        conn.execute("UPDATE mcp_grants SET last_used_at=? WHERE id=?", (now, row["id"]))
        conn.commit()
    return dict(row)


def connections(conn, uid: int) -> list[dict]:
    rows = conn.execute("SELECT id, client_name, created_at, last_used_at FROM mcp_grants WHERE user_id=? AND refresh_expires > ? ORDER BY id DESC",
                        (uid, int(time.time())))
    return [dict(r) for r in rows]


def disconnect(conn, uid: int, grant_id: int) -> None:
    conn.execute("DELETE FROM mcp_grants WHERE id=? AND user_id=?", (grant_id, uid))
    conn.commit()
