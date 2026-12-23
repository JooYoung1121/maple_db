"""길드 이벤트 플랫폼 — 관리자가 화면에서 이벤트를 만들고 발행·편집·종료한다(배포 불필요).

- 이벤트 하나 = guild_contests 한 행(키·제목·소개·상태). 세부 설정(기간·상품·공지·규칙·기능)은
  트리 콘테스트와 같은 tree_contest_settings 테이블에 contest=키로 저장한다.
- 팀·참가·이미지·투표 로직은 api/tree_contest.py 엔진을 그대로 쓰고, use_contest(키)로 이벤트를 고른다.
- 기능 스위치(features): teams(팀 참가) · image(팀 이미지 제출) · vote(길드원 투표) · fee(참가비 확인).
- 상태: draft(임시 저장, 관리자만 봄) → published(진행 중, 참여 가능) → ended(지난 이벤트, 보기만).
- 크리스마스 트리 콘테스트(xmas-tree-2026)는 목록에만 올리고 기존 전용 페이지로 연결한다.
- 테이블은 유저 데이터 — SEED_TABLES에 넣지 않는다.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime
from typing import Optional

from api import tree_contest as tc

STATUSES = ("draft", "published", "ended")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,39}$")
RESERVED = {"admin", "new", "list", tc.CONTEST}  # list: /admin/list 경로와 겹친다
LEGACY = {tc.CONTEST: "/guild/tree-contest"}  # 전용 페이지가 있는 이벤트


def ensure_tables(conn: sqlite3.Connection) -> None:
    tc.ensure_tables(conn)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS guild_contests (
            key TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            summary TEXT NOT NULL DEFAULT '',
            emoji TEXT NOT NULL DEFAULT '🎉',
            status TEXT NOT NULL DEFAULT 'draft',
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );
        """
    )
    conn.execute(
        "INSERT OR IGNORE INTO guild_contests (key, title, summary, emoji, status) VALUES (?, ?, ?, ?, 'published')",
        (tc.CONTEST, "크리스마스 트리 꾸미기 콘테스트", "팀전 트리 꾸미기 · 길드원 투표", "🎄"),
    )
    conn.commit()


def _row(conn, key: str):
    return conn.execute("SELECT * FROM guild_contests WHERE key=?", (key,)).fetchone()


def _scope(row):
    """이벤트 키 + 종료 여부로 엔진을 고른다."""
    return tc.use_contest(row["key"], ended=row["status"] == "ended")


def _summary(conn, row, now: datetime) -> dict:
    with _scope(row):
        settings = tc.get_settings(conn)
        phase = tc.phase(settings, now)
    return {
        "key": row["key"],
        "title": row["title"],
        "summary": row["summary"],
        "emoji": row["emoji"],
        "status": row["status"],
        "href": LEGACY.get(row["key"], f"/guild/contests/{row['key']}"),
        "features": settings["features"],
        "first_prize": settings["first_prize"],
        "submit_deadline": settings["submit_deadline"],
        "vote_close": settings["vote_close"],
        "phase": phase,
        "updated_at": row["updated_at"],
    }


def list_events(conn, include_drafts: bool = False, now: Optional[datetime] = None) -> list[dict]:
    now = now or tc.now_kst()
    rows = conn.execute("SELECT * FROM guild_contests ORDER BY created_at DESC, rowid DESC").fetchall()
    return [_summary(conn, r, now) for r in rows if include_drafts or r["status"] != "draft"]


def _public_row(conn, key: str, write: bool = False):
    row = _row(conn, key)
    if not row or row["status"] == "draft":
        raise tc.ContestError(404, "없는 이벤트입니다.")
    if write and row["status"] != "published":
        raise tc.ContestError(409, "끝난 이벤트라 더 참여할 수 없습니다.")
    return row


def event_overview(conn, key: str, uid: Optional[int], now: Optional[datetime] = None) -> dict:
    row = _public_row(conn, key)
    with _scope(row):
        data = tc.overview(conn, uid, now)
    data["event"] = _summary(conn, row, now or tc.now_kst())
    return data


def run_action(conn, key: str, fn, *args, **kwargs):
    """참가·투표 같은 쓰기 동작 — 진행 중(published) 이벤트에서만."""
    _public_row(conn, key, write=True)
    with tc.use_contest(key):
        return fn(conn, *args, **kwargs)


def run_read(conn, key: str, fn, *args, **kwargs):
    row = _public_row(conn, key)
    with _scope(row):
        return fn(conn, *args, **kwargs)


# ── 관리자 ──────────────────────────────────────────────
def _clean_meta(title=None, summary=None, emoji=None, status=None) -> dict:
    out = {}
    if title is not None:
        title = str(title).strip()
        if not 1 <= len(title) <= 60:
            raise tc.ContestError(400, "제목은 1~60자로 입력해 주세요.")
        out["title"] = title
    if summary is not None:
        summary = str(summary).strip()
        if len(summary) > 200:
            raise tc.ContestError(400, "한 줄 소개는 200자 이내로 입력해 주세요.")
        out["summary"] = summary
    if emoji is not None:
        emoji = str(emoji).strip() or "🎉"
        if len(emoji) > 8:
            raise tc.ContestError(400, "아이콘은 이모지 하나로 입력해 주세요.")
        out["emoji"] = emoji
    if status is not None:
        if status not in STATUSES:
            raise tc.ContestError(400, f"상태는 {', '.join(STATUSES)} 중 하나입니다.")
        out["status"] = status
    return out


def create_event(conn, key: str, title: str, summary: str = "", emoji: str = "🎉",
                 settings: Optional[dict] = None) -> dict:
    key = (key or "").strip().lower()
    if not SLUG_RE.match(key) or key in RESERVED:
        raise tc.ContestError(400, "주소 이름은 영문 소문자·숫자·하이픈 3~40자로 입력해 주세요(예: newyear-2027).")
    if _row(conn, key):
        raise tc.ContestError(409, "이미 있는 주소 이름입니다.")
    meta = _clean_meta(title=title, summary=summary, emoji=emoji)
    conn.execute(
        "INSERT INTO guild_contests (key, title, summary, emoji, status) VALUES (?, ?, ?, ?, 'draft')",
        (key, meta["title"], meta["summary"], meta["emoji"]),
    )
    try:
        if settings:
            with tc.use_contest(key):
                tc.set_settings(conn, settings)  # 저장까지 함께 확정된다
    except tc.ContestError:
        conn.rollback()  # 설정이 잘못되면 빈 이벤트를 남기지 않는다
        raise
    conn.commit()
    return admin_event(conn, key)


def update_event(conn, key: str, meta: Optional[dict] = None, settings: Optional[dict] = None,
                 now: Optional[datetime] = None) -> dict:
    row = _row(conn, key)
    if not row:
        raise tc.ContestError(404, "없는 이벤트입니다.")
    clean = _clean_meta(**(meta or {}))
    if key in LEGACY:
        clean.pop("status", None)  # 전용 페이지 이벤트는 상태를 바꾸지 않는다
    if row["status"] == "ended" and clean.get("status", "ended") != "ended":
        # 종료하면서 결과가 공개됐다. 표가 있는데 투표 기간이 남아 있으면 다시 열지 않는다
        with tc.use_contest(key):
            after = {**tc.get_settings(conn), **tc.clean_settings(settings or {})}
            if tc.vote_count(conn) and not tc.phase(after, now or tc.now_kst())["vote_ended"]:
                raise tc.ContestError(409, tc.REOPEN_BLOCKED)
    if settings:
        with tc.use_contest(key):
            tc.set_settings(conn, settings, now)
    if clean:
        sets = ", ".join(f"{k}=?" for k in clean)
        conn.execute(f"UPDATE guild_contests SET {sets}, updated_at=datetime('now') WHERE key=?",
                     (*clean.values(), key))
        conn.commit()
    return admin_event(conn, key)


def delete_event(conn, key: str) -> None:
    """임시 저장(draft) 상태이고 참가자가 없을 때만 지운다. 진행했던 이벤트는 '종료'로 보관한다."""
    row = _row(conn, key)
    if not row:
        raise tc.ContestError(404, "없는 이벤트입니다.")
    if row["status"] != "draft" or key in LEGACY:
        raise tc.ContestError(409, "발행했던 이벤트는 지우지 않고 '종료'로 보관합니다.")
    if conn.execute("SELECT 1 FROM tree_contest_people WHERE contest=? LIMIT 1", (key,)).fetchone():
        raise tc.ContestError(409, "참가 기록이 있는 이벤트는 지울 수 없습니다.")
    conn.execute("DELETE FROM tree_contest_settings WHERE contest=?", (key,))
    conn.execute("DELETE FROM tree_contest_photos WHERE contest=?", (key,))
    conn.execute("DELETE FROM guild_contests WHERE key=?", (key,))
    conn.commit()


def admin_event(conn, key: str, now: Optional[datetime] = None) -> dict:
    row = _row(conn, key)
    if not row:
        raise tc.ContestError(404, "없는 이벤트입니다.")
    with _scope(row):
        data = tc.admin_view(conn, now)
    data["event"] = _summary(conn, row, now or tc.now_kst())
    return data


def admin_run(conn, key: str, fn, *args, **kwargs):
    if not _row(conn, key):
        raise tc.ContestError(404, "없는 이벤트입니다.")
    with tc.use_contest(key):
        return fn(conn, *args, **kwargs)
