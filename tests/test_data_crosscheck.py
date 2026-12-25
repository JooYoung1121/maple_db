"""드롭률 범위 · 공개 ID 연결 회귀 검사 (2026-12-25 교차 검증) — 배포본 데이터 기준."""
import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from api.routes.npcs import quests_by_game_id
from crawler.data_quality import SODA_EVENT, SODA_MOBS, mob_evidence
from scripts.import_matip_drops import usable_rate
from scripts.patch_20261225_crosscheck import patch

ROOT = Path(__file__).resolve().parents[1]


class CrosscheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        path = Path(cls.tmp.name) / "m.db"
        shutil.copy(ROOT / "data/maple.db", path)
        cls.conn = sqlite3.connect(path)
        cls.conn.row_factory = sqlite3.Row
        cls.ref = json.loads((ROOT / "data/mapleland_reference.json").read_text())["entities"]

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        cls.tmp.cleanup()

    def tearDown(self):
        self.conn.rollback()

    def one(self, sql, args=()):
        return self.conn.execute(sql, args).fetchone()

    def test_displayed_rates_are_probabilities_or_unknown(self):
        rows = self.conn.execute("SELECT mob_id, item_id, drop_rate FROM mob_drops WHERE drop_rate <= 0 OR drop_rate > 1").fetchall()
        self.assertEqual([tuple(r) for r in rows], [])

    def test_horntail_necklace_is_listed_with_unknown_rate_and_raw_value_kept(self):
        row = self.one("SELECT drop_rate, drop_rate_source, list_source FROM mob_drops WHERE mob_id=8810018 AND item_id=1122000")
        self.assertEqual(tuple(row), (None, None, "maplekibun"))
        raw = self.one("SELECT rate FROM mob_drop_sources WHERE mob_id=8810018 AND item_id=1122000 AND source='matip'")
        self.assertEqual(raw[0], 2.0)

    def test_importer_never_turns_out_of_range_values_into_a_rate(self):
        self.assertEqual([usable_rate(r) for r in (-0.1, 0, 0.0001, 1, 1.4, 2)], [None, None, 0.0001, 1, None, None])

    def test_patch_keeps_community_rows(self):
        mob, item = self.one("SELECT mob_id, item_id FROM mob_drops WHERE drop_rate_source='matip' LIMIT 1")
        self.conn.execute("UPDATE mob_drops SET drop_rate=1.5, drop_rate_source='community' WHERE mob_id=? AND item_id=?", (mob, item))
        self.assertEqual(patch(self.conn), [])
        self.assertEqual(self.one("SELECT drop_rate FROM mob_drops WHERE mob_id=? AND item_id=?", (mob, item))[0], 1.5)

    def test_every_drop_points_to_an_existing_mob_and_item(self):
        for col, table in (("mob_id", "mobs"), ("item_id", "items")):
            self.assertEqual(self.one(f"SELECT COUNT(*) FROM mob_drops d LEFT JOIN {table} t ON t.id=d.{col} WHERE t.id IS NULL")[0], 0, table)

    def test_reference_ids_exist(self):
        for kind in ("mobs", "items"):
            have = {r[0] for r in self.conn.execute(f"SELECT id FROM {kind}")}
            self.assertEqual([r["id"] for r in self.ref[kind]["records"] if r["id"] not in have], [], kind)

    def test_reference_quests_use_game_ids_not_page_ids(self):
        """reference · mapledb_quests 는 게임 번호, /quests/{id} 는 DB 순번이다. 이름으로만 잇는다."""
        ref = {r["id"]: r["name_kr"] for r in self.ref["quests"]["records"]}
        game = {r["quest_id"]: r["name"] for r in self.conn.execute("SELECT quest_id, name FROM mapledb_quests")}
        self.assertEqual({i: n for i, n in game.items() if ref.get(i) != n}, {})
        page = {r[0] for r in self.conn.execute("SELECT id FROM quests")}
        self.assertEqual(page & set(ref), set())

    def test_npc_quests_open_the_same_named_quest(self):
        game = {r["quest_id"]: "".join(r["name"].split()) for r in self.conn.execute("SELECT quest_id, name FROM mapledb_quests")}
        ids = list(game)
        linked = quests_by_game_id(self.conn, ids)
        self.assertGreaterEqual(len(linked), 150)
        self.assertEqual(len({q["id"] for q in linked}), len(linked))
        for q in linked:
            self.assertEqual(set(q), {"id", "name", "level_req"})
            name = self.one("SELECT name FROM quests WHERE id=?", (q["id"],))["name"]
            self.assertIn("".join(name.split()), game.values())
        self.assertEqual(quests_by_game_id(self.conn, [-1, "x"]), [])

    def test_soda_town_sources_are_separated(self):
        official = {r["id"]: r for r in self.ref["mobs"]["records"]}
        self.assertEqual(len(SODA_MOBS), 12)
        for mid in SODA_MOBS:
            rows = mob_evidence({"id": mid}, [])
            self.assertEqual([(r["field"], r["source_url"]) for r in rows if r["status"] == "official"], [("이름·레벨", SODA_EVENT)])
            self.assertNotEqual(official[mid]["hp_source_url"], SODA_EVENT)


if __name__ == "__main__":
    unittest.main()
