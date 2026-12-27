import sqlite3
import unittest
from pathlib import Path

from api.drop_rates import annotate, format_percent, patch_note, rate_text
from scripts.patch_20261227_drop_rate_verify import patch

DB = Path(__file__).resolve().parent.parent / "data" / "maple.db"


class DropRateDisplayTests(unittest.TestCase):
    def test_small_rates_keep_digits(self):
        cases = {1.0: "100%", 0.4: "40%", 0.055: "5.5%", 0.0122: "1.22%", 0.00008: "0.008%", 0.000002: "0.0002%", 0.000001: "0.0001%"}
        self.assertEqual({k: format_percent(k) for k in cases}, cases)

    def test_range_only_for_mapledb_rows_over_two_times(self):
        def span(rate, matip, source="mapledb"):
            row = annotate({"drop_rate": rate, "matip_rate": matip, "drop_rate_source": source}, 100100, 4000019)
            return row["rate_min"], row["rate_max"]
        self.assertEqual(span(0.00008, 0.005), (0.00008, 0.005))
        self.assertEqual(span(0.005, 0.00008), (0.00008, 0.005))
        self.assertEqual(span(0.02, 0.01), (None, None))
        self.assertEqual(span(0.02, None), (None, None))
        self.assertEqual(span(0.5, 0.01, "community"), (None, None))  # 실측은 그대로 보여준다

    def test_text(self):
        row = {"drop_rate": 0.00008, "matip_rate": 0.005, "drop_rate_source": "mapledb"}
        self.assertEqual(rate_text(row, 6130101, 2040001), "0.008%~0.5% (메랜DB·메팁DB)")
        self.assertEqual(rate_text({"drop_rate": None, "drop_rate_source": "maplekibun"}, 1210100, 4031282), "확률 미상 (참고)")
        self.assertEqual(rate_text({"drop_rate": 0.001, "drop_rate_source": "matip"}, 100100, 2380000), "0.1% (메팁DB) · 패치로 변경됨")

    def test_patch_notes_target_only_announced_drops(self):
        for mob, item in ((7130104, 1302056), (8190003, 2290012), (8180000, 1482012), (8200001, 4010001), (9420540, 2000005), (100100, 1442013)):
            self.assertIsNotNone(patch_note(mob, item), (mob, item))
        for mob, item in ((7130104, 4000296), (8190003, 1302056), (8180000, 1302056), (8200001, 4007001), (8800002, 2280016)):
            self.assertIsNone(patch_note(mob, item), (mob, item))


class DropRateDataTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(DB)
        self.addCleanup(self.conn.close)

    def test_blog_rates_are_kept_only_as_source(self):
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM mob_drops WHERE drop_rate_source='maplekibun'").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT drop_rate, list_source FROM mob_drops WHERE mob_id=1210100 AND item_id=4031282").fetchone(), (None, "maplekibun"))
        self.assertEqual(self.conn.execute("SELECT rate FROM mob_drop_sources WHERE mob_id=1210100 AND item_id=4031282 AND source='maplekibun'").fetchone()[0], 1.0)

    def test_patch_leaves_other_sources_alone(self):
        conn = sqlite3.connect(":memory:")
        conn.executescript(
            """CREATE TABLE mob_drops (mob_id, item_id, item_name, drop_rate, drop_rate_source, list_source);
               CREATE TABLE mob_drop_sources (mob_id, item_id, source, rate, drop_source, fetched_at, PRIMARY KEY (mob_id, item_id, source));
               INSERT INTO mob_drops VALUES (1, 1, 'a', 0.5, 'maplekibun', NULL), (1, 2, 'b', 0.1, 'community', NULL), (1, 3, 'c', 0.1, 'mapledb', NULL);"""
        )
        self.assertEqual((patch(conn), patch(conn)), (1, 0))
        self.assertEqual(conn.execute("SELECT drop_rate, drop_rate_source, list_source FROM mob_drops ORDER BY item_id").fetchall(),
                         [(None, None, "maplekibun"), (0.1, "community", None), (0.1, "mapledb", None)])
        self.assertEqual(conn.execute("SELECT mob_id, item_id, rate FROM mob_drop_sources").fetchall(), [(1, 1, 0.5)])


if __name__ == "__main__":
    unittest.main()
