"""내 디스코드 알림 설정 (마이페이지)."""
import time
from concurrent.futures import TimeoutError as FutureTimeout

import discord
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from api import notify
from api.routes.auth import _require_user
from crawler.db import get_connection

router = APIRouter()

TEST_AGAIN_SECONDS = 600
_tested: dict[int, float] = {}


def _list(conn, uid: int) -> dict:
    on = {r[0] for r in conn.execute("SELECT topic FROM notify_prefs WHERE user_id=?", (uid,))}
    return {"topics": [{"key": k, "label": label, "description": text, "on": k in on}
                       for k, (label, text) in notify.TOPICS.items()]}


@router.get("/me/notifications")
def my_notifications(request: Request):
    uid = _require_user(request)
    conn = get_connection()
    try:
        notify.ensure_table(conn)
        return _list(conn, uid)
    finally:
        conn.close()


class TopicBody(BaseModel):
    topic: str
    on: bool


def _test_dm(uid: int, discord_id: str) -> None:
    """처음 켤 때 실제로 DM 이 가는지 확인한다."""
    if time.time() - _tested.get(uid, 0) < TEST_AGAIN_SECONDS:
        return
    future = notify.spawn(lambda bot: notify.send_dm(bot, discord_id, {
        "title": "🔔 알림이 연결되었습니다", "text": "켜 둔 소식을 여기로 보내 드립니다.",
        "url": notify.site_url("/me"), "button": "알림 설정",
    }))
    if future is None:
        raise HTTPException(status_code=503, detail="디스코드 봇이 잠시 쉬고 있습니다. 조금 뒤에 다시 켜 주세요.")
    try:
        future.result(timeout=15)
    except discord.Forbidden:
        raise HTTPException(status_code=409, detail="봇이 DM을 보낼 수 없습니다. 추억길드 디스코드 서버에 들어와 있는지, "
                            "서버의 개인정보 보호 설정에서 '다이렉트 메시지'가 켜져 있는지 확인해 주세요.")
    except (FutureTimeout, Exception):
        future.cancel()
        raise HTTPException(status_code=502, detail="시험 DM을 보내지 못했습니다. 잠시 후 다시 시도해 주세요.")
    _tested[uid] = time.time()


@router.put("/me/notifications")
def set_notification(body: TopicBody, request: Request):
    uid = _require_user(request)
    if body.topic not in notify.TOPICS:
        raise HTTPException(status_code=400, detail="없는 알림입니다.")
    conn = get_connection()
    try:
        notify.ensure_table(conn)
        conn.commit()
        user = conn.execute("SELECT discord_id FROM users WHERE id=?", (uid,)).fetchone()
        if not user:
            raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
        if body.on:
            if not conn.execute("SELECT 1 FROM notify_prefs WHERE user_id=?", (uid,)).fetchone():
                _test_dm(uid, str(user[0]))
            conn.execute("INSERT OR IGNORE INTO notify_prefs(user_id, topic) VALUES(?,?)", (uid, body.topic))
        else:
            conn.execute("DELETE FROM notify_prefs WHERE user_id=? AND topic=?", (uid, body.topic))
        conn.commit()
        return _list(conn, uid)
    finally:
        conn.close()
