import json
import os
import random
import sqlite3
import tempfile
import time
import unittest
from unittest import mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.liar_words import CATEGORIES
from api.routes import auth, liar


def login(uid):
    """로그인한 계정의 쿠키 헤더."""
    return {"Cookie": f"{auth.COOKIE_NAME}={auth._make_token(uid)}"}


class LiarWordTests(unittest.TestCase):
    def test_categories_are_complete(self):
        asked = "음식 장소 직업 동물 스포츠 스포츠선수 과일 나라 수도 악기 랜드마크 영화 드라마 배우 가수 아이돌 코미디언 캐릭터 만화 게임".split()
        for name in asked + ["메이플"]:
            self.assertGreaterEqual(len(CATEGORIES[name]), 40, name)
        for name, words in CATEGORIES.items():
            normalized = [liar._norm(w) for w in words]
            self.assertTrue(all(normalized), name)
            self.assertEqual(len(set(normalized)), len(words), name)


class LiarGameTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        self.path = tmp.name
        self.patch = mock.patch.object(liar, "get_connection", lambda: sqlite3.connect(self.path))
        self.patch.start()
        self.secret_patch = mock.patch.object(auth, "_secret_cache", b"test")
        self.secret_patch.start()
        liar._seen.clear()
        app = FastAPI()
        app.include_router(liar.router, prefix="/api")
        self.client = TestClient(app)

    def tearDown(self):
        self.patch.stop()
        self.secret_patch.stop()
        os.unlink(self.path)

    # ---- 도우미
    def room(self, n=4, mode="normal", category="음식"):
        res = self.client.post("/api/liar/rooms", json={"name": "P0"}, headers=login(100)).json()
        code, tokens = res["room"]["code"], [login(100)]
        ids = [res["room"]["me"]]
        for i in range(1, n):
            r = self.client.post(f"/api/liar/rooms/{code}/join", json={"name": f"P{i}"}, headers=login(100 + i)).json()
            tokens.append(login(100 + i)); ids.append(r["room"]["me"])
        self.code, self.tok = code, dict(zip(ids, tokens))
        self.host = ids[0]
        self.ok(self.host, "category", category)
        self.ok(self.host, "mode", mode)
        return ids

    def do(self, pid, kind, value=""):
        return self.client.post(f"/api/liar/rooms/{self.code}/action", json={"type": kind, "value": value},
                                headers=self.tok[pid])

    def ok(self, pid, kind, value=""):
        res = self.do(pid, kind, value)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json().get("room")

    def view(self, pid):
        return self.client.get(f"/api/liar/rooms/{self.code}", headers=self.tok[pid])

    def secret(self):
        c = sqlite3.connect(self.path)
        state = json.loads(c.execute("SELECT state FROM liar_rooms").fetchone()[0])
        c.close()
        return state["round"]

    def vote_all(self, ids, target, other):
        self.ok(self.host, "open_vote")
        for pid in ids:
            self.ok(pid, "vote", target if pid != target else other)

    # ---- 로그인
    def test_login_is_required(self):
        self.room()
        base = f"/api/liar/rooms/{self.code}"
        forged = {"Cookie": f"{auth.COOKIE_NAME}=100.9999999999.forged"}
        for headers in ({}, forged):
            self.assertEqual(self.client.post("/api/liar/rooms", json={"name": "A"}, headers=headers).status_code, 401)
            self.assertEqual(self.client.post(base + "/join", json={"name": "A"}, headers=headers).status_code, 401)
            self.assertEqual(self.client.get(base, headers=headers).status_code, 401)
            self.assertEqual(self.client.post(base + "/action", json={"type": "start"}, headers=headers).status_code, 401)
        self.assertEqual(self.client.get(base, headers=login(999)).status_code, 403)

    def test_same_account_keeps_one_seat(self):
        ids = self.room()
        self.ok(self.host, "start")
        again = self.client.post(f"/api/liar/rooms/{self.code}/join", json={"name": "다른이름"}, headers=login(101)).json()["room"]
        self.assertEqual(again["me"], ids[1])
        self.assertEqual([p["name"] for p in again["players"]], ["P0", "P1", "P2", "P3"])

    def test_room_from_before_login_is_closed(self):
        self.room()
        c = sqlite3.connect(self.path)
        state = json.loads(c.execute("SELECT state FROM liar_rooms").fetchone()[0])
        for p in state["players"]:
            p.pop("uid")
        c.execute("UPDATE liar_rooms SET state=?", (json.dumps(state),)); c.commit(); c.close()
        self.assertEqual(self.view(self.host).status_code, 404)

    # ---- 비밀 유지
    def test_only_own_card_is_sent(self):
        ids = self.room()
        self.ok(self.host, "start")
        rnd = self.secret()
        for pid in ids:
            text = self.view(pid).text
            room = json.loads(text)["room"]
            if pid == rnd["liar"]:
                self.assertEqual(room["round"]["card"], {"role": "liar", "word": None})
                self.assertNotIn(rnd["word"], text)
            else:
                self.assertEqual(room["round"]["card"], {"role": "citizen", "word": rnd["word"]})
                self.assertNotIn('"liar"', text)
            self.assertNotIn("uid", text)

    def test_fool_mode_does_not_tell_the_liar(self):
        ids = self.room(mode="fool")
        self.ok(self.host, "start")
        rnd = self.secret()
        self.assertNotEqual(rnd["word"], rnd["fake"])
        self.assertIn(rnd["fake"], CATEGORIES["음식"])
        shapes = set()
        for pid in ids:
            text = self.view(pid).text
            card = json.loads(text)["room"]["round"]["card"]
            shapes.add((card["role"], tuple(card)))
            mine, other = (rnd["fake"], rnd["word"]) if pid == rnd["liar"] else (rnd["word"], rnd["fake"])
            self.assertEqual(card["word"], mine)
            self.assertNotIn(f'"{other}"', text)
            self.assertNotIn('"fake"', text)
            self.assertNotIn('"liar"', text)
        self.assertEqual(len(shapes), 1)

    def test_votes_stay_hidden_until_tally(self):
        ids = self.room()
        self.ok(self.host, "start"); self.ok(self.host, "open_vote")
        self.ok(ids[1], "vote", ids[2])
        room = self.view(ids[3]).json()["room"]
        self.assertNotIn("votes", room["round"])
        self.assertIsNone(room["round"]["my_vote"])
        self.assertTrue(next(p for p in room["players"] if p["id"] == ids[1])["voted"])

    # ---- 승패
    def test_caught_liar_can_steal_with_right_guess(self):
        for guess_right, winner in ((True, "liar"), (False, "citizen")):
            ids = self.room(category="랜드마크")
            self.ok(self.host, "start")
            rnd = self.secret_for()
            other = next(p for p in ids if p != rnd["liar"])
            self.vote_all(ids, rnd["liar"], other)
            self.assertEqual(self.view(other).json()["room"]["phase"], "guess")
            self.assertNotIn(rnd["word"], self.view(rnd["liar"]).text)
            self.assertEqual(self.do(other, "guess", rnd["word"]).status_code, 403)
            guess = rnd["word"].replace(" ", "") if guess_right else "모르겠다"
            room = self.ok(rnd["liar"], "guess", guess)
            self.assertEqual(room["round"]["result"]["winner"], winner)
            self.assertEqual(room["round"]["result"]["word"], rnd["word"])

    def secret_for(self):
        c = sqlite3.connect(self.path)
        state = json.loads(c.execute("SELECT state FROM liar_rooms WHERE code=?", (self.code,)).fetchone()[0])
        c.close()
        return state["round"]

    def test_wrong_suspect_and_tie_are_liar_wins(self):
        ids = self.room()
        self.ok(self.host, "start")
        liar_id = self.secret()["liar"]
        a, b = [p for p in ids if p != liar_id][:2]
        self.vote_all(ids, a, b)
        res = self.view(a).json()["room"]["round"]["result"]
        self.assertEqual((res["winner"], res["reason"]), ("liar", "wrong"))
        self.ok(self.host, "start"); self.ok(self.host, "open_vote")
        for i, pid in enumerate(ids):
            self.ok(pid, "vote", ids[i ^ 1])
        res = self.view(a).json()["room"]["round"]["result"]
        self.assertEqual((res["winner"], res["reason"]), ("liar", "tie"))

    def test_fool_mode_ends_when_caught(self):
        ids = self.room(mode="fool")
        self.ok(self.host, "start")
        target = self.secret()["liar"]
        self.vote_all(ids, target, next(p for p in ids if p != target))
        res = self.view(ids[0]).json()["room"]["round"]["result"]
        self.assertEqual((res["winner"], res["reason"]), ("citizen", "caught"))
        self.assertTrue(res["fake"])

    # ---- 차례와 권한
    def test_turns_hints_and_laps(self):
        ids = self.room()
        self.ok(self.host, "start")
        rnd = self.secret()
        first, second = rnd["order"][:2]
        self.assertEqual(self.do(second, "hint", "먼저").status_code, 409)
        if first != rnd["liar"]:
            self.assertEqual(self.do(first, "hint", f"이건 {rnd['word']}").status_code, 400)
        self.ok(first, "hint", "자주 먹어요")
        self.assertEqual(self.do(self.host, "lap").status_code, 409)
        self.assertEqual(self.do(self.host, "skip", first).status_code, 409)
        self.ok(self.host, "skip", second)
        for pid in rnd["order"][2:]:
            self.ok(pid, "hint")
        room = self.ok(self.host, "lap")
        self.assertEqual((room["round"]["turn"], room["round"]["lap"], len(room["round"]["hints"])), (0, 2, 4))

    def test_permissions_and_minimum(self):
        ids = self.room(n=2)
        self.assertEqual(self.do(self.host, "start").status_code, 400)
        for kind, value in (("start", ""), ("category", "과일"), ("mode", "fool"), ("kick", ids[0])):
            self.assertEqual(self.do(ids[1], kind, value).status_code, 403, kind)
        self.assertEqual(self.do(self.host, "category", "없는것").status_code, 400)
        self.assertEqual(self.client.get(f"/api/liar/rooms/{self.code}").status_code, 401)
        self.assertEqual(self.client.get("/api/liar/rooms/ZZZZZZ", headers=login(100)).status_code, 404)
        dup = self.client.post(f"/api/liar/rooms/{self.code}/join", json={"name": " p0 "}, headers=login(500))
        self.assertEqual(dup.status_code, 409)
        self.assertEqual(self.do(ids[1], "vote", ids[0]).status_code, 409)

    def test_vote_rules_and_late_joiner(self):
        ids = self.room()
        self.ok(self.host, "start")
        late = self.client.post(f"/api/liar/rooms/{self.code}/join", json={"name": "늦음"}, headers=login(600)).json()
        self.assertIsNone(late["room"]["round"]["card"])
        self.tok[late["room"]["me"]] = login(600)
        self.ok(self.host, "open_vote")
        self.assertEqual(self.do(late["room"]["me"], "vote", ids[0]).status_code, 403)
        self.assertEqual(self.do(ids[0], "vote", ids[0]).status_code, 400)
        self.assertEqual(self.do(ids[0], "vote", late["room"]["me"]).status_code, 400)

    # ---- 이탈
    def test_leaving_keeps_the_round_moving(self):
        ids = self.room(n=5)
        self.ok(self.host, "start")
        rnd = self.secret()
        gone = next(p for p in rnd["order"] if p != rnd["liar"] and p != self.host)
        self.ok(self.host, "open_vote")
        rest = [p for p in ids if p != gone]
        target = next(p for p in rest if p != rnd["liar"])
        for pid in rest:
            self.ok(pid, "vote", target if pid != target else rnd["liar"])
        self.assertEqual(self.view(self.host).json()["room"]["phase"], "vote")
        self.ok(gone, "leave")
        self.assertEqual(self.view(self.host).json()["room"]["phase"], "result")

    def test_liar_leaving_cancels_and_host_moves_on(self):
        ids = self.room()
        random.seed(1)
        self.ok(self.host, "start")
        liar_id = self.secret()["liar"]
        self.ok(liar_id, "leave")
        rest = [p for p in ids if p != liar_id]
        room = self.view(rest[0]).json()["room"]
        self.assertEqual((room["phase"], room["round"]["result"]["winner"]), ("result", None))
        self.assertIn(room["host"], rest)

    def test_host_can_be_replaced_only_after_a_minute(self):
        ids = self.room()
        self.assertEqual(self.do(ids[1], "claim_host").status_code, 409)
        liar._seen[self.code][self.host] = time.time() - 61
        self.assertTrue(self.view(ids[1]).json()["host_away"])
        self.assertEqual(self.ok(ids[1], "claim_host")["host"], ids[1])

    def test_poll_without_change_and_expiry(self):
        ids = self.room()
        v = self.view(ids[0]).json()["room"]["version"]
        res = self.client.get(f"/api/liar/rooms/{self.code}?since={v}", headers=self.tok[ids[0]]).json()
        self.assertFalse(res["changed"])
        self.assertEqual(len(res["online"]), 4)
        c = sqlite3.connect(self.path)
        c.execute("UPDATE liar_rooms SET updated_at=?", (time.time() - 7 * 3600,)); c.commit(); c.close()
        self.assertEqual(self.view(ids[0]).status_code, 404)

    def test_words_do_not_repeat_until_used_up(self):
        self.room(category="과일")
        seen = []
        for _ in range(38):
            self.ok(self.host, "start")
            seen.append(self.secret()["word"])
            c = sqlite3.connect(self.path)
            state = json.loads(c.execute("SELECT state FROM liar_rooms").fetchone()[0])
            state["phase"] = "result"
            c.execute("UPDATE liar_rooms SET state=?", (json.dumps(state),)); c.commit(); c.close()
        self.assertEqual(len(set(seen)), 38)


if __name__ == "__main__":
    unittest.main()
