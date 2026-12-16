"""원정대 입장 순서(유혹 순번)·명단 일괄 등록·파티 이동 액션 테스트."""
import unittest

from fastapi import HTTPException

from api.routes.boss_timer import ActionPayload, _apply_expedition_action, _normalize_expedition


def member(mid, job="기타"):
    return {"id": mid, "name": mid.upper(), "job": job, "deathEndAt": None, "skillEndAt": None}


def expedition():
    # 구 방에는 order 키가 없다
    return {"startedAt": 123, "parties": [
        {"id": "p1", "members": [member("a"), member("b", "비숍")]},
        {"id": "p2", "members": [member("c")]},
    ]}


def act(exp, type_, **kw):
    return _apply_expedition_action(exp, ActionPayload(type=type_, **kw), "t")[0]


class ExpeditionTests(unittest.TestCase):
    def test_order_add_move_remove(self):
        exp = expedition()
        for mid in ("c", "a", "b", "a"):  # 중복 추가는 무시
            exp = act(exp, "exp_order", op="add", member_id=mid)
        self.assertEqual(exp["order"], ["c", "a", "b"])
        exp = act(exp, "exp_order", op="move", member_id="b", index=0)
        self.assertEqual(exp["order"], ["b", "c", "a"])
        exp = act(exp, "exp_order", op="move", member_id="b", index=99)
        self.assertEqual(exp["order"], ["c", "a", "b"])
        exp = act(exp, "exp_order", op="remove", member_id="a")
        self.assertEqual(exp["order"], ["c", "b"])
        exp = act(exp, "exp_order", op="fill")
        self.assertEqual(exp["order"], ["c", "b", "a"])
        self.assertEqual(act(exp, "exp_order", op="clear")["order"], [])

    def test_reenter_goes_last_and_clears_death(self):
        exp = act(expedition(), "exp_order", op="fill")
        exp = act(exp, "exp_member_timer", party_id="p1", member_id="a", kind="death", op="start", duration=900)
        self.assertEqual(exp["order"], ["a", "b", "c"])  # 사망만으로는 순번이 바뀌지 않는다
        exp = act(exp, "exp_order", op="reenter", member_id="a")
        self.assertEqual(exp["order"], ["b", "c", "a"])
        self.assertIsNone(exp["parties"][0]["members"][0]["deathEndAt"])

    def test_removed_members_leave_order(self):
        exp = act(expedition(), "exp_order", op="fill")
        exp = act(exp, "exp_member_remove", party_id="p1", member_id="a")
        self.assertEqual(exp["order"], ["b", "c"])
        exp = act(exp, "exp_party_remove", party_id="p2")
        self.assertEqual(exp["order"], ["b"])

    def test_member_move(self):
        exp = act(expedition(), "exp_member_move", party_id="p2", member_id="a")
        self.assertEqual([[m["id"] for m in p["members"]] for p in exp["parties"]], [["b"], ["c", "a"]])
        exp["parties"][1]["members"] = [member(f"x{i}") for i in range(6)]
        with self.assertRaises(HTTPException):
            act(exp, "exp_member_move", party_id="p2", member_id="b")
        self.assertEqual([m["id"] for m in exp["parties"][0]["members"]], ["b"])  # 실패해도 사라지지 않는다

    def test_roster_replaces_parties_and_keeps_raid_clock(self):
        exp = act(expedition(), "exp_roster", state={
            "parties": [{"id": "n1", "members": [member("z", "비숍")]}], "order": ["z", "ghost", "z"]})
        self.assertEqual(exp["order"], ["z"])
        self.assertEqual(exp["startedAt"], 123)
        for bad in (None, {}, {"parties": []}, {"parties": [{"members": [member("q"), member("q")]}]}):
            with self.assertRaises(HTTPException):
                act(expedition(), "exp_roster", state=bad)

    def test_create_room_keeps_order(self):
        raw = {**expedition(), "order": ["c", "a"]}
        self.assertEqual(_normalize_expedition(raw)["order"], ["c", "a"])
        self.assertEqual(_normalize_expedition(None)["order"], [])


if __name__ == "__main__":
    unittest.main()
