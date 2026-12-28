"""데이터 수정 제안 API — 규칙은 api/data_edits.py, 제안은 길드원 로그인, 승인은 관리자 비밀번호."""
from typing import Any, Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from api import data_edits as de
from api.admin_auth import require_admin
from api.routes.auth import current_user_id, refresh_guild_member
from api.routes.tree_contest import read_image
from crawler.db import get_connection

router = APIRouter()


def _ensure() -> None:
    try:
        conn = get_connection()
        try:
            de.ensure_tables(conn)
        finally:
            conn.close()
    except Exception:
        pass


_ensure()


def _run(fn, *args, **kwargs):
    conn = get_connection()
    try:
        return fn(conn, *args, **kwargs)
    except de.EditError as e:
        raise HTTPException(status_code=e.status, detail=e.message)
    finally:
        conn.close()


def _member(request: Request) -> Optional[int]:
    uid = current_user_id(request)
    refresh_guild_member(uid)
    return uid


def _admin(request: Request) -> None:
    require_admin(request, "관리자 비밀번호가 맞지 않습니다.")


class ProposalBody(BaseModel):
    model_config = {"populate_by_name": True}
    kind: str
    mob_id: Optional[int] = None
    item_id: Optional[int] = None
    id: Optional[int] = None
    changes: Optional[dict[str, Any]] = None
    kills: Optional[int] = None
    drops: Optional[int] = None
    evidence_type: str = ""
    evidence: str = Field(default="", max_length=2000)
    evidence_url: Optional[str] = Field(default=None, max_length=1000)
    origin: Optional[str] = Field(default=None, alias="from")


class DecisionBody(BaseModel):
    action: Literal["approve", "reject", "revert", "reapply"]
    note: str = Field(default="", max_length=300)


@router.get("/data-edits/form")
def form(type: Literal["mob", "item"], id: int):
    def rows(table):
        return [{"key": k, "label": label, "min": low, "max": high} for k, (label, low, high) in table.items()]
    values = _run(de.current_values, type, id)
    return {"values": values, "fields": rows(de.MOB_FIELDS if type == "mob" else de.ITEM_FIELDS) if values else [],
            "evidence": de.EVIDENCE_TYPES, "min_kills": de.MIN_KILLS}


@router.get("/data-edits/mine")
def mine(request: Request):
    return {"proposals": _run(de.mine, _member(request))}


@router.post("/data-edits")
def submit(body: ProposalBody, request: Request):
    return _run(de.submit, _member(request), body.model_dump(by_alias=True, exclude_none=True))


@router.post("/data-edits/{proposal_id}/withdraw")
def withdraw(proposal_id: int, request: Request):
    return _run(de.withdraw, _member(request), proposal_id)


@router.post("/data-edits/{proposal_id}/image")
async def attach_image(proposal_id: int, request: Request):
    uid = await run_in_threadpool(_member, request)
    await run_in_threadpool(_run, de.check_can_attach, uid, proposal_id)
    data = await read_image(request)
    return await run_in_threadpool(_run, de.attach_image, uid, proposal_id, data)


def _image_response(data: bytes, mime: str) -> Response:
    return Response(content=data, media_type=mime, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/data-edits/{proposal_id}/image")
def own_image(proposal_id: int, request: Request):
    return _image_response(*_run(de.image, proposal_id, _member(request)))


@router.get("/data-edits/admin")
def admin_list(request: Request, status: Literal["pending", "approved", "rejected", "withdrawn", "reverted", "conflict", "all"] = Query(default="pending")):
    _admin(request)
    return _run(de.admin_list, status)


@router.post("/data-edits/admin/{proposal_id}")
def admin_decide(proposal_id: int, body: DecisionBody, request: Request):
    _admin(request)
    return _run(de.decide, proposal_id, body.action, body.note)


@router.get("/data-edits/admin/{proposal_id}/image")
def admin_image(proposal_id: int, request: Request):
    _admin(request)
    return _image_response(*_run(de.image, proposal_id, admin=True))
