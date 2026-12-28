"""길드원의 AI 앱이 붙는 MCP 서버 (Streamable HTTP · 상태 없음).

- 주소: {사이트}/api/mcp — 로그인은 api/mcp_auth.py(OAuth), 수정 규칙은 api/data_edits.py
- 2026-07-28 규격(요청마다 _meta)과 그 전 규격(initialize)을 둘 다 받는다.
- 도구는 조회와 '제안'뿐이다. 승인·되돌리기는 관리자 페이지에만 있고 MCP 로는 할 수 없다.
"""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from typing import Any, Optional
from urllib.parse import parse_qsl, urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from api import data_edits as de
from api import mcp_auth as auth
from api.admin_auth import _client_ip
from api.routes.auth import _site_base, current_user_id, refresh_guild_member
from crawler.db import get_connection

router = APIRouter()
well_known = APIRouter()

MODERN = "2026-07-28"
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26")
VERSIONS = [MODERN, *LEGACY]
META = "io.modelcontextprotocol/"
MAX_BODY = 64 * 1024
MAX_TEXT = 24_000
CALLS_PER_MINUTE = 60
REGISTERS_PER_HOUR = 30
NO_STORE = {"Cache-Control": "no-store"}
SERVER_INFO = {"name": "maple-db", "title": "추억길드 메랜DB", "version": "1.0.0"}
INSTRUCTIONS = (
    "추억길드의 메이플랜드(빅뱅 전 메이플스토리) 데이터베이스입니다. 답은 이 사이트의 값으로 하고 다른 버전의 메이플 지식으로 채우지 마세요. "
    "드롭 확률은 공식 공개값이 아니라 참고값입니다. 수정은 제안으로만 접수되고 운영자가 승인해야 반영됩니다. "
    "제안은 사용자가 게임이나 공지에서 직접 확인했다고 말한 내용만 넣고, 근거를 모르면 먼저 물어보세요. "
    "기억이나 추측으로 수치·근거·링크를 만들지 마세요. 제안하기 전에 search 와 get_info 로 번호와 지금 값을 확인하고, "
    "무엇을 어떻게 바꿀지 사용자에게 보여 준 뒤 확인을 받으세요."
)


def _ensure() -> None:
    try:
        conn = get_connection()
        try:
            auth.ensure_tables(conn)
        finally:
            conn.close()
    except Exception:
        pass


_ensure()


def _db(fn, *args, **kwargs):
    conn = get_connection()
    try:
        return fn(conn, *args, **kwargs)
    finally:
        conn.close()


def _resource() -> str:
    return f"{_site_base()}/api/mcp"


# ── 횟수 제한 ────────────────────────────────────────────
_hits: dict[tuple, deque] = {}
_hits_lock = threading.Lock()


def _allow(key: tuple, limit: int, window: int) -> bool:
    now = time.time()
    with _hits_lock:
        if len(_hits) > 5000:
            for old in [k for k, v in _hits.items() if not v or now - v[-1] > 3600]:
                del _hits[old]
        seen = _hits.setdefault(key, deque())
        while seen and now - seen[0] > window:
            seen.popleft()
        if len(seen) >= limit:
            return False
        seen.append(now)
        return True


async def _body(request: Request) -> bytes:
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_BODY:
            raise HTTPException(status_code=413, detail="요청이 너무 큽니다.")
    return bytes(data)


# ── 로그인 (OAuth) ───────────────────────────────────────
@well_known.get("/.well-known/oauth-protected-resource")
@well_known.get("/.well-known/oauth-protected-resource/api/mcp")
def protected_resource():
    return {"resource": _resource(), "authorization_servers": [_site_base()], "scopes_supported": [auth.SCOPE],
            "bearer_methods_supported": ["header"], "resource_name": SERVER_INFO["title"]}


@well_known.get("/.well-known/oauth-authorization-server")
def authorization_server():
    base = _site_base()
    return {
        "issuer": base, "authorization_endpoint": f"{base}/api/oauth/authorize", "token_endpoint": f"{base}/api/oauth/token",
        "registration_endpoint": f"{base}/api/oauth/register", "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"], "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"], "scopes_supported": [auth.SCOPE],
        "authorization_response_iss_parameter_supported": True,
    }


def _oauth_error(e: auth.OAuthError) -> JSONResponse:
    return JSONResponse({"error": e.code, "error_description": e.message}, status_code=e.status, headers=NO_STORE)


@router.post("/oauth/register")
async def register(request: Request):
    if not _allow(("register", _client_ip(request)), REGISTERS_PER_HOUR, 3600):
        return _oauth_error(auth.OAuthError("temporarily_unavailable", "Too many registrations.", 429))
    try:
        data = json.loads(await _body(request))
    except ValueError:
        return _oauth_error(auth.OAuthError("invalid_client_metadata", "Body must be JSON."))
    try:
        return JSONResponse(await run_in_threadpool(_db, auth.register, data), status_code=201, headers=NO_STORE)
    except auth.OAuthError as e:
        return _oauth_error(e)


@router.get("/oauth/authorize")
def authorize(request: Request):
    try:
        url = _db(auth.start, dict(request.query_params), _site_base(), _resource())
    except auth.OAuthError as e:
        raise HTTPException(status_code=e.status, detail=e.message)
    return RedirectResponse(url, status_code=302, headers=NO_STORE)


@router.post("/oauth/token")
async def token(request: Request):
    try:
        form = dict(parse_qsl((await _body(request)).decode("utf-8")))
        return JSONResponse(await run_in_threadpool(_db, auth.token, form, _resource()), headers=NO_STORE)
    except UnicodeDecodeError:
        return _oauth_error(auth.OAuthError("invalid_request", "Body must be form-encoded."))
    except auth.OAuthError as e:
        return _oauth_error(e)


def _guild_user(request: Request) -> int:
    uid = current_user_id(request)
    refresh_guild_member(uid)
    try:
        return _db(de.require_guild_member, uid)
    except de.EditError as e:
        raise HTTPException(status_code=e.status, detail=e.message)


class AnswerBody(BaseModel):
    allow: bool


@router.get("/oauth/requests/{request_id}")
def request_info(request_id: str):
    try:
        return JSONResponse(_db(auth.describe, request_id), headers=NO_STORE)
    except auth.OAuthError as e:
        raise HTTPException(status_code=e.status, detail=e.message)


@router.post("/oauth/requests/{request_id}")
def request_answer(request_id: str, body: AnswerBody, request: Request):
    uid = _guild_user(request)
    try:
        return JSONResponse({"redirect": _db(auth.answer, request_id, uid, body.allow, _site_base())}, headers=NO_STORE)
    except auth.OAuthError as e:
        raise HTTPException(status_code=e.status, detail=e.message)


@router.get("/mcp-connections")
def connections(request: Request):
    return {"url": _resource(), "connections": _db(auth.connections, _guild_user(request))}


@router.delete("/mcp-connections/{grant_id}")
def disconnect(grant_id: int, request: Request):
    uid = current_user_id(request)
    if uid is None:
        raise HTTPException(status_code=401, detail="디스코드 로그인이 필요합니다.")
    _db(auth.disconnect, uid, grant_id)
    return {"ok": True}


# ── 도구 ─────────────────────────────────────────────────
_KINDS = {"item": "아이템", "mob": "몬스터", "map": "맵", "quest": "퀘스트"}
_PATHS = {"item": "items", "mob": "mobs", "map": "maps", "quest": "quests", "npc": "npcs", "skill": "skills"}
_INT = {"type": "integer"}
_EVIDENCE = {
    "evidence_type": {"type": "string", "enum": list(de.EVIDENCE_TYPES),
                      "description": "notice=공식 공지(링크 필수), ingame=게임 화면에서 확인, measured=직접 잡아 센 실측, other=기타 자료"},
    "evidence": {"type": "string", "minLength": 10, "maxLength": 500,
                 "description": "사용자가 말한 확인 방법. 언제 어디서 무엇을 봤는지 한국어로 적는다. 지어내지 않는다."},
    "evidence_url": {"type": "string", "description": "공지·글·영상 링크. 사용자가 준 것만 넣는다."},
}


def _tool(name: str, title: str, description: str, properties: dict, required: list[str], read_only: bool) -> dict:
    return {"name": name, "title": title, "description": description,
            "inputSchema": {"type": "object", "properties": properties, "required": required, "additionalProperties": False},
            "annotations": {"title": title, "readOnlyHint": read_only, "destructiveHint": False,
                            "idempotentHint": read_only, "openWorldHint": False}}


TOOLS = [
    _tool("search", "사이트 검색", "아이템·몬스터·맵·NPC·퀘스트·스킬을 이름으로 찾아 번호와 주소를 돌려준다.",
          {"query": {"type": "string", "minLength": 1, "maxLength": 60, "description": "한국어 이름이나 이름의 일부"},
           "type": {"type": "string", "enum": list(_PATHS)}}, ["query"], True),
    _tool("get_info", "상세 정보", "번호로 상세 정보를 본다. 몬스터는 능력치·드롭·출현 맵, 아이템은 수치·드롭 몬스터가 나온다.",
          {"type": {"type": "string", "enum": list(_KINDS)}, "id": _INT}, ["type", "id"], True),
    _tool("propose_drop", "드롭 수정 제안",
          "드롭을 추가·삭제하거나 실측 확률을 올리자고 제안한다. 바로 바뀌지 않고 운영자가 승인하면 반영된다. "
          "확률은 직접 잡아 센 기록(잡은 수·나온 수)으로만 낸다.",
          {"action": {"type": "string", "enum": ["add", "remove", "measured_rate"]},
           "mob_id": _INT, "item_id": _INT,
           "kills": {**_INT, "minimum": de.MIN_KILLS, "description": "잡은 마리 수. measured_rate 에 필수, add 에는 있으면 넣는다."},
           "drops": {**_INT, "minimum": 1, "description": "그동안 나온 개수"}, **_EVIDENCE},
          ["action", "mob_id", "item_id", "evidence_type", "evidence"], False),
    _tool("propose_stats", "수치 수정 제안",
          "몬스터 능력치나 장비 아이템 수치를 고치자고 제안한다. 바로 바뀌지 않고 운영자가 승인하면 반영된다. 바꿀 칸만 넣는다.",
          {"type": {"type": "string", "enum": ["mob", "item"]}, "id": _INT,
           "changes": {"type": "object", "minProperties": 1, "additionalProperties": _INT, "description":
                       "칸 이름과 새 값. mob: " + ", ".join(f"{k}({v[0]})" for k, v in de.MOB_FIELDS.items())
                       + " / item: " + ", ".join(f"{k}({v[0]})" for k, v in de.ITEM_FIELDS.items())}, **_EVIDENCE},
          ["type", "id", "changes", "evidence_type", "evidence"], False),
    _tool("my_proposals", "내 제안 보기", "내가 낸 수정 제안과 검토 결과를 최근 것부터 본다.", {}, [], True),
    _tool("withdraw_proposal", "제안 취소", "검토를 기다리는 내 제안을 취소한다.", {"id": _INT}, ["id"], False),
]
_TOOL_MAP = {t["name"]: t for t in TOOLS}


def _url(kind: str, entity_id: int) -> str:
    return f"{_site_base()}/{_PATHS[kind]}/{entity_id}"


def _pick(row: dict, *keys: str) -> dict:
    return {k: row[k] for k in keys if row.get(k) not in (None, "", [], {})}


def _drop_line(row: dict, entity_id: int, name: str, mob_id: int, item_id: int) -> dict:
    from api.drop_rates import rate_text
    return {"id": entity_id, "name": name, "rate": rate_text(row, mob_id, item_id), **({"unverified": True} if row.get("unverified") else {})}


def _best_name(row: dict) -> Optional[str]:
    names = {n["source"]: n["name_en"] for n in row.get("names_en") or []}
    return names.get("mapleland-current") or names.get("kms") or row.get("name_kr") or row.get("name")


def _get_info(kind: str, entity_id: int) -> dict:
    from api.routes.items import get_item
    from api.routes.maps import get_map
    from api.routes.mobs import get_mob
    from api.routes.quests import get_quest
    out: dict[str, Any] = {"type": kind, "id": entity_id, "url": _url(kind, entity_id)}
    if kind == "mob":
        data = get_mob(entity_id)
        mob = data["mob"]
        out |= {"name": _best_name(mob), "is_boss": bool(mob.get("is_boss")), "stats": {k: mob.get(k) for k in de.MOB_FIELDS}}
        out["drops"] = [_drop_line(d, d["id"], d.get("name_kr") or d["name"], entity_id, d["id"]) for d in data["drops"]]
        out["maps"] = [_pick(m, "id", "name_kr", "name", "spawn_count") for m in data["spawn_maps"]]
    elif kind == "item":
        data = get_item(entity_id)
        item, block = data["item"], data["item"].get("mapleland") or {}
        out |= {"name": block.get("name_kr") or _best_name(item), **_pick(item, "category", "subcategory")}
        if block.get("stats") is not None:
            values = de._item_values(block)
            out["stats"] = {k: v for k, v in values.items() if v}
            out["jobs"] = block.get("jobs") or "공용"
            out |= _pick(block, "attack_speed", "description")
        out["dropped_by"] = [_drop_line(d, d["mob_id"], d.get("mob_name_kr") or d["mob_name"], d["mob_id"], entity_id) for d in data["dropped_by"]]
    elif kind == "map":
        data = get_map(entity_id)
        row = data["map"]
        out |= {"name": row.get("name_kr") or row.get("name"), **_pick(row, "region_kr")}
        out["monsters"] = [_pick(m, "mob_id", "mob_name_kr", "mob_name", "level", "spawn_count") for m in data.get("monsters", [])]
        out["npcs"] = [_pick(n, "id", "name_kr", "name") for n in data.get("npcs", [])]
    else:
        quest = get_quest(entity_id)
        quest = quest.get("quest", quest)
        out |= _pick(quest, "name", "level_req", "area", "npc_start", "npc_end", "quest_conditions", "exp_reward", "meso_reward",
                     "item_reward", "description")
    return out


def _call_tool(name: str, args: dict, user: dict) -> Any:
    uid = user["user_id"]
    if name == "search":
        from api.routes.search import search
        query = str(args.get("query") or "").strip()[:60]
        kind = args.get("type")
        rows = search(q=query, type=kind, page=1, per_page=20)["results"]
        rows = [{"type": r["entity_type"], "id": r["entity_id"], "name": r.get("name_kr") or r["name"], "url": _url(r["entity_type"], r["entity_id"])}
                for r in rows if r["entity_type"] in _PATHS]
        return {"results": rows, **({} if rows else {"message": "찾지 못했습니다. 이름을 줄여서 다시 찾아보세요."})}
    if name == "get_info":
        return _get_info(args["type"], int(args["id"]))
    if name == "my_proposals":
        return {"proposals": _db(de.mine, uid, 20)}
    if name == "withdraw_proposal":
        return _db(de.withdraw, uid, int(args["id"]))
    data = {k: v for k, v in args.items() if k not in ("action", "type")}
    if name == "propose_drop":
        data["kind"] = {"add": "drop_add", "remove": "drop_remove", "measured_rate": "drop_rate"}[args["action"]]
    else:
        data["kind"] = f"{args['type']}_stats"
    proposal = _db(de.submit, uid, data, "mcp", user["client_name"])
    return {"message": "제안을 접수했습니다. 아직 반영되지 않았고 운영자가 승인하면 바뀝니다. 화면 사진이 있으면 사이트의 내 제안에서 붙일 수 있습니다.",
            "review_url": f"{_site_base()}/edits", "proposal": proposal}


def _check_args(tool: dict, args: Any) -> Optional[str]:
    schema = tool["inputSchema"]
    if not isinstance(args, dict):
        return "arguments 는 객체여야 합니다."
    missing = [k for k in schema["required"] if args.get(k) in (None, "")]
    if missing:
        return "빠진 값: " + ", ".join(missing)
    unknown = [str(k)[:40] for k in args if k not in schema["properties"]]
    if unknown:
        return "모르는 값: " + ", ".join(unknown[:5])
    for key, value in args.items():
        spec = schema["properties"][key]
        if spec.get("type") == "integer" and (isinstance(value, bool) or not isinstance(value, int) or abs(value) > 2**53):
            return f"{key} 는 정수여야 합니다."
        if spec.get("type") == "string" and not isinstance(value, str):
            return f"{key} 는 글자여야 합니다."
        if "enum" in spec and value not in spec["enum"]:
            return f"{key} 는 {', '.join(spec['enum'])} 중 하나여야 합니다."
    return None


def _run_tool(name: str, args: Any, user: dict) -> dict:
    def text(value: str, error: bool = False) -> dict:
        return {"content": [{"type": "text", "text": value}], "isError": error}
    problem = _check_args(_TOOL_MAP[name], args)
    if problem:
        return text(problem, True)
    if not _allow(("call", user["user_id"]), CALLS_PER_MINUTE, 60):
        return text("잠깐 동안 너무 많이 불렀습니다. 1분 뒤에 다시 시도해 주세요.", True)
    try:
        result = json.dumps(_call_tool(name, args, user), ensure_ascii=False)
    except de.EditError as e:
        return text(e.message, True)
    except HTTPException as e:
        return text("사이트에 없는 번호입니다. search 로 다시 확인해 주세요." if e.status_code == 404 else "지금은 조회할 수 없습니다.", True)
    except Exception as e:
        print(f"[mcp] {name} 오류: {e!r}")
        return text("처리하지 못했습니다. 잠시 뒤 다시 시도해 주세요.", True)
    if len(result) > MAX_TEXT:
        result = result[:MAX_TEXT] + "… (길어서 잘림 — 전체는 사이트 주소에서 확인)"
    return text(result)


# ── 규격 ─────────────────────────────────────────────────
def _rpc_error(rid: Any, code: int, message: str, status: int, data: Any = None) -> JSONResponse:
    error = {"code": code, "message": message, **({"data": data} if data is not None else {})}
    return JSONResponse({"jsonrpc": "2.0", "id": rid, "error": error}, status_code=status, headers=NO_STORE)


def _unauthorized() -> JSONResponse:
    pointer = f"{_site_base()}/.well-known/oauth-protected-resource/api/mcp"
    return JSONResponse({"error": "invalid_token", "error_description": "Sign in required."}, status_code=401,
                        headers={**NO_STORE, "WWW-Authenticate": f'Bearer resource_metadata="{pointer}", scope="{auth.SCOPE}"'})


def _origin_ok(origin: Optional[str]) -> bool:
    if not origin:
        return True
    try:
        host = urlsplit(origin).hostname
    except ValueError:
        return False
    return origin == _site_base() or host in auth.REDIRECT_HOSTS or host in auth.LOOPBACK


def _handle(message: Any, headers: dict[str, str], bearer: str) -> Response:
    user = _db(auth.verify, bearer) if bearer else None
    if not user:
        return _unauthorized()
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return _rpc_error(None, -32600, "Send one JSON-RPC request per POST.", 400)
    method, rid = message["method"], message.get("id")
    params = message.get("params") if message.get("params") is not None else {}
    if not isinstance(params, dict):
        return _rpc_error(rid, -32602, "params must be an object.", 400)
    if "id" not in message:
        return Response(status_code=202)
    if isinstance(rid, bool) or not isinstance(rid, (str, int)):
        return _rpc_error(None, -32600, "Invalid id.", 400)

    meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
    header_version = headers.get("mcp-protocol-version")
    version = meta.get(META + "protocolVersion")
    modern = version is not None or header_version == MODERN
    if modern:
        if version is None or not isinstance(meta.get(META + "clientCapabilities"), dict):
            return _rpc_error(rid, -32602, "Missing required _meta fields.", 400)
        named = params.get("name") if method == "tools/call" else None
        if header_version != version or headers.get("mcp-method") != method or (named is not None and headers.get("mcp-name") != named):
            return _rpc_error(rid, -32020, "Request headers do not match the body.", 400)
    asked = version if modern else header_version
    if (asked != MODERN) if modern else (asked is not None and asked not in LEGACY and method != "initialize"):
        return _rpc_error(rid, -32022, "Unsupported protocol version", 400, {"supported": VERSIONS, "requested": asked})

    cache = {"ttlMs": 300_000, "cacheScope": "private"} if modern else {}
    capabilities = {"tools": {}}
    if method == "initialize" and not modern:
        wanted = params.get("protocolVersion")
        result = {"protocolVersion": wanted if wanted in LEGACY else LEGACY[0], "capabilities": capabilities,
                  "serverInfo": SERVER_INFO, "instructions": INSTRUCTIONS}
    elif method == "ping" and not modern:
        result = {}
    elif method == "server/discover" and modern:
        result = {"supportedVersions": VERSIONS, "capabilities": capabilities, "instructions": INSTRUCTIONS, **cache}
    elif method == "tools/list":
        result = {"tools": TOOLS, **cache}
    elif method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str) or name not in _TOOL_MAP:
            return _rpc_error(rid, -32602, "Unknown tool.", 400 if modern else 200)
        refresh_guild_member(user["user_id"])
        try:
            _db(de.require_guild_member, user["user_id"])
            result = _run_tool(name, params.get("arguments") or {}, user)
        except de.EditError as e:
            result = {"content": [{"type": "text", "text": e.message}], "isError": True}
    else:
        return _rpc_error(rid, -32601, "Method not found", 404 if modern else 200)
    if modern:
        result = {"resultType": "complete", "_meta": {META + "serverInfo": SERVER_INFO}, **result}
    return JSONResponse({"jsonrpc": "2.0", "id": rid, "result": result}, headers=NO_STORE)


@router.post("/mcp")
async def mcp_endpoint(request: Request):
    if not _origin_ok(request.headers.get("origin")):
        return _rpc_error(None, -32600, "Origin not allowed.", 403)
    scheme, _, bearer = (request.headers.get("authorization") or "").partition(" ")
    if scheme.lower() != "bearer" or not bearer.strip():
        return _unauthorized()
    raw = await _body(request)
    try:
        message = json.loads(raw)
    except ValueError:
        return _rpc_error(None, -32700, "Parse error", 400)
    return await run_in_threadpool(_handle, message, {k.lower(): v for k, v in request.headers.items()}, bearer.strip())


@router.get("/mcp")
@router.delete("/mcp")
def mcp_no_stream():
    return Response(status_code=405, headers={"Allow": "POST"})
