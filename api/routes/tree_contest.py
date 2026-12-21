"""추억길드 크리스마스 트리 꾸미기 콘테스트 API — 규칙은 api/tree_contest.py.

- 참여·투표·이미지 열람: 디스코드 로그인 + 길드 서버 멤버만
- 참가자 공간: 팀에 속한 사람만
- 관리: X-Admin-Password (GAME_ADMIN_PASSWORD)
"""
import os
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from api import tree_contest as tc
from api.routes.auth import current_user_id
from crawler.db import get_connection

router = APIRouter()


def _ensure() -> None:
    try:
        conn = get_connection()
        try:
            tc.ensure_tables(conn)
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
    finally:
        conn.close()


def _require_admin(request: Request) -> None:
    expected = os.environ.get("GAME_ADMIN_PASSWORD", "")
    if not expected or request.headers.get("X-Admin-Password", "") != expected:
        raise HTTPException(status_code=403, detail="관리자 비밀번호가 맞지 않습니다.")


class NicknameBody(BaseModel):
    nickname: str


class TeamBody(BaseModel):
    name: str


class JoinBody(BaseModel):
    code: str


class KickBody(BaseModel):
    nickname: str


class VoteBody(BaseModel):
    team_id: int


class PostBody(BaseModel):
    body: str


class LayoutBody(BaseModel):
    layout: dict[str, Any]


class SettingsBody(BaseModel):
    settings: dict[str, Any]


class TeamActionBody(BaseModel):
    action: str
    value: Optional[bool] = None


@router.get("/tree-contest")
def overview(request: Request):
    return _run(tc.overview, current_user_id(request))


@router.get("/tree-contest/space")
def participant_space(request: Request):
    return _run(tc.participant_space, current_user_id(request))


@router.post("/tree-contest/nickname")
def register_nickname(body: NicknameBody, request: Request):
    return _run(tc.register_nickname, current_user_id(request), body.nickname)


@router.post("/tree-contest/teams")
def create_team(body: TeamBody, request: Request):
    return _run(tc.create_team, current_user_id(request), body.name)


@router.post("/tree-contest/teams/join")
def join_team(body: JoinBody, request: Request):
    return _run(tc.join_team, current_user_id(request), body.code)


@router.post("/tree-contest/teams/leave")
def leave_team(request: Request):
    return _run(tc.leave_team, current_user_id(request))


@router.post("/tree-contest/teams/kick")
def kick_member(body: KickBody, request: Request):
    return _run(tc.kick_member, current_user_id(request), body.nickname)


@router.post("/tree-contest/teams/image")
async def submit_image(request: Request):
    """본문은 이미지 바이트 그대로(Content-Type: image/jpeg 등). 브라우저에서 줄여서 보낸다."""
    length = int(request.headers.get("content-length") or 0)
    if length > tc.MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="이미지는 4MB 이하로 올려 주세요.")
    data = await request.body()
    return _run(tc.submit_image, current_user_id(request), data)


@router.get("/tree-contest/teams/{team_id}/image")
def team_image(team_id: int, request: Request):
    data, mime = _run(tc.team_image, current_user_id(request), team_id)
    return Response(content=data, media_type=mime, headers={"Cache-Control": "private, max-age=300"})


@router.post("/tree-contest/vote")
def cast_vote(body: VoteBody, request: Request):
    return _run(tc.cast_vote, current_user_id(request), body.team_id)


@router.post("/tree-contest/posts")
def add_post(body: PostBody, request: Request):
    _run(tc.add_post, current_user_id(request), body.body)
    return {"ok": True}


@router.delete("/tree-contest/posts/{post_id}")
def delete_post(post_id: int, request: Request):
    _run(tc.delete_post, current_user_id(request), post_id)
    return {"ok": True}


@router.get("/tree-contest/team-posts")
def team_posts(request: Request):
    return _run(tc.team_posts, current_user_id(request))


@router.post("/tree-contest/team-posts")
def add_team_post(body: PostBody, request: Request):
    return _run(tc.add_team_post, current_user_id(request), body.body)


@router.delete("/tree-contest/team-posts/{post_id}")
def delete_team_post(post_id: int, request: Request):
    return _run(tc.delete_team_post, current_user_id(request), post_id)


@router.get("/tree-contest/layout")
def get_layout(request: Request):
    return _run(tc.get_layout, current_user_id(request))


@router.put("/tree-contest/layout")
def save_layout(body: LayoutBody, request: Request):
    return _run(tc.save_layout, current_user_id(request), body.layout)


# ── 관리자 ──────────────────────────────────────────────
@router.get("/tree-contest/admin")
def admin_view(request: Request):
    _require_admin(request)
    return _run(tc.admin_view)


@router.put("/tree-contest/admin/settings")
def admin_settings(body: SettingsBody, request: Request):
    _require_admin(request)
    return {"settings": _run(tc.set_settings, body.settings)}


@router.post("/tree-contest/admin/teams/{team_id}")
def admin_team_action(team_id: int, body: TeamActionBody, request: Request):
    _require_admin(request)
    _run(tc.admin_team_action, team_id, body.action, body.value)
    return {"ok": True}


@router.delete("/tree-contest/admin/people/{user_id}")
def admin_remove_person(user_id: int, request: Request):
    _require_admin(request)
    _run(tc.admin_remove_person, user_id)
    return {"ok": True}
