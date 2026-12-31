import asyncio
import os
import sqlite3
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest import mock

import discord
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import notify
from api.routes import auth, guild, guild_events, liar, notifications


def login(uid):
    return {"Cookie": f"{auth.COOKIE_NAME}={auth._make_token(uid)}"}


def forbidden(code):
    return discord.Forbidden(SimpleNamespace(status=403, reason="x"), {"code": code, "message": "x"})


class FakeBot:
    """디스코드 대신 보낸 내용을 모아 두는 봇. 실제 봇처럼 다른 스레드의 루프에서 돈다."""
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()
        self.dms, self.cards, self.edits, self.posts = [], [], [], []
        self.blocked, self.channel_error, self.ready = {}, None, True

    def is_ready(self):
        return self.ready

    def get_user(self, did):
        async def send(**kw):
            if did in self.blocked:
                raise forbidden(self.blocked[did])
            self.dms.append((did, kw["embed"].title))
        return SimpleNamespace(send=send)

    async def fetch_channel(self, cid):
        if self.channel_error:
            raise self.channel_error
        async def send(**kw):
            self.cards.append((cid, kw))
            return SimpleNamespace(id=777)
        return SimpleNamespace(send=send)

    def get_partial_messageable(self, cid):
        async def edit(**kw):
            self.edits.append(kw)
        return SimpleNamespace(get_partial_message=lambda mid: SimpleNamespace(edit=edit))

    async def send_guild_post_embed(self, kind, title, author):
        self.posts.append((kind, title, author))

    def settle(self):
        async def rest():
            for _ in range(200):
                await asyncio.sleep(0.005)
                if len(asyncio.all_tasks()) == 1:
                    return
        asyncio.run_coroutine_threadsafe(rest(), self.loop).result(5)

    def close(self):
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join()
        self.loop.close()


class NotifyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        self.path = tmp.name

        def connect():
            c = sqlite3.connect(self.path)
            c.row_factory = sqlite3.Row
            return c
        c = connect()
        c.executescript("""
            CREATE TABLE users(id INTEGER PRIMARY KEY, discord_id TEXT, guild_member INTEGER, guild_checked_at INTEGER,
                               site_nickname TEXT, guild_nick TEXT, global_name TEXT, username TEXT);
            CREATE TABLE bot_settings(key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE guild_posts(id INTEGER PRIMARY KEY, post_type, title, content, author, created_at);
        """)
        for uid in range(1, 6):
            c.execute("INSERT INTO users(id, discord_id, guild_member, username) VALUES(?,?,?,?)",
                      (uid, str(1000 + uid), 0 if uid == 5 else 1, f"u{uid}"))
        c.commit(); c.close()
        self.connect = connect
        self.bot = FakeBot()
        self.patches = [mock.patch.object(m, "get_connection", connect) for m in (notify, notifications, liar, auth, guild, guild_events)]
        self.patches += [mock.patch.object(notify, "get_bot", lambda: self.bot), mock.patch.object(auth, "_secret_cache", b"t"),
                         mock.patch.object(notify, "DM_GAP_SECONDS", 0), mock.patch.object(liar, "CARD_DELAY", 0.02),
                         mock.patch.object(notify, "_dm_lock", asyncio.Lock()),
                         mock.patch.object(guild, "require_admin", lambda *a: None)]
        for p in self.patches:
            p.start()
        for memory in (liar._seen, liar._card_pending, liar._card_shown, liar._recruited, liar._nudged, notifications._tested):
            memory.clear()
        app = FastAPI()
        for m in (notifications, liar, guild, guild_events):
            app.include_router(m.router, prefix="/api")
        self.client = TestClient(app)

    def tearDown(self):
        self.bot.settle()
        self.bot.close()
        for p in self.patches:
            p.stop()
        os.unlink(self.path)

    def toggle(self, uid, topic, on=True):
        return self.client.put("/api/me/notifications", json={"topic": topic, "on": on}, headers=login(uid))

    def on(self, uid):
        res = self.client.get("/api/me/notifications", headers=login(uid)).json()
        return {t["key"] for t in res["topics"] if t["on"]}

    def titles(self):
        self.bot.settle()
        return list(self.bot.dms)

    # ---- 설정
    def test_default_off_and_first_switch_sends_one_test(self):
        self.assertEqual(self.client.get("/api/me/notifications").status_code, 401)
        self.assertEqual(self.on(1), set())
        self.assertEqual(self.toggle(1, "guild").status_code, 200)
        self.assertEqual(self.toggle(1, "weekly").status_code, 200)
        self.assertEqual(self.on(1), {"guild", "weekly"})
        self.assertEqual(len(self.titles()), 1)
        self.toggle(1, "guild", False); self.toggle(1, "weekly", False); self.toggle(1, "guild")
        self.assertEqual(len(self.titles()), 1)  # 껐다 켜도 시험 DM 이 쌓이지 않는다
        self.assertEqual(self.on(2), set())
        self.assertEqual(self.toggle(1, "nope").status_code, 400)

    def test_cannot_switch_on_when_dm_is_blocked_or_bot_is_down(self):
        self.bot.blocked[1001] = 50007
        self.assertEqual(self.toggle(1, "guild").status_code, 409)
        self.bot.ready = False
        self.assertEqual(self.toggle(2, "guild").status_code, 503)
        self.assertEqual(self.on(1) | self.on(2), set())

    def test_only_blocked_accounts_are_switched_off(self):
        for uid in (1, 2, 3):
            self.toggle(uid, "guild")
        self.bot.blocked.update({1001: 50007, 1002: 40003})
        self.bot.dms.clear()
        notify.dm("guild", {"title": "새 소식"})
        self.assertEqual(self.titles(), [(1003, "새 소식")])
        self.assertEqual([self.on(1), self.on(2), self.on(3)], [set(), {"guild"}, {"guild"}])

    # ---- 길드 소식
    def test_guild_post_reaches_channel_and_subscribers(self):
        self.toggle(1, "guild"); self.toggle(2, "weekly"); self.bot.dms.clear()
        res = self.client.post("/api/guild/posts", json={"post_type": "announcement", "title": "정모", "author": "푸두"})
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(self.titles(), [(1001, "📢 길드 공지: 정모")])
        self.assertEqual(self.bot.posts, [("announcement", "정모", "푸두")])

    def test_only_member_events_are_announced(self):
        c = self.connect()
        c.execute("""CREATE TABLE IF NOT EXISTS guild_events(id INTEGER PRIMARY KEY, title, description, reward, author, owner_token, user_id,
                     deadline, capacity, status DEFAULT 'open', participants_json, result_json, created_at DEFAULT (datetime('now','localtime')))""")
        c.commit(); c.close()
        body = {"title": "룰렛", "author": "손님", "deadline": "2099-01-01T10:00"}
        for headers, count in (({}, 0), (login(5), 0), (login(1), 1)):
            self.assertEqual(self.client.post("/api/guild/events", json=body, headers=headers).status_code, 200)
            self.bot.settle()
            self.assertEqual(len(self.bot.posts), count)

    def test_official_posts_are_one_message(self):
        self.toggle(1, "official"); self.bot.dms.clear()
        notify.announce_official([{"title": f"공지{i}", "url": "https://maple.land/x"} for i in range(12)])
        notify.announce_official([])
        self.assertEqual(self.titles(), [(1001, "📢 메랜 공홈 새 소식 12건")])

    # ---- 라이어게임
    def channel(self):
        c = self.connect()
        c.execute("INSERT INTO bot_settings VALUES('liar_channel_id','55')")
        c.commit(); c.close()

    def room(self, *uids):
        res = self.client.post("/api/liar/rooms", json={"name": "P1"}, headers=login(uids[0])).json()["room"]
        for uid in uids[1:]:
            self.client.post(f"/api/liar/rooms/{res['code']}/join", json={"name": f"P{uid}"}, headers=login(uid))
        return res

    def post(self, code, uid, path="recruit", **body):
        return self.client.post(f"/api/liar/rooms/{code}/{path}", json=body, headers=login(uid))

    def test_recruit_needs_channel_host_and_member(self):
        room = self.room(1, 2)
        self.assertEqual(room["recruit"], "off")
        self.assertEqual(self.post(room["code"], 1).status_code, 409)
        self.channel()
        self.assertEqual(self.post(room["code"], 2).status_code, 403)
        outsider = self.room(5)
        self.assertEqual(outsider["recruit"], "ready")
        self.assertEqual(self.post(outsider["code"], 5).status_code, 403)
        self.assertEqual(self.bot.cards, [])

    def test_card_follows_the_room_without_secrets(self):
        self.channel()
        for uid in (2, 4):
            self.toggle(uid, "liar_open")
        self.bot.dms.clear()
        room = self.room(1, 2); code = room["code"]
        res = self.post(code, 1)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["room"]["recruit"], "sent")
        self.assertEqual([d for d, _ in self.titles()], [1004])  # 이미 방에 있는 사람에게는 보내지 않는다
        cid, card = self.bot.cards[0]
        self.assertEqual(cid, 55)
        self.assertIn("참가자 2명", card["embed"].description)
        self.assertFalse(card["allowed_mentions"].everyone)
        self.assertEqual(self.post(code, 1).status_code, 429)

        self.client.post(f"/api/liar/rooms/{code}/join", json={"name": "**@everyone**"}, headers=login(3))
        self.bot.settle()
        self.assertIn("참가자 3명", self.bot.edits[-1]["embed"].description)
        self.assertIn("\\*\\*", self.bot.edits[-1]["embed"].description)
        self.assertEqual(self.post(code, 1, "action", type="start").status_code, 200)
        self.bot.settle()
        shown = str(self.bot.edits[-1]["embed"].to_dict())
        self.assertIn("게임 중", shown)
        c = self.connect()
        rnd = liar.json.loads(c.execute("SELECT state FROM liar_rooms").fetchone()[0])["round"]; c.close()
        self.assertNotIn(rnd["word"], shown)
        self.assertIn("전체 랜덤", shown)
        for uid in (1, 2, 3):
            self.post(code, uid, "action", type="leave")
        self.bot.settle()
        self.assertIn("종료", self.bot.edits[-1]["embed"].title)
        self.assertIsNone(self.bot.edits[-1]["view"])

    def test_failed_card_can_be_retried(self):
        self.channel()
        self.bot.channel_error = forbidden(50001)
        code = self.room(1)["code"]
        self.assertEqual(self.post(code, 1).status_code, 502)
        self.bot.channel_error = None
        self.assertEqual(self.post(code, 1).status_code, 200)

    def test_sweep_shows_empty_room(self):
        self.channel()
        code = self.room(1)["code"]
        self.post(code, 1); self.bot.settle()
        liar._seen[code] = {p: 0 for p in liar._seen[code]}
        liar.sweep_cards(); self.bot.settle()
        self.assertIn("쉬는 중", self.bot.edits[-1]["embed"].title)
        before = len(self.bot.edits)
        liar.sweep_cards(); self.bot.settle()
        self.assertEqual(len(self.bot.edits), before)

    def test_start_dm_goes_once_to_those_away(self):
        for uid in (1, 2, 3):
            self.toggle(uid, "liar_start")
        self.bot.dms.clear()
        room = self.room(1, 2, 3); code = room["code"]
        c = self.connect()
        ids = {p["uid"]: p["id"] for p in liar.json.loads(c.execute("SELECT state FROM liar_rooms").fetchone()[0])["players"]}; c.close()
        liar._seen[code][ids[2]] = 0
        self.assertEqual(self.post(code, 1, "action", type="start").status_code, 200)
        self.assertEqual([d for d, _ in self.titles()], [1002])
        self.assertIn((code, ids[2]), liar._nudged)
        self.client.get(f"/api/liar/rooms/{code}", headers=login(2))
        self.assertNotIn((code, ids[2]), liar._nudged)


if __name__ == "__main__":
    unittest.main()
