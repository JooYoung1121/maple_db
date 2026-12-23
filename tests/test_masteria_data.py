"""마스테리아 맵 · 뉴 리프 시티 몬스터 — 배포본 데이터 기준."""
import json
import sqlite3
import unittest
from pathlib import Path

from api.routes.maps import get_map, list_maps
from api.routes.mobs import get_mob
from scripts.patch_20261223_masteria import MOBS, SAME_MOB, all_maps

ROOT = Path(__file__).resolve().parents[1]
CWK_MOBS = (9400573, 9400574, 9400575, 9400576, 9400577, 9400579, 9400580, 9400581, 9400582, 9400583, 9400585, 9400587, 9400549)


class MasteriaDataTests(unittest.TestCase):
    def test_every_map_opens_with_official_name(self):
        for mid, (region, name, _url) in all_maps().items():
            data = get_map(mid)
            self.assertEqual((data["map"]["name_kr"], data["map"]["region_kr"]), (name, region))
            self.assertFalse(data["map"]["original_data_conflict"])
            self.assertIsNotNone(data["detail"])

    def test_every_masteria_mob_has_spawn_maps(self):
        for mid in (*MOBS, *CWK_MOBS):
            data = get_mob(mid)
            self.assertTrue(data["spawn_maps"], mid)
            self.assertTrue(all(m["name_kr"] for m in data["spawn_maps"]))

    def test_transformed_ids_are_merged(self):
        conn = sqlite3.connect(ROOT / "data/maple.db")
        marks = ",".join(map(str, SAME_MOB))
        self.assertEqual(conn.execute(f"SELECT COUNT(*) FROM mob_spawns WHERE mob_id IN ({marks})").fetchone()[0], 0)
        conn.close()
        self.assertEqual({m["mob_id"]: m["spawn_points"] for m in get_map(610010000)["monsters"]}, {9400587: 5, 9400583: 4, 3230101: 3})

    def test_search_and_live_rename(self):
        self.assertIn(610020006, [m["id"] for m in list_maps(1, 20, None, None, None, None, "크림슨우드 성채", True)["maps"]])
        renames = json.loads((ROOT / "data/mapleland_overrides.json").read_text())["renames"]["mob"]
        self.assertEqual({str(i): v[0] for i, v in MOBS.items()}, {k: v for k, v in renames.items() if int(k) in MOBS})


if __name__ == "__main__":
    unittest.main()
