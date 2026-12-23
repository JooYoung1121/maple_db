"""소다타운 · 스노우보드 드롭과 메이플랜드 이름 덮어쓰기 — 배포본 데이터 기준."""
import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from crawler.db import apply_mapleland_overrides, apply_mapleland_reference_names

ROOT = Path(__file__).resolve().parents[1]


class SodaTownDataTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        path = Path(self.tmp.name) / "m.db"
        shutil.copy(ROOT / "data/maple.db", path)
        self.conn = sqlite3.connect(path)
        self.over = json.loads((ROOT / "data/mapleland_overrides.json").read_text())

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_live_volume_with_old_names_is_renamed_on_start(self):
        """라이브의 mobs.name · entity_names_en 은 시드로 덮이지 않으므로 시작할 때 고쳐져야 한다."""
        self.conn.execute("UPDATE mobs SET name='Coke Snail', level=10 WHERE id=9500144")
        self.conn.execute("UPDATE entity_names_en SET name_en='코-크 달팽이' WHERE entity_type='mob' AND entity_id=9500144")
        self.conn.execute("DELETE FROM entity_names_en WHERE entity_type='mob' AND entity_id=9400574")
        apply_mapleland_overrides(self.conn)
        self.assertGreater(apply_mapleland_reference_names(self.conn), 0)
        self.assertEqual(self.conn.execute("SELECT name, level, hp FROM mobs WHERE id=9500144").fetchone(), ("아이스 달팽이", 32, 120))
        names = {r[0] for r in self.conn.execute("SELECT name_en FROM entity_names_en WHERE entity_type='mob' AND entity_id=9500144")}
        self.assertEqual(names, {"아이스 달팽이"})
        self.assertEqual(self.conn.execute("SELECT name_en FROM entity_names_en WHERE entity_type='mob' AND entity_id=9400574 AND source='kms'").fetchone()[0], "티폰")
        self.assertEqual(apply_mapleland_reference_names(self.conn), 0)  # 두 번째는 바뀌는 것이 없다

    def test_event_drops_have_no_invented_rate(self):
        rows = self.conn.execute("SELECT mob_id, item_id, drop_rate FROM mob_drops WHERE list_source='event'").fetchall()
        self.assertTrue(all(r[2] is None for r in rows))
        boards = {r[1] for r in rows if r[1] // 1000 == 1442}
        self.assertEqual(boards, {1442012, 1442013, 1442014, 1442015, 1442016, 1442017, 1442030})
        soda = [r for r in rows if 9500143 <= r[0] <= 9500154]
        self.assertEqual(len(soda), 36)  # 12종 × 재료 1 + 그 밖 2

    def test_every_event_drop_is_visible(self):
        ref = json.loads((ROOT / "data/mapleland_reference.json").read_text())["entities"]
        mobs, items = ({r["id"] for r in ref[k]["records"]} for k in ("mobs", "items"))
        for mob, item in self.conn.execute("SELECT mob_id, item_id FROM mob_drops WHERE list_source='event'"):
            self.assertIn(mob, mobs)
            self.assertIn(item, items)


if __name__ == "__main__":
    unittest.main()
