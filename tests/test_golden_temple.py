"""황금사원 실측 반영(v4.59.0) 회귀 검사."""
import json
import re
import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import event_20261224_aran as event  # noqa: E402
import patch_20261224_launch as launch  # noqa: E402
import patch_20261226_golden_temple as temple  # noqa: E402

DATA = ROOT / "data"


class GoldenTempleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = sqlite3.connect(f"file:{DATA / 'maple.db'}?mode=ro&immutable=1", uri=True)
        cls.overrides = json.loads((DATA / "mapleland_overrides.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def rows(self, sql, *args):
        return self.conn.execute(sql, args).fetchall()

    def test_exp_is_the_in_game_value_in_db_and_overrides(self):
        exps = [47, 61, 89, 126, 218, 301, 555]
        self.assertEqual([e for (e,) in self.rows("SELECT exp FROM mobs WHERE id BETWEEN 9500383 AND 9500389 ORDER BY id")], exps)
        # 라이브 mobs 는 시드로 덮이지 않으므로 overrides 에도 있어야 한다
        self.assertEqual([self.overrides["mobs"][str(i)]["exp"] for i in range(9500383, 9500390)], exps)

    def test_stone_goblin_uses_the_in_game_name(self):
        self.assertEqual({n for (n,) in self.rows("SELECT name_en FROM entity_names_en WHERE entity_type='mob' AND entity_id=9500389")}, {"돌 도깨비"})
        self.assertEqual(self.overrides["renames"]["mob"]["9500389"], "돌 도깨비")

    def test_quest_npcs_stand_in_the_temple(self):
        npcs = {n[0] for n in json.loads(self.rows("SELECT npcs_json FROM map_details WHERE map_id=950100000")[0][0])}
        self.assertEqual(npcs, set(launch.NPCS))

    def test_drops_separate_confirmed_from_original(self):
        drops = {i: (rate, src) for i, rate, src in self.rows("SELECT item_id, drop_rate, list_source FROM mob_drops WHERE mob_id=9500389")}
        reference = json.loads((DATA / "mapleland_reference.json").read_text(encoding="utf-8"))
        public = {r["id"] for r in reference["entities"]["items"]["records"]}
        for iid in temple.STONE_DROPS:
            self.assertEqual(drops[iid], (None, "community"), iid)
            self.assertIn(iid, public, "사이트 공개 목록에 없으면 드롭에서 빠진다")
        self.assertEqual(self.rows("SELECT * FROM mob_drops WHERE item_id=? AND mob_id BETWEEN 9500383 AND 9500389", temple.TICKET_PIECE), [])

    def test_guide_matches_the_database(self):
        for _, name, level, hp, exp, avoid, _ in event.TEMPLE_MOBS:
            mid = next(i for i, m in launch.MOBS.items() if m[0] == name)
            self.assertEqual(self.rows("SELECT level, hp, exp, evasion FROM mobs WHERE id=?", mid), [(level, hp, exp, avoid)], name)
        self.assertEqual(event.need_acc(43, 15, 31), 79)
        self.assertEqual(event.need_acc(66, 22, 80), 80)

    def test_guide_tables_are_rectangular(self):
        for section in event.TEMPLE["sections"]:
            if "table" in section:
                self.assertEqual({len(r) for r in section["table"]["rows"]}, {len(section["table"]["headers"])}, section["heading"])

    def test_event_spots_expire(self):
        text = (ROOT / "web/data/huntingSpots.ts").read_text(encoding="utf-8")
        spots = [line for line in text.splitlines() if re.search(r'map: "황금사원', line)]
        self.assertEqual(len(spots), 4)
        self.assertTrue(all("until: TEMPLE_END" in line for line in spots))
        self.assertIn(f'TEMPLE_END = "{event.END}"', text)


if __name__ == "__main__":
    unittest.main()
