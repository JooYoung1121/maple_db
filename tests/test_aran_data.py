"""아란(12/24 출시) 데이터 — DB · 화이트리스트 · 계산기 · 가이드 표가 서로 맞는지 검사."""
import json
import re
import sqlite3
import unittest
from pathlib import Path

from crawler.db import SCHEMA, apply_mapleland_overrides
from scripts import export_aran_guide, patch_20261223_aran as aran, patch_20261224_launch as launch

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


class AranDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = sqlite3.connect(f"file:{DATA / 'maple.db'}?mode=ro", uri=True)
        cls.ref = json.loads((DATA / "mapleland_reference.json").read_text(encoding="utf-8"))["entities"]

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def rows(self, sql, *args):
        return self.conn.execute(sql, args).fetchall()

    def test_skill_sim_has_four_branches_and_valid_prerequisites(self):
        self.assertEqual(self.rows("SELECT id, branch, parent_id FROM sim_jobs WHERE faction='aran' ORDER BY id"),
                         [(2100, 1, 0), (2110, 2, 2100), (2111, 3, 2110), (2112, 4, 2111)])
        skills = {r[0]: r for r in self.rows(
            "SELECT id, master_level, required_skills, level_properties FROM sim_skills WHERE job_id BETWEEN 2100 AND 2112")}
        self.assertEqual(set(skills), set(aran.SKILLS))
        for sid, master, required, levels in skills.values():
            self.assertEqual(len(json.loads(levels)), master, sid)
            self.assertTrue((ROOT / "web" / "public" / "skill-icons" / f"{sid}.png").exists(), sid)
            for need, level in json.loads(required).items():
                self.assertLessEqual(level, skills[int(need)][1], sid)

    def test_skill_text_has_no_unfilled_values_and_says_reference(self):
        rows = self.rows("SELECT skill_name, description, level_data FROM skills WHERE job_class='아란'")
        self.assertEqual(len(rows), 26)
        for name, desc, levels in rows:
            self.assertIn("원작", desc, name)
            self.assertNotIn("#", levels, name)

    def test_patchnote_values_apply_to_the_master_level_only(self):
        curves = {r[0]: json.loads(r[1]) for r in self.rows("SELECT id, level_properties FROM sim_skills WHERE job_id BETWEEN 2100 AND 2112")}
        for sid, (top, _) in aran.OFFICIAL.items():
            levels = curves[sid]
            self.assertLessEqual(top.items(), levels[-1].items(), sid)
            if top:  # 중간 레벨은 공개되지 않았다 → 원작 값이라고 표시한다
                self.assertEqual(levels[-1]["src"], "", sid)
                self.assertTrue(all("원작 값" in lv["src"] for lv in levels[:-1]), sid)
        self.assertEqual({lv["cap"] for lv in curves[21100005]}, {"5"})
        for (desc,) in self.rows("SELECT description FROM skills WHERE job_class='아란' AND skill_name IN ('파이널 토스','하이 디펜스')"):
            self.assertIn(aran.ADJUSTED, desc)

    def test_event_gear_uses_the_official_tooltip(self):
        for iid, stats in launch.EVENT_GEAR.items():
            self.assertEqual(json.loads(self.rows("SELECT stats FROM items WHERE id=?", iid)[0][0]), stats, iid)

    def test_golden_temple_is_visible(self):
        for kind, ids in (("maps", launch.MAPS), ("mobs", launch.MOBS), ("npcs", launch.NPCS), ("items", launch.ITEMS)):
            self.assertLessEqual(set(ids), {r["id"] for r in self.ref[kind]["records"]}, kind)
        for mid, (_, level, hp, exp) in launch.MOBS.items():
            self.assertEqual(self.rows("SELECT level, hp, exp, is_hidden FROM mobs WHERE id=?", mid), [(level, hp, exp, 0)])

    def test_quests_are_marked_unconfirmed(self):
        rows = self.rows("SELECT name, is_mapleland, note, quest_conditions FROM quests WHERE category='아란'")
        self.assertEqual(len(rows), 103)
        self.assertEqual(len({r[0] for r in rows}), 103)
        for name, live, note, cond in rows:
            self.assertEqual(live, 0, name)
            self.assertTrue(note.startswith(aran.QUEST_TAG), name)
            self.assertTrue(json.loads(cond), name)

    def test_only_cross_checked_book_drops_lose_the_unconfirmed_mark(self):
        confirmed = {(i, m) for i, mobs in aran.BOOK_DROPS.items() for m in mobs}
        marks = ",".join("?" * len(aran.BOOK_DROPS))
        for item, mob, source in self.rows(f"SELECT item_id, mob_id, list_source FROM mob_drops WHERE item_id IN ({marks})", *aran.BOOK_DROPS):
            self.assertEqual(source is None, (item, mob) in confirmed, (item, mob))

    def test_world_is_whitelisted_and_visible(self):
        for kind, ids in (("maps", aran.MAPS), ("mobs", aran.MOBS), ("items", {**aran.GEAR, **aran.SKILL_BOOKS})):
            listed = {r["id"] for r in self.ref[kind]["records"]}
            self.assertLessEqual(set(ids), listed, kind)
        for table, ids in (("mobs", aran.MOBS), ("items", aran.GEAR)):
            hidden = self.rows(f"SELECT id FROM {table} WHERE is_hidden=1 AND id IN ({','.join('?' * len(ids))})", *ids)
            self.assertEqual(hidden, [], table)

    def test_startup_override_unhides_mobs_on_the_live_database(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA + """
            ALTER TABLE items ADD COLUMN is_hidden INTEGER DEFAULT 0;
            ALTER TABLE mobs ADD COLUMN is_hidden INTEGER DEFAULT 0;
            INSERT INTO mobs (id, name, is_hidden) VALUES (9300341, 'Target Slime', 1), (9300385, 'Fox', 1);""")
        apply_mapleland_overrides(conn)
        self.assertEqual([tuple(r) for r in conn.execute("SELECT id, is_hidden FROM mobs ORDER BY id")], [(9300341, 0), (9300385, 1)])
        conn.close()

    def test_guide_json_matches_db(self):
        committed = json.loads((ROOT / "web" / "data" / "aranGuide.json").read_text(encoding="utf-8"))
        self.assertEqual(export_aran_guide.build(self.conn), committed, "scripts/export_aran_guide.py 를 다시 실행하세요")

    def test_calculator_uses_the_right_swing_values(self):
        curves = json.loads((ROOT / "web" / "data" / "skillLevels.json").read_text(encoding="utf-8"))
        want = {"더블 스윙 (풀 스윙)": (110, 2), "트리플 스윙 (풀 스윙)": (350, 1),
                "더블 스윙 (오버 스윙)": (170, 2), "트리플 스윙 (오버 스윙)": (240, 2), "파이널 토스": (160, 1), "콤보 템페스트": (1500, 4)}
        for name, (damage, hits) in want.items():
            top = curves[name]["levels"][-1]
            self.assertEqual((top["damage"], top["hits"]), (damage, hits), name)

    def test_job_order_is_shared_between_profile_and_calculator(self):
        """프로필은 JOB_TREE 의 순번으로 계산기 직업을 고른다 → 전사 순서가 같아야 한다."""
        tree = (ROOT / "web" / "lib" / "jobs.ts").read_text(encoding="utf-8")
        groups = (ROOT / "web" / "lib" / "jobSkillData.ts").read_text(encoding="utf-8")
        fourth = re.search(r"전사: \{.*?4: \[(.*?)\]", tree).group(1)
        self.assertEqual(fourth, re.search(r'"전사": \[(.*?)\]', groups).group(1))

    def test_map_api_lists_exits_missing_from_the_crawled_portals(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from api.routes import maps
        app = FastAPI()
        app.include_router(maps.router, prefix="/api")
        portals = TestClient(app).get("/api/maps/140000000").json()["map"]["portals"]
        self.assertLessEqual({140000001, 140020000}, {p["toMap"] for p in portals})

    def test_skill_sim_api_accepts_aran(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from api.routes import skill_sim
        app = FastAPI()
        app.include_router(skill_sim.router, prefix="/api")
        client = TestClient(app)
        res = client.get("/api/skill-sim/data", params={"job_class": "아란", "faction": "aran"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["skills"]), 26)
        self.assertEqual(client.get("/api/skill-sim/data", params={"job_class": "아란", "faction": "없음"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
