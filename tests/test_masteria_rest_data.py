"""헌티드하우스 · 성채 공략 맵, 마스테리아 NPC, 길찾기 연결 — 배포본 데이터 기준."""
import unittest

from api.routes import route_finder as rf
from api.routes.maps import get_map
from api.routes.mapleland_reference import mapleland_ids
from api.routes.mobs import get_mob
from api.routes.npcs import get_npc
from scripts.patch_20261223_masteria_rest import MAPS, MOBS, NPCS


class MasteriaRestTests(unittest.TestCase):
    def test_maps_open_with_official_name_and_listed_mobs_only(self):
        listed = set(mapleland_ids("mobs"))
        for mid, (region, name, _url) in MAPS.items():
            data = get_map(mid)
            self.assertEqual((data["map"]["name_kr"], data["map"]["region_kr"]), (name, region))
            self.assertFalse(data["map"]["original_data_conflict"])
            self.assertIsNotNone(data["detail"])
            self.assertLessEqual({m["mob_id"] for m in data["monsters"]}, listed)

    def test_mobs_have_spawn_maps(self):
        for mid in MOBS:
            self.assertTrue(get_mob(mid)["spawn_maps"], mid)
        # 메랜Hub 출현 맵과 같다
        self.assertEqual({m["id"] for m in get_mob(9400556)["spawn_maps"]}, {682000800})
        self.assertEqual(len(get_mob(9400561)["spawn_maps"]), 8)

    def test_npcs_and_maps_link_both_ways(self):
        for nid, (name, maps, *_rest) in NPCS.items():
            npc = get_npc(nid)["npc"]
            self.assertIn(name, [n["name_en"] for n in npc["names_en"]])
            self.assertEqual([m["map_id"] for m in npc["locations"]], maps)
            for mid in maps:
                self.assertIn(nid, [n["id"] for n in get_map(mid)["npcs"]])
        self.assertIn("할로윈", get_npc(9201078)["npc"]["description"])

    def test_route_reaches_masteria(self):
        graph, _ = rf._load()
        path = rf.shortest_path(graph, 103000000, 610030020)
        kinds = [(m, k) for m, k, _ in path]
        self.assertIn((600010001, "ship"), kinds)
        self.assertIn((682000000, "instant"), kinds)
        # 추락 포털을 거슬러 오르지 않는다
        self.assertIn(610020001, [m for m, *_ in rf.shortest_path(graph, 682000000, 610020002)])
        for a, b in rf.ONE_WAY:
            self.assertNotIn(a, [e[0] for e in graph[b] if e[2] == "portal"])


if __name__ == "__main__":
    unittest.main()
