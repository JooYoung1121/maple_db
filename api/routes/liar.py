"""라이어게임 — 방 코드로 모여 각자 기기에서 하는 추리 게임.

- 제시어와 라이어는 서버만 알고, 응답에는 요청한 사람의 카드만 담는다 (_view 가 유일한 출구).
  바보모드에서는 라이어도 자기 역할을 모르므로 응답 모양이 시민과 똑같아야 한다.
- 디스코드 로그인한 사람만 쓴다. 참가자는 계정(uid)으로 구분하므로 계정당 한 자리이고,
  새로고침하거나 다른 기기에서 열어도 자기 자리로 돌아온다. uid 는 응답에 담지 않는다.
- 방장이 모집을 알리면 디스코드 채널에 카드 하나를 올리고, 이후 변화는 그 카드를 고쳐서 보여 준다.
  카드에는 제시어·라이어처럼 판의 비밀에 닿는 값을 넣지 않는다.
- 방 상태는 SQLite(liar_rooms)에 두어 배포로 재시작돼도 판이 이어진다. 마지막 조작 6시간 뒤 정리.
"""
from __future__ import annotations

import asyncio
import json
import random
import re
import secrets
import sqlite3
import time
from collections import Counter
from contextlib import contextmanager
from typing import Optional

import discord
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from api.liar_words import CATEGORIES
from api import notify
from api.routes.auth import _require_user, refresh_guild_member
from crawler.db import get_connection

router = APIRouter()

ROOM_TTL = 6 * 3600
MAX_ROOMS = 300
MIN_PLAYERS, MAX_PLAYERS = 3, 20
ONLINE_SECONDS = 12.0
HOST_AWAY_SECONDS = 60.0  # 방장이 이만큼 안 보이면 다른 사람이 이어받을 수 있다
RANDOM = "랜덤"
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

# 접속 표시는 단일 컨테이너 가정의 메모리 값
_seen: dict[str, dict[str, float]] = {}

CARD_DELAY = 2.0            # 연달아 바뀌면 묶어서 한 번만 고친다
CARD_SWEEP_SECONDS = 300
IDLE_SECONDS = 600          # 모두 이만큼 안 보이면 카드에 '쉬는 중'으로 적는다
RECRUIT_AGAIN_SECONDS = 300 # 방을 바꿔 가며 채널을 도배하지 못하게
_card_pending: set[str] = set()
_card_shown: dict[str, dict] = {}
_recruited: dict[int, float] = {}
_nudged: set[tuple[str, str]] = set()  # 시작 DM 을 이미 보낸 사람 — 돌아오면 지운다


def _conn():
    conn = get_connection()
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS liar_rooms (
            code TEXT PRIMARY KEY,
            state TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1,
            updated_at REAL NOT NULL
        )"""
    )
    conn.commit()
    return conn


@contextmanager
def _transaction():
    """읽고 고쳐 쓰는 동안 다른 사람의 조작이 끼어들지 않게 쓰기 잠금을 먼저 잡는다."""
    conn = _conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def _load(conn, code: str) -> tuple[dict, int]:
    row = conn.execute(
        "SELECT state, version FROM liar_rooms WHERE code=? AND updated_at>=?",
        (code.upper(), time.time() - ROOM_TTL),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="방을 찾을 수 없습니다. 코드를 다시 확인해 주세요.")
    state = json.loads(row[0])
    if any("uid" not in p for p in state["players"]):  # 로그인 전환(v4.63.1) 전에 만든 방
        raise HTTPException(status_code=404, detail="예전에 만든 방입니다. 새로 만들어 주세요.")
    return state, row[1]


def _save(conn, code: str, state: dict, version: int) -> int:
    conn.execute(
        "UPDATE liar_rooms SET state=?, version=?, updated_at=? WHERE code=?",
        (json.dumps(state, ensure_ascii=False), version + 1, time.time(), code.upper()),
    )
    return version + 1


def _bad(message: str, status: int = 400) -> HTTPException:
    return HTTPException(status_code=status, detail=message)


def _clean_name(raw: str) -> str:
    name = re.sub(r"\s+", " ", raw).strip()[:12]
    if not name:
        raise _bad("닉네임을 입력해 주세요.")
    return name


def _norm(text: str) -> str:
    return re.sub(r"[\W_]+", "", text).lower()


def _new_player(uid: int, name: str) -> dict:
    return {"id": secrets.token_hex(4), "uid": uid, "name": name}


def _player(state: dict, uid: int) -> dict:
    for p in state["players"]:
        if p["uid"] == uid:
            return p
    raise _bad("이 방의 참가자가 아닙니다. 다시 입장해 주세요.", 403)


def _touch(code: str, pid: str) -> None:
    _seen.setdefault(code, {})[pid] = time.time()
    _nudged.discard((code, pid))


def _away(code: str, pid: str) -> float:
    now = time.time()
    # 재시작 직후처럼 기록이 없으면 지금부터 센다
    return now - _seen.setdefault(code, {}).setdefault(pid, now)


# ---------------------------------------------------------------- 진행

def _start(state: dict) -> None:
    if len(state["players"]) < MIN_PLAYERS:
        raise _bad(f"{MIN_PLAYERS}명 이상 모이면 시작할 수 있습니다.")
    category = state["category"]
    if category == RANDOM:
        category = random.choice(list(CATEGORIES))
    used = state.setdefault("used", [])
    pool = [w for w in CATEGORIES[category] if w not in used]
    if len(pool) < 2:
        state["used"] = used = [w for w in used if w not in CATEGORIES[category]]
        pool = list(CATEGORIES[category])
    word, fake = random.sample(pool, 2)
    used.append(word)
    order = [p["id"] for p in state["players"]]
    random.shuffle(order)
    state["phase"] = "talk"
    state["round"] = {
        "no": (state.get("round") or {}).get("no", 0) + 1,
        "mode": state["mode"], "category": category, "word": word,
        "fake": fake if state["mode"] == "fool" else None,
        "liar": random.choice(order), "order": order, "turn": 0, "lap": 1,
        "hints": [], "votes": {}, "suspect": None, "guess": None, "winner": None, "reason": None,
        "names": {p["id"]: p["name"] for p in state["players"]},
    }


def _finish(state: dict, winner: Optional[str], reason: str) -> None:
    state["phase"] = "result"
    state["round"].update(winner=winner, reason=reason)


def _tally(state: dict) -> None:
    rnd = state["round"]
    ranked = Counter(rnd["votes"].values()).most_common()
    if not ranked or (len(ranked) > 1 and ranked[0][1] == ranked[1][1]):
        _finish(state, "liar", "tie")
        return
    rnd["suspect"] = ranked[0][0]
    if rnd["suspect"] != rnd["liar"]:
        _finish(state, "liar", "wrong")
    elif rnd["mode"] == "fool":
        _finish(state, "citizen", "caught")
    else:
        state["phase"] = "guess"


def _remove(state: dict, pid: str) -> None:
    """나가거나 내보낸 사람을 뺀다. 진행 중인 판이 멈추지 않게 순서와 투표도 정리한다."""
    state["players"] = [p for p in state["players"] if p["id"] != pid]
    if state["players"] and state["host"] == pid:
        state["host"] = state["players"][0]["id"]
    rnd = state.get("round")
    if not rnd or pid not in rnd["order"] or state["phase"] not in ("talk", "vote", "guess"):
        return
    if pid == rnd["liar"]:
        _finish(state, None, "liar_left")
        return
    at = rnd["order"].index(pid)
    rnd["order"].remove(pid)
    if at < rnd["turn"]:
        rnd["turn"] -= 1
    if len(rnd["order"]) < MIN_PLAYERS and state["phase"] != "guess":
        _finish(state, None, "short")
        return
    rnd["votes"] = {k: v for k, v in rnd["votes"].items() if pid not in (k, v)}
    if state["phase"] == "vote" and len(rnd["votes"]) == len(rnd["order"]):
        _tally(state)


# ---------------------------------------------------------------- 응답

def _view(state: dict, code: str, version: int, me: dict) -> dict:
    rnd = state.get("round")
    phase = state["phase"]
    order = rnd["order"] if rnd else []
    out = {
        "code": code, "version": version, "phase": phase, "me": me["id"], "host": state["host"],
        "category": state["category"], "mode": state["mode"], "min_players": MIN_PLAYERS,
        "players": [{"id": p["id"], "name": p["name"], "playing": p["id"] in order,
                     "voted": bool(rnd and p["id"] in rnd["votes"])} for p in state["players"]],
        "round": None,
    }
    if not rnd or phase == "lobby":
        return out
    mine = None
    if me["id"] in order:
        is_liar = me["id"] == rnd["liar"]
        if rnd["mode"] == "fool":
            mine = {"role": "unknown", "word": rnd["fake"] if is_liar else rnd["word"]}
        else:
            mine = {"role": "liar" if is_liar else "citizen", "word": None if is_liar else rnd["word"]}
    view = {
        "no": rnd["no"], "mode": rnd["mode"], "category": rnd["category"], "order": order,
        "turn": rnd["turn"], "lap": rnd["lap"], "hints": rnd["hints"], "names": rnd["names"],
        "card": mine, "my_vote": rnd["votes"].get(me["id"]), "suspect": None, "result": None,
    }
    if phase in ("guess", "result"):
        view["suspect"] = rnd["suspect"]
        view["votes"] = rnd["votes"]
    if phase == "result":
        view["result"] = {k: rnd[k] for k in ("winner", "reason", "liar", "word", "fake", "guess")}
    out["round"] = view
    return out


def _presence(state: dict, code: str) -> dict:
    away = {p["id"]: _away(code, p["id"]) for p in state["players"]}
    return {
        "online": [pid for pid, sec in away.items() if sec < ONLINE_SECONDS],
        "host_away": away.get(state["host"], 0) >= HOST_AWAY_SECONDS,
    }


def _reply(state: dict, code: str, version: int, me: dict) -> dict:
    room = _view(state, code, version, me)
    room["recruit"] = "sent" if state.get("card") else "ready" if _liar_channel() else "off"
    return {"changed": True, "room": room, **_presence(state, code)}


# ---------------------------------------------------------------- 디스코드 모집 카드

def _liar_channel() -> Optional[int]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT value FROM bot_settings WHERE key='liar_channel_id'").fetchone()
    except sqlite3.OperationalError:  # 봇 설정 표가 없는 DB
        return None
    finally:
        conn.close()
    value = str(row[0]).strip() if row and row[0] else ""
    return int(value) if value.isdigit() else None


def _face(code: str, state: Optional[dict]) -> dict:
    """카드에 적을 내용. state 가 None 이면 끝난 방."""
    if state is None:
        return {"title": "🤥 라이어게임 종료", "text": "방이 닫혔습니다.", "color": 0x95A5A6}
    names = ", ".join(notify.plain(p["name"]) for p in state["players"])
    category = "전체 랜덤" if state["category"] == RANDOM else state["category"]
    playing = state["phase"] in ("talk", "vote", "guess")
    if all(_away(code, p["id"]) >= IDLE_SECONDS for p in state["players"]):
        title, color, note = "쉬는 중", 0x95A5A6, "지금은 방에 아무도 없습니다."
    elif playing:
        title, color, note = "게임 중", 0x3498DB, "지금 들어오면 구경하다가 다음 판부터 함께합니다."
    else:
        title, color, note = "모집 중", 0xF39C12, f"{MIN_PLAYERS}명부터 시작할 수 있습니다."
    return {
        "title": f"🤥 라이어게임 {title}", "color": color, "url": notify.site_url(f"/liar?room={code}"), "button": "참가하기",
        "text": f"**카테고리** {category} · {'바보모드' if state['mode'] == 'fool' else '일반 모드'}\n"
                f"**참가자 {len(state['players'])}명** {names}\n{note}",
    }


def _current_face(code: str) -> dict:
    conn = _conn()
    try:
        return _face(code, _load(conn, code)[0])
    except HTTPException:
        return _face(code, None)
    finally:
        conn.close()


async def _post_card(bot, channel_id: int, face: dict) -> str:
    channel = await bot.fetch_channel(channel_id)
    args = {k: v for k, v in notify.message(face).items() if v is not None}
    return str((await channel.send(allowed_mentions=notify.NO_MENTION, **args)).id)


async def _update_card(bot, code: str, card: dict) -> None:
    await asyncio.sleep(CARD_DELAY)
    _card_pending.discard(code)
    face = await asyncio.to_thread(_current_face, code)
    if _card_shown.get(card["message"]) == face:
        return
    try:
        channel = bot.get_partial_messageable(int(card["channel"]))
        await channel.get_partial_message(int(card["message"])).edit(**notify.message(face))
    except (discord.NotFound, discord.Forbidden) as e:  # 누가 카드를 지웠으면 그대로 둔다
        print(f"[liar] 모집 카드 수정 불가: {e}")
    _card_shown[card["message"]] = face


def _queue_card(code: str, card: Optional[dict]) -> None:
    if not card or not card.get("message") or code in _card_pending:
        return
    _card_pending.add(code)
    if notify.spawn(lambda bot: _update_card(bot, code, card)) is None:
        _card_pending.discard(code)


def sweep_cards() -> None:
    """조작 없이 바뀌는 것(모두 자리 비움, 시간이 지나 닫힌 방)을 카드에 반영한다."""
    conn = _conn()
    try:
        rows = conn.execute("SELECT code, state FROM liar_rooms").fetchall()
    finally:
        conn.close()
    for row in rows:
        _queue_card(row[0], json.loads(row[1]).get("card"))


async def card_job() -> None:
    while True:
        await asyncio.sleep(CARD_SWEEP_SECONDS)
        try:
            await asyncio.to_thread(sweep_cards)
        except Exception as e:
            print(f"[liar] 모집 카드 점검 실패: {e}")


# ---------------------------------------------------------------- API

class NameBody(BaseModel):
    name: str = Field(max_length=40)


class ActionBody(BaseModel):
    type: str = Field(max_length=20)
    value: str = Field(default="", max_length=60)


@router.get("/liar/categories")
def categories():
    return {"random": RANDOM, "categories": list(CATEGORIES)}


@router.post("/liar/rooms")
def create_room(body: NameBody, request: Request):
    me = _new_player(_require_user(request), _clean_name(body.name))
    state = {"host": me["id"], "category": RANDOM, "mode": "normal", "phase": "lobby",
             "players": [me], "round": None, "used": []}
    with _transaction() as conn:
        expired = time.time() - ROOM_TTL
        closed = conn.execute("SELECT code, state FROM liar_rooms WHERE updated_at<?", (expired,)).fetchall()
        conn.execute("DELETE FROM liar_rooms WHERE updated_at<?", (expired,))
        live = {row[0] for row in conn.execute("SELECT code FROM liar_rooms")}
        for gone in set(_seen) - live:
            _seen.pop(gone, None)
        if len(live) >= MAX_ROOMS:
            raise _bad("지금은 방이 너무 많습니다. 잠시 후 다시 시도해 주세요.", 503)
        code = ""
        while not code or code in live:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        conn.execute("INSERT INTO liar_rooms(code, state, version, updated_at) VALUES(?,?,1,?)",
                     (code, json.dumps(state, ensure_ascii=False), time.time()))
    for row in closed:
        _queue_card(row[0], json.loads(row[1]).get("card"))
    _touch(code, me["id"])
    return _reply(state, code, 1, me)


@router.post("/liar/rooms/{code}/join")
def join_room(code: str, body: NameBody, request: Request):
    uid, code = _require_user(request), code.upper()
    name = _clean_name(body.name)
    with _transaction() as conn:
        state, version = _load(conn, code)
        me = next((p for p in state["players"] if p["uid"] == uid), None)
        if me is None:  # 이미 들어와 있는 계정이면 있던 자리 그대로
            if len(state["players"]) >= MAX_PLAYERS:
                raise _bad(f"방이 가득 찼습니다. 최대 {MAX_PLAYERS}명입니다.", 409)
            if any(p["name"].lower() == name.lower() for p in state["players"]):
                raise _bad("같은 닉네임이 이미 있습니다. 다른 이름을 써 주세요.", 409)
            me = _new_player(uid, name)
            state["players"].append(me)
            version = _save(conn, code, state, version)
    _touch(code, me["id"])
    _queue_card(code, state.get("card"))
    return _reply(state, code, version, me)


@router.post("/liar/rooms/{code}/recruit")
def recruit(code: str, request: Request):
    """디스코드 채널에 모집 카드를 올리고, 모집 알림을 켠 사람에게 DM 을 보낸다."""
    uid, code = _require_user(request), code.upper()
    refresh_guild_member(uid)
    if not notify.is_guild_member(uid):
        raise _bad("추억길드 디스코드 서버 멤버만 모집을 알릴 수 있습니다.", 403)
    channel = _liar_channel()
    if not channel:
        raise _bad("모집을 알릴 디스코드 채널이 아직 정해지지 않았습니다.", 409)
    wait = RECRUIT_AGAIN_SECONDS - (time.time() - _recruited.get(uid, 0))
    if wait > 0:
        raise _bad(f"방금 모집을 알렸습니다. {int(wait // 60) + 1}분 뒤에 다시 할 수 있습니다.", 429)
    with _transaction() as conn:
        state, version = _load(conn, code)
        me = _player(state, uid)
        if state["host"] != me["id"]:
            raise _bad("방장만 할 수 있습니다.", 403)
        if state.get("card"):
            raise _bad("이미 디스코드에 알렸습니다.", 409)
        state["card"] = {"channel": str(channel), "message": None}  # 두 번 눌러도 한 장만
        _save(conn, code, state, version)
    _touch(code, me["id"])
    face, message_id = _face(code, state), None
    future = notify.spawn(lambda bot: _post_card(bot, channel, face))
    try:
        message_id = future.result(timeout=15) if future else None
    except BaseException:
        future.cancel()
    card = {"channel": str(channel), "message": message_id} if message_id else None
    try:
        with _transaction() as conn:
            state, version = _load(conn, code)
            state["card"] = card
            version = _save(conn, code, state, version)
    finally:
        _queue_card(code, card)  # 올리는 사이에 들어온 사람이나 닫힌 방을 반영한다
    if not card:
        raise _bad("디스코드에 올리지 못했습니다. 잠시 후 다시 시도해 주세요. 계속되면 운영진에게 알려 주세요.", 502)
    _recruited[uid] = time.time()
    notify.dm("liar_open", {**face, "title": f"🤥 {notify.plain(me['name'])} 님이 라이어게임을 모집합니다"},
              skip=[p["uid"] for p in state["players"]])
    return _reply(state, code, version, me)


@router.get("/liar/rooms/{code}")
def get_room(code: str, request: Request, since: int = 0):
    uid, code = _require_user(request), code.upper()
    conn = _conn()
    try:
        state, version = _load(conn, code)
    finally:
        conn.close()
    me = _player(state, uid)
    _touch(code, me["id"])
    if since == version:
        return {"changed": False, **_presence(state, code)}
    return _reply(state, code, version, me)


@router.post("/liar/rooms/{code}/action")
def act(code: str, body: ActionBody, request: Request):
    uid, code = _require_user(request), code.upper()
    kind, value = body.type, body.value.strip()
    with _transaction() as conn:
        state, version = _load(conn, code)
        me = _player(state, uid)
        _touch(code, me["id"])
        phase, rnd = state["phase"], state.get("round")
        host = state["host"] == me["id"]

        def need(*phases: str) -> None:
            if phase not in phases:
                raise _bad("이미 다음 단계로 넘어갔습니다.", 409)

        def need_host() -> None:
            if not host:
                raise _bad("방장만 할 수 있습니다.", 403)

        if kind == "leave":
            _remove(state, me["id"])
            if state["players"]:
                _save(conn, code, state, version)
            else:
                conn.execute("DELETE FROM liar_rooms WHERE code=?", (code,))
                _seen.pop(code, None)
            _queue_card(code, state.get("card"))
            return {"left": True}
        if kind == "claim_host":
            if _away(code, state["host"]) < HOST_AWAY_SECONDS:
                raise _bad("방장이 아직 접속해 있습니다.", 409)
            state["host"] = me["id"]
        elif kind == "kick":
            need_host()
            if value == me["id"] or not any(p["id"] == value for p in state["players"]):
                raise _bad("내보낼 사람을 찾을 수 없습니다.")
            _remove(state, value)
        elif kind == "category":
            need_host(); need("lobby")
            if value != RANDOM and value not in CATEGORIES:
                raise _bad("없는 카테고리입니다.")
            state["category"] = value
        elif kind == "mode":
            need_host(); need("lobby")
            if value not in ("normal", "fool"):
                raise _bad("없는 모드입니다.")
            state["mode"] = value
        elif kind == "start":
            need_host(); need("lobby", "result")
            _start(state)
        elif kind == "lobby":
            need_host(); need("result")
            state["phase"] = "lobby"
        elif kind in ("hint", "skip"):
            need("talk")
            if rnd["turn"] >= len(rnd["order"]):
                raise _bad("모두 설명을 마쳤습니다.", 409)
            speaker = rnd["order"][rnd["turn"]]
            if kind == "skip":
                need_host()
                if value != speaker:  # 화면이 늦은 방장이 엉뚱한 사람을 넘기지 않게
                    raise _bad("이미 다음 차례로 넘어갔습니다.", 409)
                rnd["hints"].append({"id": speaker, "lap": rnd["lap"], "text": "", "skipped": True})
            else:
                if speaker != me["id"]:
                    raise _bad("아직 내 차례가 아닙니다.", 409)
                own = rnd["word"] if me["id"] != rnd["liar"] else rnd["fake"]
                if own and _norm(own) in _norm(value):
                    raise _bad("제시어를 그대로 쓰면 안 됩니다. 돌려서 설명해 주세요.")
                rnd["hints"].append({"id": speaker, "lap": rnd["lap"], "text": value, "skipped": False})
            rnd["turn"] += 1
        elif kind == "lap":
            need_host(); need("talk")
            if rnd["turn"] < len(rnd["order"]):
                raise _bad("이번 바퀴가 아직 끝나지 않았습니다.", 409)
            rnd["turn"], rnd["lap"] = 0, rnd["lap"] + 1
        elif kind == "open_vote":
            need_host(); need("talk")
            state["phase"] = "vote"
        elif kind == "vote":
            need("vote")
            if me["id"] not in rnd["order"]:
                raise _bad("이번 판 참가자만 투표할 수 있습니다.", 403)
            if value not in rnd["order"] or value == me["id"]:
                raise _bad("나를 뺀 참가자 중에서 골라 주세요.")
            rnd["votes"][me["id"]] = value
            if len(rnd["votes"]) == len(rnd["order"]):
                _tally(state)
        elif kind == "close_vote":
            need_host(); need("vote")
            if not rnd["votes"]:
                raise _bad("아직 아무도 투표하지 않았습니다.", 409)
            _tally(state)
        elif kind == "guess":
            need("guess")
            if me["id"] != rnd["liar"]:
                raise _bad("라이어만 정답을 말할 수 있습니다.", 403)
            if not _norm(value):
                raise _bad("정답을 입력해 주세요.")
            rnd["guess"] = value
            right = _norm(value) == _norm(rnd["word"])
            _finish(state, "liar" if right else "citizen", "guessed" if right else "missed")
        elif kind == "close_guess":
            need_host(); need("guess")
            _finish(state, "citizen", "missed")
        else:
            raise _bad("알 수 없는 조작입니다.")
        version = _save(conn, code, state, version)
    _queue_card(code, state.get("card"))
    if kind == "start":
        away = [p for p in state["players"] if (code, p["id"]) not in _nudged and _away(code, p["id"]) >= ONLINE_SECONDS]
        _nudged.update((code, p["id"]) for p in away)
        notify.dm("liar_start", {"title": "🤥 라이어게임이 시작됐습니다", "text": "내 카드를 확인하고 차례를 기다려 주세요.",
                                 "url": notify.site_url(f"/liar?room={code}"), "button": "방으로 가기"},
                  only=[p["uid"] for p in away])
    return _reply(state, code, version, me)
