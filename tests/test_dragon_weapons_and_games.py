import json
from pathlib import Path
from unittest.mock import patch

from api.routes import route_finder as rf
from api.routes.maker import get_dragon_weapons
from api.routes.mapleland_reference import mapleland_name_kr_map

ROOT = Path(__file__).resolve().parents[1]


def test_dragon_weapon_recipes_are_mapleland_items():
    data = get_dragon_weapons()
    names = mapleland_name_kr_map("items")
    assert len(data["weapons"]) == 17
    assert data["stimulator_fail_rate"] == 0.1
    for w in data["weapons"]:
        assert w["id"] in names and w["name"] == names[w["id"]]
        mats = {m["id"]: m["count"] for m in w["materials"]}
        assert mats[4000244] == 20 and mats[4000245] == 25  # 드래곤의 영혼·비늘
        assert all(m in names for m in mats) and w["stimulator"]["id"] in names
        assert w["meso"] == 120000 and w["level"] >= 108
        assert w["stats"].get("incPAD", 0) > 0
    # 배포 이미지에 JSON 포함
    assert "COPY data/dragon_weapons.json" in (ROOT / "Dockerfile.railway").read_text()


def _chain_graph(n):
    conn_portals = {i: [[f"p{i}", i + 1]] for i in range(1, n)}
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE map_details (map_id INTEGER PRIMARY KEY, portals_json TEXT)")
    for mid, ps in conn_portals.items():
        conn.execute("INSERT INTO map_details VALUES (?, ?)", (mid, json.dumps(ps)))
    with patch.object(rf, "mapleland_ids", lambda kind: tuple(range(1, n + 1))), patch.object(rf, "TRANSPORTS", []):
        return rf.build_graph(conn)


def test_route_quiz_is_deterministic_and_answers_match_paths():
    g = _chain_graph(40)
    names = {i: f"지역{i % 3}: 맵{i}" for i in range(1, 41)}
    linked = set(range(1, 41))
    a = rf.quiz_rounds(g, names, linked, "seed-a")
    assert a == rf.quiz_rounds(g, names, linked, "seed-a")
    assert len(a) == rf.QUIZ_ROUNDS
    ids = [m for r in a for m in (r["from"]["id"], r["to"]["id"])]
    assert len(ids) == len(set(ids))  # 같은 맵이 두 번 나오지 않는다
    for r in a:
        assert r["moves"] == abs(r["from"]["id"] - r["to"]["id"])
        assert rf.QUIZ_MIN_MOVES <= r["moves"] <= rf.QUIZ_MAX_MOVES
        assert r["moves"] in r["choices"] and len(set(r["choices"])) == 4 and min(r["choices"]) >= 1
    # 정답 위치가 한쪽에 몰리지 않는다 (항상 같은 번호를 눌러 맞히는 꼼수 방지)
    positions = {r["choices"].index(r["moves"]) for s in range(40) for r in rf.quiz_rounds(g, names, linked, f"s{s}")}
    assert positions == {0, 1, 2, 3}
