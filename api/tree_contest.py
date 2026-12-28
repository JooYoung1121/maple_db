"""추억길드 크리스마스 트리 꾸미기 콘테스트 — 규칙·저장 로직 (FastAPI 비의존, 테스트 용이).

운영진 제안(2026-12-20) 규칙
1. 1등상: 운영진(안산 삼총사)이 시조 21개 준비 (12/21 길드 공지로 20→21개)
2. 팀전만 · 3인 이상 · 팀 참가비 시조 1개 → 모인 참가비를 2등 60% · 3등 40%
3. 팀 신청 12/21(월) ~ 12/22(화) 23:59 — 팀장이 슈쇼슈에게 게임 택배로 참가비·팀명·구성 전달
   트리 꾸미기 ~ 12/24(목) 23시, 팀당 트리 이미지 1장(추가·교체 없음), 투표 ~ 12/25(금) 23:59
4. 운영진(안산사람들)은 참가하지 않음
5. 투표는 길드원 1인 1회, 자기 팀에는 투표 불가
6~8. 사이트에서 투표, 팀 이름·구성원 공개, 투표 내용은 비공개

사이트 구현 원칙
- 모든 참여(닉네임 등록·팀·투표)는 디스코드 로그인 + 길드 서버 멤버(users.guild_member=1)만.
- 게임 닉네임은 디스코드 계정에 1:1로 묶는다(대회 안에서 닉네임 중복 불가).
- 이미지는 한 번 제출하면 확정(교체는 관리자 초기화로만). 제출 후에는 팀 구성도 잠근다.
- 누가 누구에게 투표했는지는 어떤 API로도 내보내지 않는다. 득표수는 투표 마감 뒤에만 공개하고,
  투표 중에는 관리자 화면(admin_view의 tally)에서만 볼 수 있다.
- 테이블은 모두 유저 데이터 — SEED_TABLES에 넣지 않는다.
"""
from __future__ import annotations

import json
import math
import secrets
import sqlite3
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from typing import Optional

KST = timezone(timedelta(hours=9))
CONTEST = "xmas-tree-2026"
# 같은 엔진으로 여러 길드 이벤트를 돌린다(api/guild_contests.py). 테이블의 contest 열이 이벤트 키다.
_CONTEST: ContextVar[str] = ContextVar("tree_contest_key", default=CONTEST)
# 관리자가 '종료'한 이벤트 — 일정이 남아 있어도 참가·투표를 닫고 결과를 공개한다.
_ENDED: ContextVar[bool] = ContextVar("tree_contest_ended", default=False)


def _cur() -> str:
    return _CONTEST.get()


@contextmanager
def use_contest(key: str, ended: bool = False):
    """이 블록 안의 모든 조회·저장을 해당 이벤트 키로 한다."""
    token = _CONTEST.set(key)
    ended_token = _ENDED.set(ended)
    try:
        yield
    finally:
        _ENDED.reset(ended_token)
        _CONTEST.reset(token)

MAX_IMAGE_BYTES = 4 * 1024 * 1024
IMAGE_SIGNATURES = {
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
}
DEFAULT_SETTINGS = {
    "team_deadline": "2026-12-22T23:59:59",    # 팀 만들기 · 팀 들어가기 마감(참가 신청 기간)
    "submit_deadline": "2026-12-24T23:00:00",  # 이미지 제출 · 팀 구성 마감
    "vote_open": "2026-12-21T00:00:00",
    "vote_close": "2026-12-25T23:59:59",       # 이 시각까지 투표 가능(포함)
    "team_min": 3,
    "entry_fee": 1,                            # 팀당 시조 개수
    "first_prize": "시조 21개",
    "organizers": [],                          # 참가 불가 게임 닉네임(운영진)
    # 아래 문구는 관리자 화면에서 바로 고친다(배포 없이 안내문 수정).
    "host_label": "안산 삼총사",               # 운영진 이름(1등 상품 준비 · 참가 불가)
    "fee_note": "팀 구성을 마치면 팀장이 슈쇼슈(보마)에게 게임 택배로 참가비 시조 1개와 팀 이름 · 팀 구성을 보내 주세요. 받으면 신청 완료입니다.",
    "notice": "",                              # 공지 본문(투표·참가 방법 페이지 맨 위, 비우면 숨김)
    "features": {"teams": True, "image": True, "vote": True, "fee": True},
    "rules": "",                               # 규칙(한 줄에 하나). 트리 콘테스트는 화면에 고정 규칙이 있어 비워 둔다.
}
FEATURES = ("teams", "image", "vote", "fee")
# 관리자 화면에서 새로 만드는 이벤트의 기본값(만들 때 날짜·문구를 함께 받는다).
GENERIC_DEFAULTS = {
    **DEFAULT_SETTINGS,
    "first_prize": "",
    "entry_fee": 0,
    "organizers": [],
    "host_label": "운영진",
    "fee_note": "",
    "notice": "",
    "rules": "",
    "features": {"teams": True, "image": True, "vote": True, "fee": False},
}
TEXT_LIMITS = {"host_label": 20, "fee_note": 300, "notice": 3000, "first_prize": 40, "rules": 3000}
PUBLIC_SETTINGS = ("team_deadline", "submit_deadline", "vote_open", "vote_close", "team_min",
                   "first_prize", "entry_fee", "host_label", "fee_note", "notice", "features", "rules")
SETTING_TYPES = {
    "team_deadline": str, "submit_deadline": str, "vote_open": str, "vote_close": str,
    "team_min": int, "entry_fee": int, "first_prize": str, "organizers": list,
    "host_label": str, "fee_note": str, "notice": str, "rules": str, "features": dict,
}


class ContestError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def ensure_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS tree_contest_settings (
            contest TEXT NOT NULL, key TEXT NOT NULL, value TEXT,
            PRIMARY KEY (contest, key)
        );
        CREATE TABLE IF NOT EXISTS tree_contest_people (
            contest TEXT NOT NULL, user_id INTEGER NOT NULL, nickname TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now')),
            PRIMARY KEY (contest, user_id), UNIQUE (contest, nickname)
        );
        CREATE TABLE IF NOT EXISTS tree_contest_teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contest TEXT NOT NULL, name TEXT NOT NULL, leader_user_id INTEGER NOT NULL,
            invite_code TEXT NOT NULL, fee_paid INTEGER NOT NULL DEFAULT 0,
            image BLOB, image_mime TEXT, image_at TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE (contest, name)
        );
        CREATE TABLE IF NOT EXISTS tree_contest_members (
            contest TEXT NOT NULL, team_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            joined_at TEXT DEFAULT (datetime('now')),
            PRIMARY KEY (contest, user_id)
        );
        CREATE TABLE IF NOT EXISTS tree_contest_votes (
            contest TEXT NOT NULL, voter_user_id INTEGER NOT NULL, team_id INTEGER NOT NULL,
            created_at TEXT DEFAULT (datetime('now')),
            PRIMARY KEY (contest, voter_user_id)
        );
        CREATE TABLE IF NOT EXISTS tree_contest_layouts (
            contest TEXT NOT NULL, team_id INTEGER NOT NULL, layout TEXT NOT NULL,
            updated_by INTEGER, updated_at TEXT,
            PRIMARY KEY (contest, team_id)
        );
        CREATE TABLE IF NOT EXISTS tree_contest_posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contest TEXT NOT NULL, user_id INTEGER NOT NULL, body TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS tree_contest_team_posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contest TEXT NOT NULL, team_id INTEGER NOT NULL, user_id INTEGER NOT NULL, body TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_tree_contest_team_posts ON tree_contest_team_posts (contest, team_id, id);
        CREATE TABLE IF NOT EXISTS tree_contest_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contest TEXT NOT NULL,
            scope TEXT NOT NULL,             -- notice(공지) · board(참가자 게시판) · team(팀 게시판)
            team_id INTEGER, post_id INTEGER, user_id INTEGER,
            caption TEXT NOT NULL DEFAULT '',
            mime TEXT NOT NULL, data BLOB NOT NULL,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_tree_contest_photos ON tree_contest_photos (contest, scope, post_id);
        """
    )
    # 작품(트리) 제목 — 나중에 생긴 칸. 이미 있는 팀 줄은 빈 제목으로 남는다.
    if "title" not in {r[1] for r in conn.execute("PRAGMA table_info(tree_contest_teams)")}:
        try:
            conn.execute("ALTER TABLE tree_contest_teams ADD COLUMN title TEXT NOT NULL DEFAULT ''")
        except sqlite3.OperationalError as e:
            if "duplicate column" not in str(e):  # 다른 프로세스가 먼저 만든 경우만 넘어간다
                raise
    conn.commit()


# ── 시간 · 설정 ──────────────────────────────────────────
def now_kst() -> datetime:
    return datetime.now(KST)


def _parse(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=KST)


def get_settings(conn: sqlite3.Connection) -> dict:
    base = DEFAULT_SETTINGS if _cur() == CONTEST else GENERIC_DEFAULTS
    out = {k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v) for k, v in base.items()}
    for row in conn.execute("SELECT key, value FROM tree_contest_settings WHERE contest=?", (_cur(),)):
        if row["key"] in out and row["value"] is not None:
            out[row["key"]] = json.loads(row["value"])
    return out


DATE_KEYS = ("team_deadline", "submit_deadline", "vote_open", "vote_close")


def _check_schedule(before: dict, after: dict) -> None:
    """일정 순서 확인 — 날짜나 기능이 바뀔 때만 본다(예전에 저장된 일정 때문에 공지 수정까지 막히지 않게)."""
    if all(before[k] == after[k] for k in (*DATE_KEYS, "features")):
        return
    f = after["features"]
    t = {k: _parse(after[k]) for k in DATE_KEYS}
    if f["teams"] and t["team_deadline"] > t["submit_deadline"]:
        raise ContestError(400, "팀 신청 마감은 이미지 제출 · 팀 구성 마감과 같거나 더 일러야 합니다.")
    if f["vote"]:
        if t["vote_open"] >= t["vote_close"]:
            raise ContestError(400, "투표 마감은 투표 시작보다 늦어야 합니다.")
        if t["submit_deadline"] > t["vote_open"]:
            raise ContestError(400, "투표 시작은 이미지 제출 마감과 같거나 더 늦어야 합니다. 먼저 시작하면 다른 팀 작품을 보고 낼 수 있어요.")


def vote_count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) AS n FROM tree_contest_votes WHERE contest=?", (_cur(),)).fetchone()["n"]


REOPEN_BLOCKED = "이미 투표 결과가 공개돼서 투표를 다시 열 수 없습니다. 결과를 보고 투표하게 되기 때문이에요."


def set_settings(conn: sqlite3.Connection, patch: dict, now: Optional[datetime] = None) -> dict:
    now = now or now_kst()
    before = get_settings(conn)
    clean = clean_settings(patch)
    after = {**before, **clean}
    _check_schedule(before, after)
    if vote_count(conn) and phase(before, now)["vote_ended"] and not phase(after, now)["vote_ended"]:
        raise ContestError(409, REOPEN_BLOCKED)
    for key, value in clean.items():
        conn.execute(
            "INSERT INTO tree_contest_settings (contest, key, value) VALUES (?, ?, ?) "
            "ON CONFLICT(contest, key) DO UPDATE SET value=excluded.value",
            (_cur(), key, json.dumps(value, ensure_ascii=False)),
        )
    conn.commit()
    return get_settings(conn)


def clean_settings(patch: dict) -> dict:
    """받은 설정을 검사하고 저장할 모양으로 고친다."""
    out = {}
    for key, value in patch.items():
        if key not in SETTING_TYPES:
            raise ContestError(400, f"알 수 없는 설정: {key}")
        kind = SETTING_TYPES[key]
        if kind is int:
            try:
                value = int(value)
            except (TypeError, ValueError):
                raise ContestError(400, f"{key}는 숫자로 입력해 주세요.")
            if value < 0:
                raise ContestError(400, f"{key}는 0 이상이어야 합니다.")
        elif kind is dict:
            if not isinstance(value, dict) or set(value) - set(FEATURES):
                raise ContestError(400, f"{key} 형식이 잘못됐습니다.")
            value = {f: bool(value.get(f, False)) for f in FEATURES}
            # 이미지·참가비는 팀이, 투표는 이미지가 있어야 동작한다(혼자 켜면 투표할 대상이 없는 화면이 된다).
            value["image"] = value["image"] and value["teams"]
            value["fee"] = value["fee"] and value["teams"]
            value["vote"] = value["vote"] and value["image"]
        elif kind is list:
            if not isinstance(value, list):
                raise ContestError(400, f"{key}는 목록이어야 합니다.")
            value = [str(v).strip()[:12] for v in value if str(v).strip()]
        else:
            value = str(value).strip()
            if key in TEXT_LIMITS and len(value) > TEXT_LIMITS[key]:
                raise ContestError(400, f"{key}는 {TEXT_LIMITS[key]}자 이내로 입력해 주세요.")
            if key in DATE_KEYS:
                try:
                    _parse(value)
                except ValueError:
                    raise ContestError(400, f"{key} 형식이 잘못됐습니다(예: 2026-12-24T23:00:00).")
        out[key] = value
    return out


def _fmt(value: str) -> str:
    dt = _parse(value)
    return f"{dt.month}/{dt.day} {dt:%H:%M}"


def phase(settings: dict, now: datetime) -> dict:
    ended = _ENDED.get()
    submit_open = not ended and now <= _parse(settings["submit_deadline"])
    team_open = submit_open and now <= _parse(settings["team_deadline"])
    vote_started = now >= _parse(settings["vote_open"])
    vote_ended = ended or now > _parse(settings["vote_close"])
    return {
        "team_open": team_open,
        "submit_open": submit_open,
        "vote_open": vote_started and not vote_ended,
        "vote_ended": vote_ended,
        # 먼저 낸 팀을 따라 하지 못하게, 투표가 있는 이벤트는 투표 시작부터 다른 팀 이미지를 공개한다
        "images_open": vote_started or vote_ended or not settings.get("features", {}).get("vote", False),
        "now": now.astimezone(KST).strftime("%Y-%m-%dT%H:%M:%S"),
    }


FEATURE_OFF = {
    "teams": "이 이벤트는 팀 참가를 받지 않습니다.",
    "image": "이 이벤트는 이미지 제출을 받지 않습니다.",
    "vote": "이 이벤트는 투표를 하지 않습니다.",
}


def require_feature(settings: dict, name: str) -> None:
    if not settings.get("features", {}).get(name, False):
        raise ContestError(403, FEATURE_OFF.get(name, "이 이벤트에서 쓰지 않는 기능입니다."))


# ── 조회 도우미 ──────────────────────────────────────────
def _user(conn, uid: int):
    return conn.execute("SELECT id, guild_member, guild_nick FROM users WHERE id=?", (uid,)).fetchone()


def require_guild_member(conn, uid: Optional[int]) -> int:
    if uid is None:
        raise ContestError(401, "디스코드 로그인이 필요합니다.")
    row = _user(conn, uid)
    if not row:
        raise ContestError(401, "디스코드 로그인이 필요합니다.")
    if row["guild_member"] != 1:
        raise ContestError(403, "추억길드 디스코드 서버 멤버만 참여할 수 있습니다.")
    return uid


def require_team_member(conn, uid: Optional[int]) -> None:
    """사진을 받기 전에 먼저 확인한다(권한 없는 사람이 보낸 큰 파일을 읽지 않게)."""
    require_guild_member(conn, uid)
    if not _team_of(conn, uid):
        raise ContestError(403, "참가 팀에 속한 길드원만 사진을 올릴 수 있습니다.")


def _nickname(conn, uid: int) -> Optional[str]:
    row = conn.execute(
        "SELECT nickname FROM tree_contest_people WHERE contest=? AND user_id=?", (_cur(), uid)
    ).fetchone()
    return row["nickname"] if row else None


def _team_of(conn, uid: int):
    return conn.execute(
        """SELECT t.* FROM tree_contest_members m JOIN tree_contest_teams t ON t.id = m.team_id
           WHERE m.contest=? AND m.user_id=?""",
        (_cur(), uid),
    ).fetchone()


def _members(conn, team_id: int) -> list[dict]:
    rows = conn.execute(
        """SELECT m.user_id, COALESCE(p.nickname, '?') AS nickname
           FROM tree_contest_members m
           LEFT JOIN tree_contest_people p ON p.contest = m.contest AND p.user_id = m.user_id
           WHERE m.contest=? AND m.team_id=? ORDER BY m.joined_at, m.rowid""",
        (_cur(), team_id),
    ).fetchall()
    return [{"user_id": r["user_id"], "nickname": r["nickname"]} for r in rows]


def _is_organizer(settings: dict, nickname: Optional[str]) -> bool:
    return bool(nickname) and nickname.casefold() in {n.casefold() for n in settings["organizers"]}


def _team_public(conn, team, settings: dict, show_title: bool = False) -> dict:
    """제목은 이미지와 같은 때에만 보여 준다. 볼 수 없으면 있는지도 알리지 않고 빈 값."""
    members = _members(conn, team["id"])
    return {
        "id": team["id"],
        "name": team["name"],
        "title": team["title"] if show_title else "",
        "members": [m["nickname"] for m in members],
        "leader": next((m["nickname"] for m in members if m["user_id"] == team["leader_user_id"]), None),
        "size": len(members),
        "enough_members": len(members) >= settings["team_min"],
        "has_image": team["image_at"] is not None,
        "image_at": team["image_at"],
        "fee_paid": bool(team["fee_paid"]),
    }


def _teams(conn):
    return conn.execute(
        "SELECT * FROM tree_contest_teams WHERE contest=? ORDER BY id", (_cur(),)
    ).fetchall()


# ── 상태 ────────────────────────────────────────────────
def my_status(conn, uid: Optional[int]) -> dict:
    """본인 상태. 내 투표는 본인에게만 돌려준다."""
    if uid is None:
        return {"logged_in": False}
    row = _user(conn, uid)
    if not row:
        return {"logged_in": False}
    settings = get_settings(conn)
    nickname = _nickname(conn, uid)
    team = _team_of(conn, uid)
    vote = conn.execute(
        "SELECT team_id FROM tree_contest_votes WHERE contest=? AND voter_user_id=?", (_cur(), uid)
    ).fetchone()
    my_team = None
    if team:
        my_team = _team_public(conn, team, settings, show_title=True)
        my_team["invite_code"] = team["invite_code"]
        my_team["is_leader"] = team["leader_user_id"] == uid
        my_team["locked"] = team["image_at"] is not None
    return {
        "logged_in": True,
        "guild_member": row["guild_member"] == 1,
        "suggested_nickname": row["guild_nick"],
        "nickname": nickname,
        "organizer": _is_organizer(settings, nickname),
        "team": my_team,
        "voted_team_id": vote["team_id"] if vote else None,
    }


def prize_summary(conn, settings: dict) -> dict:
    teams = _teams(conn)
    paid = sum(1 for t in teams if t["fee_paid"])
    pool = paid * settings["entry_fee"]
    second = math.floor(pool * 0.6 + 0.5)  # 60% 반올림, 나머지는 3등
    return {
        "first_prize": settings["first_prize"],
        "entry_fee": settings["entry_fee"],
        "teams_registered": len(teams),
        "teams_paid": paid,
        "pool": pool,
        "second_exact": round(pool * 0.6, 2),
        "third_exact": round(pool * 0.4, 2),
        "second": second,
        "third": pool - second,
    }


def overview(conn, uid: Optional[int], now: Optional[datetime] = None) -> dict:
    """투표 페이지 — 이미지를 낸 팀만. 득표수는 마감 뒤에만."""
    now = now or now_kst()
    settings = get_settings(conn)
    ph = phase(settings, now)
    me = my_status(conn, uid)
    teams = _teams_for(conn, me, settings, ph, [t for t in _teams(conn) if t["image_at"]])
    total_votes = conn.execute(
        "SELECT COUNT(*) AS n FROM tree_contest_votes WHERE contest=?", (_cur(),)
    ).fetchone()["n"]
    for t in teams:
        t.pop("fee_paid", None)
    out = {
        "settings": {k: settings[k] for k in PUBLIC_SETTINGS},
        "phase": ph,
        "teams": teams,
        "total_votes": total_votes,
        "results": results(conn) if ph["vote_ended"] else None,
        "notice_photos": notice_photos(conn),
        "me": me,
    }
    return out


def _teams_for(conn, me: dict, settings: dict, ph: dict, teams) -> list[dict]:
    """제목 공개 범위는 이미지(team_image)와 같다 — 길드원만, 투표 전에는 우리 팀 것만."""
    mine = (me.get("team") or {}).get("id")
    guild = bool(me.get("guild_member"))
    return [_team_public(conn, t, settings, show_title=guild and (ph["images_open"] or t["id"] == mine)) for t in teams]


def results(conn) -> list[dict]:
    rows = conn.execute(
        """SELECT t.id, t.name, COUNT(v.voter_user_id) AS votes
           FROM tree_contest_teams t
           LEFT JOIN tree_contest_votes v ON v.contest = t.contest AND v.team_id = t.id
           WHERE t.contest=? AND t.image_at IS NOT NULL
           GROUP BY t.id ORDER BY votes DESC, t.id""",
        (_cur(),),
    ).fetchall()
    out, rank, prev = [], 0, None
    for i, r in enumerate(rows):
        if r["votes"] != prev:
            rank, prev = i + 1, r["votes"]
        out.append({"rank": rank, "team_id": r["id"], "name": r["name"], "votes": r["votes"],
                    "members": [m["nickname"] for m in _members(conn, r["id"])]})
    return out


def participant_space(conn, uid: Optional[int], now: Optional[datetime] = None) -> dict:
    """참가자 공간 — 팀에 속한 사람만."""
    now = now or now_kst()
    require_guild_member(conn, uid)
    if not _team_of(conn, uid):
        raise ContestError(403, "참가 팀에 속한 길드원만 볼 수 있습니다.")
    settings = get_settings(conn)
    posts = conn.execute(
        """SELECT p.id, p.body, p.created_at, p.user_id, COALESCE(pp.nickname, '?') AS nickname
           FROM tree_contest_posts p
           LEFT JOIN tree_contest_people pp ON pp.contest = p.contest AND pp.user_id = p.user_id
           WHERE p.contest=? ORDER BY p.id DESC LIMIT 100""",
        (_cur(),),
    ).fetchall()
    me = my_status(conn, uid)
    ph = phase(settings, now)
    out = {
        "settings": {k: settings[k] for k in PUBLIC_SETTINGS},
        "phase": ph,
        "prize": prize_summary(conn, settings),
        "teams": _teams_for(conn, me, settings, ph, _teams(conn)),
        "posts": [{"id": p["id"], "body": p["body"], "created_at": p["created_at"],
                   "nickname": p["nickname"], "mine": p["user_id"] == uid} for p in posts],
        "notice_photos": notice_photos(conn),
        "me": me,
    }
    _attach_photos(conn, "board", out["posts"])
    return out


# ── 참가 ────────────────────────────────────────────────
def register_nickname(conn, uid: Optional[int], nickname: str) -> dict:
    require_guild_member(conn, uid)
    require_feature(get_settings(conn), "teams")
    nick = (nickname or "").strip()
    if not 2 <= len(nick) <= 12:
        raise ContestError(400, "게임 닉네임은 2~12자로 입력해 주세요.")
    settings = get_settings(conn)
    if _is_organizer(settings, nick):
        raise ContestError(403, f"운영진({settings['host_label']})은 이벤트에 참가하지 않습니다.")
    if _team_of(conn, uid):
        raise ContestError(409, "팀에 들어간 뒤에는 닉네임을 바꿀 수 없습니다. 운영진에게 문의해 주세요.")
    taken = conn.execute(
        "SELECT user_id FROM tree_contest_people WHERE contest=? AND nickname=? COLLATE NOCASE",
        (_cur(), nick),
    ).fetchone()
    if taken and taken["user_id"] != uid:
        raise ContestError(409, "다른 디스코드 계정에 이미 묶인 닉네임입니다.")
    conn.execute(
        "INSERT INTO tree_contest_people (contest, user_id, nickname) VALUES (?, ?, ?) "
        "ON CONFLICT(contest, user_id) DO UPDATE SET nickname=excluded.nickname",
        (_cur(), uid, nick),
    )
    conn.commit()
    return my_status(conn, uid)


def _require_participant_ready(conn, uid: Optional[int], now: datetime) -> tuple[dict, str]:
    require_guild_member(conn, uid)
    settings = get_settings(conn)
    require_feature(settings, "teams")
    nick = _nickname(conn, uid)
    if not nick:
        raise ContestError(400, "먼저 게임 닉네임을 등록해 주세요.")
    if _is_organizer(settings, nick):
        raise ContestError(403, f"운영진({settings['host_label']})은 이벤트에 참가하지 않습니다.")
    if not phase(settings, now)["submit_open"]:
        raise ContestError(409, "팀 구성·제출 기간이 끝났습니다.")
    return settings, nick


def _require_team_open(settings: dict, now: datetime) -> None:
    if not phase(settings, now)["team_open"]:
        raise ContestError(409, f"팀 신청 기간({_fmt(settings['team_deadline'])}까지)이 끝났습니다.")


TEAM_NAME_MAX = 100  # 사실상 제한 없음 — 장난으로 아주 긴 글을 넣어 화면이 깨지는 것만 막는다


def create_team(conn, uid: Optional[int], name: str, now: Optional[datetime] = None) -> dict:
    now = now or now_kst()
    settings, _ = _require_participant_ready(conn, uid, now)
    _require_team_open(settings, now)
    if _team_of(conn, uid):
        raise ContestError(409, "이미 팀에 속해 있습니다.")
    team_name = (name or "").strip()
    if not team_name:
        raise ContestError(400, "팀 이름을 입력해 주세요.")
    if len(team_name) > TEAM_NAME_MAX:
        raise ContestError(400, f"팀 이름은 {TEAM_NAME_MAX}자까지 쓸 수 있습니다.")
    if conn.execute("SELECT 1 FROM tree_contest_teams WHERE contest=? AND name=? COLLATE NOCASE",
                    (_cur(), team_name)).fetchone():
        raise ContestError(409, "이미 있는 팀 이름입니다.")
    code = secrets.token_hex(3).upper()
    cur = conn.execute(
        "INSERT INTO tree_contest_teams (contest, name, leader_user_id, invite_code) VALUES (?, ?, ?, ?)",
        (_cur(), team_name, uid, code),
    )
    conn.execute(
        "INSERT INTO tree_contest_members (contest, team_id, user_id) VALUES (?, ?, ?)",
        (_cur(), cur.lastrowid, uid),
    )
    conn.commit()
    return my_status(conn, uid)


def join_team(conn, uid: Optional[int], code: str, now: Optional[datetime] = None) -> dict:
    now = now or now_kst()
    settings, _ = _require_participant_ready(conn, uid, now)
    _require_team_open(settings, now)
    if _team_of(conn, uid):
        raise ContestError(409, "이미 팀에 속해 있습니다.")
    team = conn.execute(
        "SELECT * FROM tree_contest_teams WHERE contest=? AND invite_code=?",
        (_cur(), (code or "").strip().upper()),
    ).fetchone()
    if not team:
        raise ContestError(404, "초대 코드가 맞지 않습니다.")
    if team["image_at"]:
        raise ContestError(409, "이미 이미지를 제출한 팀이라 구성원을 바꿀 수 없습니다.")
    conn.execute(
        "INSERT INTO tree_contest_members (contest, team_id, user_id) VALUES (?, ?, ?)",
        (_cur(), team["id"], uid),
    )
    conn.commit()
    return my_status(conn, uid)


def _remove_member(conn, team, user_id: int) -> None:
    conn.execute("DELETE FROM tree_contest_members WHERE contest=? AND user_id=?", (_cur(), user_id))
    rest = _members(conn, team["id"])
    if not rest:
        # 이미지를 낸 팀이 사라지면 받은 표도 지운다(남기면 그 길드원은 다시 투표할 수 없다)
        conn.execute("DELETE FROM tree_contest_votes WHERE contest=? AND team_id=?", (_cur(), team["id"]))
        conn.execute("DELETE FROM tree_contest_teams WHERE id=?", (team["id"],))
        conn.execute("DELETE FROM tree_contest_layouts WHERE contest=? AND team_id=?", (_cur(), team["id"]))
        conn.execute("DELETE FROM tree_contest_team_posts WHERE contest=? AND team_id=?", (_cur(), team["id"]))
        conn.execute("DELETE FROM tree_contest_photos WHERE contest=? AND scope='team' AND team_id=?", (_cur(), team["id"]))
    elif team["leader_user_id"] == user_id:
        conn.execute("UPDATE tree_contest_teams SET leader_user_id=? WHERE id=?", (rest[0]["user_id"], team["id"]))


def leave_team(conn, uid: Optional[int], now: Optional[datetime] = None) -> dict:
    now = now or now_kst()
    require_guild_member(conn, uid)
    team = _team_of(conn, uid)
    if not team:
        raise ContestError(404, "속한 팀이 없습니다.")
    if team["image_at"]:
        raise ContestError(409, "이미지를 제출한 뒤에는 팀을 나갈 수 없습니다.")
    if not phase(get_settings(conn), now)["submit_open"]:
        raise ContestError(409, "팀 구성 기간이 끝났습니다.")
    _remove_member(conn, team, uid)
    conn.commit()
    return my_status(conn, uid)


def kick_member(conn, uid: Optional[int], nickname: str, now: Optional[datetime] = None) -> dict:
    now = now or now_kst()
    require_guild_member(conn, uid)
    team = _team_of(conn, uid)
    if not team or team["leader_user_id"] != uid:
        raise ContestError(403, "팀장만 구성원을 뺄 수 있습니다.")
    if team["image_at"]:
        raise ContestError(409, "이미지를 제출한 뒤에는 구성원을 바꿀 수 없습니다.")
    if not phase(get_settings(conn), now)["submit_open"]:
        raise ContestError(409, "팀 구성 기간이 끝났습니다.")
    target = next((m for m in _members(conn, team["id"]) if m["nickname"] == nickname), None)
    if not target or target["user_id"] == uid:
        raise ContestError(404, "뺄 수 있는 구성원이 아닙니다.")
    _remove_member(conn, team, target["user_id"])
    conn.commit()
    return my_status(conn, uid)


def detect_mime(data: bytes) -> Optional[str]:
    for sig, mime in IMAGE_SIGNATURES.items():
        if data.startswith(sig):
            return mime
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def check_can_submit(conn, uid: Optional[int], now: Optional[datetime] = None):
    """이미지를 낼 수 있는 팀장인지 확인하고 팀을 돌려준다."""
    now = now or now_kst()
    settings, _ = _require_participant_ready(conn, uid, now)
    require_feature(settings, "image")
    team = _team_of(conn, uid)
    if not team:
        raise ContestError(404, "속한 팀이 없습니다.")
    if team["leader_user_id"] != uid:
        raise ContestError(403, "이미지는 팀장이 제출합니다.")
    if team["image_at"]:
        raise ContestError(409, "팀당 이미지는 1장만 낼 수 있고, 이미 제출했습니다.")
    if len(_members(conn, team["id"])) < settings["team_min"]:
        raise ContestError(409, f"팀원이 {settings['team_min']}명 이상이어야 제출할 수 있습니다.")
    return team


def submit_image(conn, uid: Optional[int], data: bytes, now: Optional[datetime] = None) -> dict:
    now = now or now_kst()
    team = check_can_submit(conn, uid, now)
    if not data:
        raise ContestError(400, "이미지가 비어 있습니다.")
    if len(data) > MAX_IMAGE_BYTES:
        raise ContestError(413, "이미지는 4MB 이하로 올려 주세요.")
    mime = detect_mime(data)
    if not mime:
        raise ContestError(400, "JPG · PNG · WEBP 이미지만 올릴 수 있습니다.")
    conn.execute(
        "UPDATE tree_contest_teams SET image=?, image_mime=?, image_at=? WHERE id=?",
        (data, mime, now.astimezone(KST).strftime("%Y-%m-%dT%H:%M:%S"), team["id"]),
    )
    conn.commit()
    return my_status(conn, uid)


TITLE_MAX = 100


def _clean_title(value) -> str:
    title = " ".join(str(value or "").split())
    if len(title) > TITLE_MAX:
        raise ContestError(400, f"제목은 {TITLE_MAX}자까지 쓸 수 있습니다.")
    return title


def set_title(conn, uid: Optional[int], title: str, now: Optional[datetime] = None) -> dict:
    """작품 제목 — 이미지를 낸 뒤에도 제출 마감 전까지 팀원 누구나 넣거나 고친다. 비우면 제목 없음."""
    now = now or now_kst()
    settings, _ = _require_participant_ready(conn, uid, now)
    require_feature(settings, "image")
    team = _team_of(conn, uid)
    if not team:
        raise ContestError(404, "속한 팀이 없습니다.")
    conn.execute("UPDATE tree_contest_teams SET title=? WHERE id=?", (_clean_title(title), team["id"]))
    conn.commit()
    return my_status(conn, uid)


def team_image(conn, uid: Optional[int], team_id: int, now: Optional[datetime] = None) -> tuple[bytes, str]:
    """투표 시작 전에는 우리 팀 이미지만. 주소를 직접 열어도 막힌다."""
    require_guild_member(conn, uid)
    settings = get_settings(conn)
    if not phase(settings, now or now_kst())["images_open"]:
        mine = _team_of(conn, uid)
        if not mine or mine["id"] != team_id:
            raise ContestError(403, f"다른 팀 이미지는 투표가 시작되면({_fmt(settings['vote_open'])}) 볼 수 있어요.")
    return admin_team_image(conn, team_id)


def admin_team_image(conn, team_id: int) -> tuple[bytes, str]:
    """운영진 확인용 — 투표 전에도 본다(라우트에서 관리자 비밀번호 확인)."""
    row = conn.execute(
        "SELECT image, image_mime FROM tree_contest_teams WHERE contest=? AND id=? AND image IS NOT NULL",
        (_cur(), team_id),
    ).fetchone()
    if not row:
        raise ContestError(404, "이미지가 없습니다.")
    return bytes(row["image"]), row["image_mime"]


def cast_vote(conn, uid: Optional[int], team_id: int, now: Optional[datetime] = None) -> dict:
    now = now or now_kst()
    require_guild_member(conn, uid)
    settings = get_settings(conn)
    require_feature(settings, "vote")
    ph = phase(settings, now)
    if ph["vote_ended"]:
        raise ContestError(409, "투표가 마감됐습니다.")
    if not ph["vote_open"]:
        raise ContestError(409, "아직 투표 기간이 아닙니다.")
    team = conn.execute(
        "SELECT * FROM tree_contest_teams WHERE contest=? AND id=? AND image_at IS NOT NULL",
        (_cur(), team_id),
    ).fetchone()
    if not team:
        raise ContestError(404, "투표할 수 있는 팀이 아닙니다.")
    mine = _team_of(conn, uid)
    if mine and mine["id"] == team_id:
        raise ContestError(403, "자기 팀에는 투표할 수 없습니다.")
    try:
        conn.execute(
            "INSERT INTO tree_contest_votes (contest, voter_user_id, team_id) VALUES (?, ?, ?)",
            (_cur(), uid, team_id),
        )
    except sqlite3.IntegrityError:
        raise ContestError(409, "이미 투표했습니다. 투표는 1인 1회입니다.")
    conn.commit()
    return my_status(conn, uid)


POST_MAX = 3000


def add_post(conn, uid: Optional[int], body: str, photo_ids: Optional[list] = None) -> None:
    require_guild_member(conn, uid)
    if not _team_of(conn, uid):
        raise ContestError(403, "참가 팀에 속한 길드원만 글을 쓸 수 있습니다.")
    text = (body or "").strip()
    ids = _check_photo_ids(conn, uid, "board", None, photo_ids)
    if len(text) > POST_MAX or (not text and not ids):
        raise ContestError(400, f"글은 1~{POST_MAX}자로 써 주세요(사진만 올려도 됩니다).")
    cur = conn.execute(
        "INSERT INTO tree_contest_posts (contest, user_id, body, created_at) VALUES (?, ?, ?, ?)",
        (_cur(), uid, text, now_kst().strftime("%Y-%m-%d %H:%M:%S")),
    )
    _bind_photos(conn, ids, cur.lastrowid)
    conn.commit()


def delete_post(conn, uid: Optional[int], post_id: int) -> None:
    require_guild_member(conn, uid)
    cur = conn.execute("DELETE FROM tree_contest_posts WHERE contest=? AND id=? AND user_id=?", (_cur(), post_id, uid))
    if cur.rowcount == 0:
        raise ContestError(404, "지울 수 있는 글이 없습니다.")
    conn.execute("DELETE FROM tree_contest_photos WHERE contest=? AND scope='board' AND post_id=?", (_cur(), post_id))
    conn.commit()


# ── 팀 게시판(우리 팀원만) ───────────────────────────────
TEAM_POST_MAX = 3000


def team_posts(conn, uid: Optional[int]) -> dict:
    """우리 팀 게시판 — 지금 그 팀에 속한 사람만 본다. 다른 팀 글은 어떤 API로도 내보내지 않는다."""
    require_guild_member(conn, uid)
    team = _team_of(conn, uid)
    if not team:
        raise ContestError(403, "팀에 속한 길드원만 팀 게시판을 볼 수 있습니다.")
    rows = conn.execute(
        """SELECT p.id, p.body, p.created_at, p.user_id, COALESCE(pp.nickname, '?') AS nickname
           FROM tree_contest_team_posts p
           LEFT JOIN tree_contest_people pp ON pp.contest = p.contest AND pp.user_id = p.user_id
           WHERE p.contest=? AND p.team_id=? ORDER BY p.id DESC LIMIT 200""",
        (_cur(), team["id"]),
    ).fetchall()
    posts = [{"id": r["id"], "body": r["body"], "created_at": r["created_at"],
              "nickname": r["nickname"], "mine": r["user_id"] == uid} for r in rows]
    _attach_photos(conn, "team", posts)
    return {"team": team["name"], "posts": posts}


def add_team_post(conn, uid: Optional[int], body: str, photo_ids: Optional[list] = None) -> dict:
    require_guild_member(conn, uid)
    team = _team_of(conn, uid)
    if not team:
        raise ContestError(403, "팀에 속한 길드원만 팀 게시판에 쓸 수 있습니다.")
    text = (body or "").strip()
    ids = _check_photo_ids(conn, uid, "team", team["id"], photo_ids)
    if len(text) > TEAM_POST_MAX or (not text and not ids):
        raise ContestError(400, f"글은 1~{TEAM_POST_MAX}자로 써 주세요(사진만 올려도 됩니다).")
    cur = conn.execute(
        "INSERT INTO tree_contest_team_posts (contest, team_id, user_id, body, created_at) VALUES (?, ?, ?, ?, ?)",
        (_cur(), team["id"], uid, text, now_kst().strftime("%Y-%m-%d %H:%M:%S")),
    )
    _bind_photos(conn, ids, cur.lastrowid)
    conn.commit()
    return team_posts(conn, uid)


def delete_team_post(conn, uid: Optional[int], post_id: int) -> dict:
    require_guild_member(conn, uid)
    team = _team_of(conn, uid)
    cur = conn.execute(
        "DELETE FROM tree_contest_team_posts WHERE contest=? AND id=? AND user_id=? AND team_id=?",
        (_cur(), post_id, uid, team["id"] if team else -1),
    )
    if cur.rowcount == 0:
        raise ContestError(404, "지울 수 있는 글이 없습니다.")
    conn.execute("DELETE FROM tree_contest_photos WHERE contest=? AND scope='team' AND post_id=?", (_cur(), post_id))
    conn.commit()
    return team_posts(conn, uid)


# ── 트리 배치 미리보기(팀 공유) ─────────────────────────────
LAYOUT_MAX_ITEMS = 200
# map = 크리스마스의 언덕 11번 방, room1~room15 = 나머지 방, tree = 리본 트리
LAYOUT_BACKGROUNDS = {"map", "tree", "bulb", "plain", *(f"room{n}" for n in range(1, 16) if n != 11)}


def _clean_layout(layout) -> dict:
    """{"bg": "tree", "items": [{"id": 아이템ID, "name": 이름, "x": 0~100, "y": 0~100, "s": 0.5~4}]}만 받는다."""
    if not isinstance(layout, dict) or not isinstance(layout.get("items"), list):
        raise ContestError(400, "배치 형식이 잘못됐습니다.")
    items = layout["items"]
    if len(items) > LAYOUT_MAX_ITEMS:
        raise ContestError(400, f"장식은 {LAYOUT_MAX_ITEMS}개까지 놓을 수 있습니다.")
    out = []
    for it in items:
        try:
            iid = int(it["id"])
            x, y, s = float(it["x"]), float(it["y"]), float(it.get("s", 1))
        except (KeyError, TypeError, ValueError):
            raise ContestError(400, "배치 형식이 잘못됐습니다.")
        if not (0 < iid < 100_000_000) or any(v != v for v in (x, y, s)):
            raise ContestError(400, "배치 형식이 잘못됐습니다.")
        out.append({
            "id": iid,
            "name": str(it.get("name") or "")[:60],
            "x": round(min(100.0, max(0.0, x)), 2),
            "y": round(min(100.0, max(0.0, y)), 2),
            "s": round(min(4.0, max(0.5, s)), 2),
        })
    bg = layout.get("bg") if layout.get("bg") in LAYOUT_BACKGROUNDS else "tree"
    return {"bg": bg, "items": out}


def _require_team(conn, uid: Optional[int]):
    require_guild_member(conn, uid)
    team = _team_of(conn, uid)
    if not team:
        raise ContestError(403, "참가 팀에 속한 길드원만 팀 배치를 쓸 수 있습니다.")
    return team


def get_layout(conn, uid: Optional[int]) -> dict:
    """우리 팀이 저장한 배치. 팀원만 본다(다른 팀 배치는 볼 수 없음)."""
    team = _require_team(conn, uid)
    row = conn.execute(
        """SELECT l.layout, l.updated_at, COALESCE(p.nickname, '?') AS nickname
           FROM tree_contest_layouts l
           LEFT JOIN tree_contest_people p ON p.contest = l.contest AND p.user_id = l.updated_by
           WHERE l.contest=? AND l.team_id=?""",
        (_cur(), team["id"]),
    ).fetchone()
    if not row:
        return {"team": team["name"], "layout": None, "updated_at": None, "updated_by": None}
    return {"team": team["name"], "layout": json.loads(row["layout"]),
            "updated_at": row["updated_at"], "updated_by": row["nickname"]}


def save_layout(conn, uid: Optional[int], layout) -> dict:
    team = _require_team(conn, uid)
    clean = _clean_layout(layout)
    conn.execute(
        "INSERT INTO tree_contest_layouts (contest, team_id, layout, updated_by, updated_at) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(contest, team_id) DO UPDATE SET layout=excluded.layout, "
        "updated_by=excluded.updated_by, updated_at=excluded.updated_at",
        (_cur(), team["id"], json.dumps(clean, ensure_ascii=False), uid, now_kst().strftime("%Y-%m-%d %H:%M:%S")),
    )
    conn.commit()
    return get_layout(conn, uid)


# ── 관리자 ──────────────────────────────────────────────
def admin_view(conn, now: Optional[datetime] = None) -> dict:
    """관리 화면 — 투표 중 득표수(tally)는 여기서만 내보낸다. 투표자는 여기에도 없다."""
    now = now or now_kst()
    settings = get_settings(conn)
    ph = phase(settings, now)
    teams = []
    for t in _teams(conn):
        d = _team_public(conn, t, settings, show_title=True)
        d["invite_code"] = t["invite_code"]
        teams.append(d)
    people = conn.execute(
        """SELECT p.nickname, p.user_id, u.username, u.global_name, m.team_id
           FROM tree_contest_people p
           LEFT JOIN users u ON u.id = p.user_id
           LEFT JOIN tree_contest_members m ON m.contest = p.contest AND m.user_id = p.user_id
           WHERE p.contest=? ORDER BY p.created_at""",
        (_cur(),),
    ).fetchall()
    return {
        "settings": settings,
        "phase": ph,
        "prize": prize_summary(conn, settings),
        "teams": teams,
        "people": [dict(r) for r in people],
        "total_votes": conn.execute("SELECT COUNT(*) AS n FROM tree_contest_votes WHERE contest=?", (_cur(),)).fetchone()["n"],
        "results": results(conn) if ph["vote_ended"] else None,
        "tally": results(conn) if ph["vote_open"] else None,
        "notice_photos": notice_photos(conn),
        "posts": admin_posts(conn),
    }


def admin_posts(conn) -> list[dict]:
    """운영진이 보는 참가자 게시판. 팀 게시판은 팀원만 본다는 약속이라 여기에도 싣지 않는다."""
    rows = conn.execute(
        """SELECT p.id, p.body, p.created_at, COALESCE(pp.nickname, '?') AS nickname
           FROM tree_contest_posts p
           LEFT JOIN tree_contest_people pp ON pp.contest = p.contest AND pp.user_id = p.user_id
           WHERE p.contest=? ORDER BY p.id DESC LIMIT 100""",
        (_cur(),),
    ).fetchall()
    posts = [dict(r) for r in rows]
    _attach_photos(conn, "board", posts)
    return posts


def admin_delete_post(conn, post_id: int) -> list[dict]:
    """운영진이 참가자 게시판 글을 지운다(붙은 사진도 함께)."""
    cur = conn.execute("DELETE FROM tree_contest_posts WHERE contest=? AND id=?", (_cur(), post_id))
    if cur.rowcount == 0:
        raise ContestError(404, "이미 지워졌거나 없는 글입니다.")
    conn.execute("DELETE FROM tree_contest_photos WHERE contest=? AND scope='board' AND post_id=?", (_cur(), post_id))
    conn.commit()
    return admin_posts(conn)


def admin_board_photo(conn, photo_id: int) -> tuple[bytes, str]:
    row = conn.execute(
        "SELECT data, mime FROM tree_contest_photos WHERE contest=? AND id=? AND scope='board' AND post_id IS NOT NULL",
        (_cur(), photo_id),
    ).fetchone()
    if not row:
        raise ContestError(404, "사진이 없습니다.")
    return bytes(row["data"]), row["mime"]


def admin_team_action(conn, team_id: int, action: str, value=None) -> None:
    team = conn.execute("SELECT * FROM tree_contest_teams WHERE contest=? AND id=?", (_cur(), team_id)).fetchone()
    if not team:
        raise ContestError(404, "팀이 없습니다.")
    if action == "fee_paid":
        conn.execute("UPDATE tree_contest_teams SET fee_paid=? WHERE id=?", (1 if value else 0, team_id))
    elif action == "title":  # 마감 뒤에도 운영진은 고칠 수 있다
        conn.execute("UPDATE tree_contest_teams SET title=? WHERE id=?", (_clean_title(value), team_id))
    elif action == "reset_image":
        conn.execute("UPDATE tree_contest_teams SET image=NULL, image_mime=NULL, image_at=NULL WHERE id=?", (team_id,))
        conn.execute("DELETE FROM tree_contest_votes WHERE contest=? AND team_id=?", (_cur(), team_id))
    elif action == "delete":
        conn.execute("DELETE FROM tree_contest_votes WHERE contest=? AND team_id=?", (_cur(), team_id))
        conn.execute("DELETE FROM tree_contest_layouts WHERE contest=? AND team_id=?", (_cur(), team_id))
        conn.execute("DELETE FROM tree_contest_members WHERE contest=? AND team_id=?", (_cur(), team_id))
        conn.execute("DELETE FROM tree_contest_team_posts WHERE contest=? AND team_id=?", (_cur(), team_id))
        conn.execute("DELETE FROM tree_contest_photos WHERE contest=? AND scope='team' AND team_id=?", (_cur(), team_id))
        conn.execute("DELETE FROM tree_contest_teams WHERE id=?", (team_id,))
    else:
        raise ContestError(400, f"알 수 없는 작업: {action}")
    conn.commit()


def admin_remove_person(conn, user_id: int) -> None:
    """닉네임 연결 해제 — 팀에 있으면 팀에서도 빠진다(이미지 낸 팀이어도 운영진 판단으로)."""
    team = _team_of(conn, user_id)
    if team:
        _remove_member(conn, team, user_id)
    conn.execute("DELETE FROM tree_contest_people WHERE contest=? AND user_id=?", (_cur(), user_id))
    conn.commit()


# ── 사진(공지 갤러리 · 게시판 첨부) ───────────────────────────
# 올리는 순서: 사진을 먼저 올려 번호를 받고(아직 글에 안 붙은 상태), 글을 쓸 때 그 번호를 붙인다.
# 글에 안 붙은 사진은 하루가 지나면 다음 업로드 때 지운다. 저장 공간 때문에 장수 제한을 둔다.
PHOTO_SCOPES = ("board", "team")
POST_PHOTO_MAX = 3          # 글 하나에 붙이는 사진
NOTICE_PHOTO_MAX = 20       # 공지 갤러리
USER_PHOTO_MAX = 60         # 한 사람이 이벤트 하나에 올리는 사진(글에 붙은 것 포함)
CAPTION_MAX = 300


def _check_image(data: bytes) -> str:
    if not data:
        raise ContestError(400, "사진이 비어 있습니다.")
    if len(data) > MAX_IMAGE_BYTES:
        raise ContestError(413, "사진은 4MB 이하로 올려 주세요.")
    mime = detect_mime(data)
    if not mime:
        raise ContestError(400, "JPG · PNG · WEBP 사진만 올릴 수 있습니다.")
    return mime


def upload_photo(conn, uid: Optional[int], scope: str, data: bytes) -> dict:
    """게시판에 붙일 사진을 먼저 올린다. 팀에 속한 사람만."""
    require_guild_member(conn, uid)
    if scope not in PHOTO_SCOPES:
        raise ContestError(400, "사진을 붙일 곳이 올바르지 않습니다.")
    team = _team_of(conn, uid)
    if not team:
        raise ContestError(403, "참가 팀에 속한 길드원만 사진을 올릴 수 있습니다.")
    mime = _check_image(data)
    conn.execute(
        "DELETE FROM tree_contest_photos WHERE contest=? AND scope IN ('board','team') AND post_id IS NULL "
        "AND created_at < datetime('now', '-1 day')",
        (_cur(),),
    )
    used = conn.execute(
        "SELECT COUNT(*) AS n FROM tree_contest_photos WHERE contest=? AND user_id=?", (_cur(), uid)
    ).fetchone()["n"]
    if used >= USER_PHOTO_MAX:
        raise ContestError(409, f"사진은 한 사람당 {USER_PHOTO_MAX}장까지 올릴 수 있어요. 예전 글을 지우면 다시 올릴 수 있습니다.")
    cur = conn.execute(
        "INSERT INTO tree_contest_photos (contest, scope, team_id, user_id, mime, data) VALUES (?, ?, ?, ?, ?, ?)",
        (_cur(), scope, team["id"] if scope == "team" else None, uid, mime, data),
    )
    conn.commit()
    return {"id": cur.lastrowid}


def _check_photo_ids(conn, uid: int, scope: str, team_id: Optional[int], photo_ids) -> list[int]:
    ids = []
    for raw in photo_ids or []:
        try:
            pid = int(raw)
        except (TypeError, ValueError):
            raise ContestError(400, "사진 번호가 올바르지 않습니다.")
        if pid not in ids:
            ids.append(pid)
    if len(ids) > POST_PHOTO_MAX:
        raise ContestError(400, f"사진은 글 하나에 {POST_PHOTO_MAX}장까지 붙일 수 있어요.")
    for pid in ids:
        row = conn.execute(
            "SELECT scope, team_id, user_id, post_id FROM tree_contest_photos WHERE contest=? AND id=?",
            (_cur(), pid),
        ).fetchone()
        if (not row or row["user_id"] != uid or row["scope"] != scope or row["post_id"] is not None
                or (scope == "team" and row["team_id"] != team_id)):
            raise ContestError(400, "붙일 수 없는 사진이 있습니다. 다시 올려 주세요.")
    return ids


def _bind_photos(conn, ids: list[int], post_id: int) -> None:
    for pid in ids:
        conn.execute("UPDATE tree_contest_photos SET post_id=? WHERE contest=? AND id=?", (post_id, _cur(), pid))


def _attach_photos(conn, scope: str, posts: list[dict]) -> None:
    by_post: dict[int, list[int]] = {p["id"]: [] for p in posts}
    if by_post:
        marks = ",".join("?" * len(by_post))
        for r in conn.execute(
            f"SELECT id, post_id FROM tree_contest_photos WHERE contest=? AND scope=? AND post_id IN ({marks}) ORDER BY id",
            (_cur(), scope, *by_post),
        ):
            by_post[r["post_id"]].append(r["id"])
    for p in posts:
        p["photos"] = by_post.get(p["id"], [])


def notice_photos(conn) -> list[dict]:
    rows = conn.execute(
        "SELECT id, caption FROM tree_contest_photos WHERE contest=? AND scope='notice' ORDER BY id",
        (_cur(),),
    ).fetchall()
    return [{"id": r["id"], "caption": r["caption"]} for r in rows]


def get_photo(conn, uid: Optional[int], photo_id: int) -> tuple[bytes, str]:
    """공지 사진은 누구나. 참가자 게시판 사진은 참가 팀 사람만, 팀 게시판 사진은 그 팀만, 글에 안 붙은 사진은 올린 사람만."""
    row = conn.execute("SELECT * FROM tree_contest_photos WHERE contest=? AND id=?", (_cur(), photo_id)).fetchone()
    missing = ContestError(404, "사진이 없습니다.")
    if not row:
        raise missing
    if row["scope"] != "notice":
        require_guild_member(conn, uid)
        team = _team_of(conn, uid)
        if row["post_id"] is None:
            ok = row["user_id"] == uid
        elif row["scope"] == "board":
            ok = team is not None
        else:
            ok = team is not None and team["id"] == row["team_id"]
        if not ok:
            raise missing
    return bytes(row["data"]), row["mime"]


def admin_add_notice_photo(conn, data: bytes, caption: str = "") -> list[dict]:
    mime = _check_image(data)
    caption = (caption or "").strip()[:CAPTION_MAX]
    n = conn.execute(
        "SELECT COUNT(*) AS n FROM tree_contest_photos WHERE contest=? AND scope='notice'", (_cur(),)
    ).fetchone()["n"]
    if n >= NOTICE_PHOTO_MAX:
        raise ContestError(409, f"공지 사진은 {NOTICE_PHOTO_MAX}장까지 올릴 수 있어요. 안 쓰는 사진을 먼저 지워 주세요.")
    conn.execute(
        "INSERT INTO tree_contest_photos (contest, scope, caption, mime, data) VALUES (?, 'notice', ?, ?, ?)",
        (_cur(), caption, mime, data),
    )
    conn.commit()
    return notice_photos(conn)


def admin_update_notice_photo(conn, photo_id: int, caption: str) -> list[dict]:
    cur = conn.execute(
        "UPDATE tree_contest_photos SET caption=? WHERE contest=? AND scope='notice' AND id=?",
        ((caption or "").strip()[:CAPTION_MAX], _cur(), photo_id),
    )
    if cur.rowcount == 0:
        raise ContestError(404, "공지 사진이 없습니다.")
    conn.commit()
    return notice_photos(conn)


def admin_delete_notice_photo(conn, photo_id: int) -> list[dict]:
    cur = conn.execute(
        "DELETE FROM tree_contest_photos WHERE contest=? AND scope='notice' AND id=?", (_cur(), photo_id)
    )
    if cur.rowcount == 0:
        raise ContestError(404, "공지 사진이 없습니다.")
    conn.commit()
    return notice_photos(conn)
