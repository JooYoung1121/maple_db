"""길드 이벤트 플랫폼 API — 규칙은 api/guild_contests.py, 참가·투표 엔진은 api/tree_contest.py.

- 목록·상세: 누구나(임시 저장 이벤트는 숨김). 참여·투표·이미지 열람은 디스코드 로그인 + 길드 서버 멤버만.
- 관리: X-Admin-Password (GAME_ADMIN_PASSWORD)
"""
import sqlite3
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from api import guild_contests as gc
from api import tree_contest as tc
from api.routes.tree_contest import (
    CaptionBody, JoinBody, KickBody, NicknameBody, PostBody, TeamActionBody, TeamBody, TitleBody, VoteBody, _require_admin,
    VOTE_MEMBER_MAX_AGE, member_id, photo_response, read_image,
)
from crawler.db import get_connection

router = APIRouter()


def _ensure() -> None:
    try:
        conn = get_connection()
        try:
            gc.ensure_tables(conn)
        finally:
            conn.close()
    except Exception:
        pass


_ensure()


def _run(fn, *args, **kwargs):
    conn = get_connection()
    try:
        return fn(conn, *args, **kwargs)
    except tc.ContestError as e:
        raise HTTPException(status_code=e.status, detail=e.message)
    except sqlite3.IntegrityError:
        # 같은 요청이 거의 동시에 두 번 온 경우(버튼 연타) — 먼저 온 것만 저장된다
        raise HTTPException(status_code=409, detail="이미 처리됐습니다. 새로고침해 주세요.")
    finally:
        conn.close()


class CreateBody(BaseModel):
    key: str
    title: str
    summary: str = ""
    emoji: str = "🎉"
    settings: Optional[dict[str, Any]] = None


class UpdateBody(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    emoji: Optional[str] = None
    status: Optional[str] = None
    settings: Optional[dict[str, Any]] = None


# ── 관리자 (경로가 {key}보다 먼저 와야 한다) ──────────────────
@router.get("/guild-contests/admin/list")
def admin_list(request: Request):
    _require_admin(request)
    return {"events": _run(gc.list_events, True)}


@router.post("/guild-contests/admin")
def admin_create(body: CreateBody, request: Request):
    _require_admin(request)
    return _run(gc.create_event, body.key, body.title, body.summary, body.emoji, body.settings)


@router.get("/guild-contests/admin/{key}")
def admin_event(key: str, request: Request):
    _require_admin(request)
    return _run(gc.admin_event, key)


@router.put("/guild-contests/admin/{key}")
def admin_update(key: str, body: UpdateBody, request: Request):
    _require_admin(request)
    meta = {k: v for k, v in body.model_dump(exclude={"settings"}).items() if v is not None}
    return _run(gc.update_event, key, meta, body.settings)


@router.delete("/guild-contests/admin/{key}")
def admin_delete(key: str, request: Request):
    _require_admin(request)
    _run(gc.delete_event, key)
    return {"ok": True}


@router.get("/guild-contests/admin/{key}/teams/{team_id}/image")
def admin_team_image(key: str, team_id: int, request: Request):
    _require_admin(request)
    data, mime = _run(gc.admin_run, key, tc.admin_team_image, team_id)
    return Response(content=data, media_type=mime, headers={"Cache-Control": "no-store"})


@router.post("/guild-contests/admin/{key}/teams/{team_id}")
def admin_team_action(key: str, team_id: int, body: TeamActionBody, request: Request):
    _require_admin(request)
    _run(gc.admin_run, key, tc.admin_team_action, team_id, body.action, body.value)
    return {"ok": True}


@router.delete("/guild-contests/admin/{key}/people/{user_id}")
def admin_remove_person(key: str, user_id: int, request: Request):
    _require_admin(request)
    _run(gc.admin_run, key, tc.admin_remove_person, user_id)
    return {"ok": True}


@router.post("/guild-contests/admin/{key}/notice-photos")
async def admin_add_notice_photo(key: str, request: Request, caption: str = ""):
    _require_admin(request)
    data = await read_image(request)
    return {"notice_photos": _run(gc.admin_run, key, tc.admin_add_notice_photo, data, caption)}


@router.put("/guild-contests/admin/{key}/notice-photos/{photo_id}")
def admin_update_notice_photo(key: str, photo_id: int, body: CaptionBody, request: Request):
    _require_admin(request)
    return {"notice_photos": _run(gc.admin_run, key, tc.admin_update_notice_photo, photo_id, body.caption)}


@router.delete("/guild-contests/admin/{key}/notice-photos/{photo_id}")
def admin_delete_notice_photo(key: str, photo_id: int, request: Request):
    _require_admin(request)
    return {"notice_photos": _run(gc.admin_run, key, tc.admin_delete_notice_photo, photo_id)}


@router.delete("/guild-contests/admin/{key}/posts/{post_id}")
def admin_delete_post(key: str, post_id: int, request: Request):
    _require_admin(request)
    return {"posts": _run(gc.admin_run, key, tc.admin_delete_post, post_id)}


@router.get("/guild-contests/admin/{key}/board-photos/{photo_id}")
def admin_board_photo(key: str, photo_id: int, request: Request):
    _require_admin(request)
    return photo_response(*_run(gc.admin_run, key, tc.admin_board_photo, photo_id))


# ── 공개 ────────────────────────────────────────────────
@router.get("/guild-contests")
def list_events():
    return {"events": _run(gc.list_events, False)}


@router.get("/guild-contests/{key}")
def overview(key: str, request: Request):
    return _run(gc.event_overview, key, member_id(request))


@router.get("/guild-contests/{key}/space")
def participant_space(key: str, request: Request):
    return _run(gc.run_read, key, tc.participant_space, member_id(request))


@router.post("/guild-contests/{key}/nickname")
def register_nickname(key: str, body: NicknameBody, request: Request):
    return _run(gc.run_action, key, tc.register_nickname, member_id(request), body.nickname)


@router.post("/guild-contests/{key}/teams")
def create_team(key: str, body: TeamBody, request: Request):
    return _run(gc.run_action, key, tc.create_team, member_id(request), body.name)


@router.post("/guild-contests/{key}/teams/join")
def join_team(key: str, body: JoinBody, request: Request):
    return _run(gc.run_action, key, tc.join_team, member_id(request), body.code)


@router.post("/guild-contests/{key}/teams/leave")
def leave_team(key: str, request: Request):
    return _run(gc.run_action, key, tc.leave_team, member_id(request))


@router.post("/guild-contests/{key}/teams/kick")
def kick_member(key: str, body: KickBody, request: Request):
    return _run(gc.run_action, key, tc.kick_member, member_id(request), body.nickname)


@router.put("/guild-contests/{key}/teams/title")
def set_title(key: str, body: TitleBody, request: Request):
    return _run(gc.run_action, key, tc.set_title, member_id(request), body.title)


@router.post("/guild-contests/{key}/teams/image")
async def submit_image(key: str, request: Request):
    uid = await run_in_threadpool(member_id, request)
    await run_in_threadpool(_run, gc.run_action, key, tc.check_can_submit, uid)
    data = await read_image(request, "이미지")
    return await run_in_threadpool(_run, gc.run_action, key, tc.submit_image, uid, data)


@router.get("/guild-contests/{key}/teams/{team_id}/image")
def team_image(key: str, team_id: int, request: Request):
    data, mime = _run(gc.run_read, key, tc.team_image, member_id(request), team_id)
    return Response(content=data, media_type=mime, headers={"Cache-Control": "private, max-age=300"})


@router.post("/guild-contests/{key}/vote")
def cast_vote(key: str, body: VoteBody, request: Request):
    return _run(gc.run_action, key, tc.cast_vote, member_id(request, VOTE_MEMBER_MAX_AGE), body.team_id)


@router.get("/guild-contests/{key}/team-posts")
def team_posts(key: str, request: Request):
    return _run(gc.run_read, key, tc.team_posts, member_id(request))


@router.post("/guild-contests/{key}/team-posts")
def add_team_post(key: str, body: PostBody, request: Request):
    return _run(gc.run_action, key, tc.add_team_post, member_id(request), body.body, body.photo_ids)


@router.delete("/guild-contests/{key}/team-posts/{post_id}")
def delete_team_post(key: str, post_id: int, request: Request):
    return _run(gc.run_action, key, tc.delete_team_post, member_id(request), post_id)


@router.post("/guild-contests/{key}/posts")
def add_post(key: str, body: PostBody, request: Request):
    _run(gc.run_action, key, tc.add_post, member_id(request), body.body, body.photo_ids)
    return {"ok": True}


@router.delete("/guild-contests/{key}/posts/{post_id}")
def delete_post(key: str, post_id: int, request: Request):
    _run(gc.run_action, key, tc.delete_post, member_id(request), post_id)
    return {"ok": True}


@router.post("/guild-contests/{key}/photos")
async def upload_photo(key: str, request: Request, scope: str = "board"):
    uid = await run_in_threadpool(member_id, request)
    await run_in_threadpool(_run, gc.run_action, key, tc.require_team_member, uid)
    data = await read_image(request)
    return await run_in_threadpool(_run, gc.run_action, key, tc.upload_photo, uid, scope, data)


@router.get("/guild-contests/{key}/photos/{photo_id}")
def get_photo(key: str, photo_id: int, request: Request):
    # 임시 저장 이벤트의 공지 사진도 관리자 화면 미리보기에서 보이도록 상태는 따지지 않는다(이벤트 존재만 확인)
    return photo_response(*_run(gc.admin_run, key, tc.get_photo, member_id(request), photo_id))
