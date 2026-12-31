"""디스코드 알림 — 개인 DM(항목별로 본인이 켠 것만)과 봇 전송 공용 도우미.

- notify_prefs 에 행이 있으면 켠 것. 기본은 모두 꺼짐이고, 유저 데이터라 시드 동기화 대상이 아니다.
- 라우트 대부분이 스레드에서 도는 일반 def 라 asyncio.create_task 를 쓸 수 없다. 봇에게 시킬 일은 spawn 으로 넘긴다.
- 전송은 한 명씩 간격을 두고 한다. DM 이 막힌 계정은 알림을 꺼서 실패가 쌓이지 않게 한다.
"""
from __future__ import annotations

import asyncio
import os
from concurrent.futures import Future
from typing import Callable, Iterable, Optional

import discord

from api.discord_bot import get_bot
from crawler.db import get_connection

TOPICS = {
    "guild": ("길드 공지·이벤트", "추억길드 공지와 길드원이 연 이벤트가 올라오면"),
    "official": ("공홈 소식", "메이플랜드 공홈에 새 공지·이벤트가 올라오면"),
    "weekly": ("주간 메랜", "새 호가 나오면"),
    "liar_open": ("라이어게임 모집", "길드원이 디스코드에 모집을 알리면"),
    "liar_start": ("내 라이어게임 시작", "참가한 방이 시작할 때 사이트를 보고 있지 않으면"),
}
DM_GAP_SECONDS = 0.5
BLOCKED_CODES = {50007, 50278}  # DM 차단 · 함께 있는 서버 없음
NO_MENTION = discord.AllowedMentions.none()
_dm_lock = asyncio.Lock()


def site_url(path: str) -> str:
    return os.environ.get("PUBLIC_SITE_URL", "https://memorymapledb.up.railway.app").rstrip("/") + path


def ensure_table(conn) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS notify_prefs (
            user_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            PRIMARY KEY (user_id, topic)
        )"""
    )


def plain(text: str) -> str:
    """닉네임·제목의 마크다운이 서식이나 링크로 보이지 않게 한다."""
    return discord.utils.escape_markdown(str(text)).replace("[", "［").replace("]", "］")


# ---------------------------------------------------------------- 봇에게 맡기기

def spawn(job: Callable[[discord.Client], "asyncio.Future"]) -> Optional[Future]:
    """봇의 이벤트 루프에서 job(bot) 을 돌린다. 봇이 쉬고 있으면 None. 실패는 기록만 한다."""
    bot = get_bot()
    if not bot or not bot.is_ready():
        return None
    future = asyncio.run_coroutine_threadsafe(job(bot), bot.loop)

    def report(done: Future) -> None:
        if not done.cancelled() and done.exception():
            print(f"[notify] 전송 실패: {done.exception()!r}")

    future.add_done_callback(report)
    return future


def message(face: dict, footer: str = "") -> dict:
    """face(title·text·url·button·color) → send/edit 인자."""
    embed = discord.Embed(title=face["title"][:250], description=face.get("text", "")[:3500] or None,
                          color=face.get("color", 0xF39C12))
    if footer:
        embed.set_footer(text=footer)
    view = None
    if face.get("url"):
        view = discord.ui.View()
        view.add_item(discord.ui.Button(style=discord.ButtonStyle.link, url=face["url"], label=face.get("button", "보러 가기")))
    return {"embed": embed, "view": view}


# ---------------------------------------------------------------- 개인 DM

def recipients(topic: str, only: Optional[Iterable[int]] = None, skip: Iterable[int] = ()) -> list[tuple[int, str]]:
    conn = get_connection()
    try:
        ensure_table(conn)
        rows = conn.execute(
            "SELECT u.id, u.discord_id FROM notify_prefs p JOIN users u ON u.id=p.user_id WHERE p.topic=? ORDER BY u.id",
            (topic,),
        ).fetchall()
    finally:
        conn.close()
    skip = set(skip)
    only = None if only is None else set(only)
    return [(r[0], str(r[1])) for r in rows if r[0] not in skip and (only is None or r[0] in only)]


def turn_off(uid: int) -> None:
    conn = get_connection()
    try:
        ensure_table(conn)
        conn.execute("DELETE FROM notify_prefs WHERE user_id=?", (uid,))
        conn.commit()
    finally:
        conn.close()


async def send_dm(bot, discord_id: str, face: dict) -> None:
    user = bot.get_user(int(discord_id)) or await bot.fetch_user(int(discord_id))
    await user.send(allowed_mentions=NO_MENTION,
                    **{k: v for k, v in message(face, "마이페이지 알림 설정에서 끌 수 있습니다.").items() if v is not None})


async def send_dms(bot, topic: str, face: dict, only=None, skip=()) -> int:
    sent = 0
    async with _dm_lock:
        for uid, discord_id in await asyncio.to_thread(recipients, topic, only, skip):
            try:
                await send_dm(bot, discord_id, face)
                sent += 1
            except discord.Forbidden as e:
                if e.code in BLOCKED_CODES:
                    await asyncio.to_thread(turn_off, uid)
                print(f"[notify] DM 거부 user={uid} code={e.code}")
            except Exception as e:
                print(f"[notify] DM 실패 user={uid}: {e!r}")
            await asyncio.sleep(DM_GAP_SECONDS)
    return sent


def dm(topic: str, face: dict, only=None, skip=()) -> None:
    """켠 사람들에게 DM 을 보낸다. 기다리지 않는다."""
    only, skip = (None if only is None else list(only)), list(skip)
    if only == []:
        return
    spawn(lambda bot: send_dms(bot, topic, face, only, skip))


def is_guild_member(uid: Optional[int]) -> bool:
    if uid is None:
        return False
    conn = get_connection()
    try:
        row = conn.execute("SELECT guild_member FROM users WHERE id=?", (uid,)).fetchone()
        return bool(row and row[0] == 1)
    finally:
        conn.close()


def announce_guild(kind: str, title: str, author: str, path: str) -> None:
    """길드 공지·이벤트를 알림 채널과 개인 DM 으로 보낸다."""
    label = "공지" if kind == "announcement" else "이벤트"
    spawn(lambda bot: bot.send_guild_post_embed(kind, title, author))
    dm("guild", {"title": f"📢 길드 {label}: {plain(title)}", "text": f"작성자 {plain(author)}", "url": site_url(path)})


def announce_official(posts: list) -> None:
    """공홈 새 글 — 한 번에 여러 건이 올라와도 DM 은 하나로 묶는다."""
    if not posts:
        return
    lines = [f"• [{plain(p['title'])}]({p['url']})" for p in posts[:10]]
    if len(posts) > 10:
        lines.append(f"외 {len(posts) - 10}건")
    dm("official", {"title": f"📢 메랜 공홈 새 소식 {len(posts)}건", "text": "\n".join(lines),
                    "url": site_url("/news"), "button": "사이트에서 보기", "color": 0x3498DB})
