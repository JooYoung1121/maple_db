"""비매유저 박제 게시판 API"""
import os
import time
from fastapi import APIRouter, Query, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Optional

from crawler.db import get_connection
from api.routes.auth import current_user_id

DAILY_POST_LIMIT = 5  # 계정당 하루 작성 한도

router = APIRouter()

# IP 기반 투표 쿨다운 (5초)
_vote_cooldowns: dict[str, float] = {}
VOTE_COOLDOWN_SEC = 5


def _purge_expired_cooldowns() -> None:
    """만료된 쿨다운 항목을 제거하여 메모리 누수를 방지한다."""
    now = time.time()
    expired = [k for k, v in _vote_cooldowns.items() if now - v >= VOTE_COOLDOWN_SEC]
    for k in expired:
        del _vote_cooldowns[k]


class BimaePostCreate(BaseModel):
    nickname: str = Field(max_length=20)
    job_class: Optional[str] = Field(default=None, max_length=30)
    level: Optional[int] = Field(default=None, ge=1, le=200)
    reason: Optional[str] = Field(default=None, max_length=500)
    image_url: Optional[str] = Field(default=None, max_length=500)


def _display_name(conn, uid: int) -> str:
    row = conn.execute(
        "SELECT site_nickname, guild_nick, global_name, username FROM users WHERE id=?", [uid]
    ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    return row["site_nickname"] or row["guild_nick"] or row["global_name"] or row["username"] or "회원"


class BimaeVote(BaseModel):
    vote: str  # "up" or "down"


_PUBLIC_COLUMNS = "id, nickname, job_class, level, reason, image_url, author, created_at, upvotes, downvotes"


@router.get("/bimae")
def list_bimae(
    request: Request,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=50),
    sort: Optional[str] = Query(default=None),
):
    offset = (page - 1) * per_page

    order = "created_at DESC"
    if sort == "upvotes":
        order = "upvotes DESC"
    elif sort == "downvotes":
        order = "downvotes DESC"
    elif sort == "controversial":
        order = "(upvotes + downvotes) DESC"

    try:
        conn = get_connection()
    except Exception:
        return {"posts": [], "total": 0, "page": page, "per_page": per_page}

    uid = current_user_id(request)
    try:
        total = conn.execute("SELECT COUNT(*) FROM bimae_posts").fetchone()[0]
        rows = conn.execute(
            f"SELECT {_PUBLIC_COLUMNS}, user_id FROM bimae_posts ORDER BY {order} LIMIT ? OFFSET ?",
            [per_page, offset],
        ).fetchall()
        posts = []
        for r in rows:
            item = dict(r)
            owner = item.pop("user_id", None)
            item["mine"] = uid is not None and owner == uid
            posts.append(item)
    except Exception:
        posts = []
        total = 0
    finally:
        conn.close()

    return {"posts": posts, "total": total, "page": page, "per_page": per_page}


@router.post("/bimae")
def create_bimae(post: BimaePostCreate, request: Request):
    """작성은 디스코드 로그인 필수 — 익명 지목 글로 인한 분쟁·명예훼손 위험을 줄인다."""
    uid = current_user_id(request)
    if uid is None:
        raise HTTPException(status_code=401, detail="로그인 후 작성할 수 있습니다.")
    if not post.nickname.strip():
        raise HTTPException(status_code=400, detail="닉네임을 입력해주세요")
    image_url = (post.image_url or "").strip() or None
    if image_url and not image_url.startswith("https://"):
        raise HTTPException(status_code=400, detail="이미지 주소는 https:// 로 시작해야 합니다")

    try:
        conn = get_connection()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")

    try:
        author = _display_name(conn, uid)
        today_count = conn.execute(
            "SELECT COUNT(*) FROM bimae_posts WHERE user_id=? AND created_at >= datetime('now', '-1 day')",
            [uid],
        ).fetchone()[0]
        if today_count >= DAILY_POST_LIMIT:
            raise HTTPException(status_code=429, detail=f"하루 {DAILY_POST_LIMIT}건까지 작성할 수 있습니다")
        cur = conn.execute(
            """INSERT INTO bimae_posts (nickname, job_class, level, reason, image_url, author, user_id)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [
                post.nickname.strip(),
                post.job_class,
                post.level,
                (post.reason or "").strip() or None,
                image_url,
                author,
                uid,
            ],
        )
        conn.commit()
        new_id = cur.lastrowid
        row = conn.execute(f"SELECT {_PUBLIC_COLUMNS} FROM bimae_posts WHERE id = ?", [new_id]).fetchone()
        return {"post": {**dict(row), "mine": True}}
    finally:
        conn.close()


@router.post("/bimae/{post_id}/vote")
def vote_bimae(post_id: int, vote: BimaeVote, request: Request):
    if vote.vote not in ("up", "down"):
        raise HTTPException(status_code=400, detail="vote는 'up' 또는 'down'")

    # 만료된 쿨다운 항목 정리 (메모리 누수 방지)
    _purge_expired_cooldowns()

    # IP 기반 쿨다운 체크
    client_ip = request.client.host if request.client else "unknown"
    cooldown_key = f"{client_ip}:{post_id}"
    now = time.time()
    last_vote = _vote_cooldowns.get(cooldown_key, 0)
    if now - last_vote < VOTE_COOLDOWN_SEC:
        remaining = int(VOTE_COOLDOWN_SEC - (now - last_vote)) + 1
        raise HTTPException(status_code=429, detail=f"{remaining}초 후 다시 투표할 수 있습니다")
    _vote_cooldowns[cooldown_key] = now

    try:
        conn = get_connection()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")

    try:
        row = conn.execute("SELECT * FROM bimae_posts WHERE id = ?", [post_id]).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="게시글을 찾을 수 없습니다")

        col = "upvotes" if vote.vote == "up" else "downvotes"
        conn.execute(f"UPDATE bimae_posts SET {col} = {col} + 1 WHERE id = ?", [post_id])
        conn.commit()

        updated = conn.execute(f"SELECT {_PUBLIC_COLUMNS} FROM bimae_posts WHERE id = ?", [post_id]).fetchone()
        return {"post": dict(updated)}
    finally:
        conn.close()


@router.delete("/bimae/{post_id}")
def delete_bimae(post_id: int, request: Request):
    """관리자(X-Admin-Password) 또는 작성자 본인만 삭제."""
    admin_pw = os.environ.get("GAME_ADMIN_PASSWORD", "")
    is_admin = bool(admin_pw) and request.headers.get("X-Admin-Password", "") == admin_pw
    uid = current_user_id(request)
    try:
        conn = get_connection()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")

    try:
        row = conn.execute("SELECT id, user_id FROM bimae_posts WHERE id = ?", [post_id]).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="게시글을 찾을 수 없습니다")
        if not is_admin and (uid is None or row["user_id"] != uid):
            raise HTTPException(status_code=403, detail="작성자 또는 관리자만 삭제할 수 있습니다.")
        conn.execute("DELETE FROM bimae_posts WHERE id = ?", [post_id])
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
