import json
import sqlite3
from unittest.mock import patch

from api.routes import route_finder as rf


def make_conn(portals: dict[int, list]):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE map_details (map_id INTEGER PRIMARY KEY, portals_json TEXT)")
    for mid, ps in portals.items():
        conn.execute("INSERT INTO map_details VALUES (?, ?)", (mid, json.dumps(ps)))
    return conn


def test_portals_fill_missing_reverse_and_hidden_maps_excluded():
    # 1→3 포털만 있고 3에는 1로 가는 포털 데이터가 빠진 경우에도 3→1 경로가 나와야 한다
    conn = make_conn({1: [["east", 2], ["door", 3]], 2: [["west", 1]], 3: [["up", 9]]})
    with patch.object(rf, "mapleland_ids", lambda kind: (1, 2, 3)), patch.object(rf, "TRANSPORTS", []):
        g = rf.build_graph(conn)
    assert {e[0] for e in g[1]} == {2, 3}
    assert {e[0] for e in g[3]} == {1}  # 9는 노출 맵이 아니라 제외
    assert [s[0] for s in rf.shortest_path(g, 3, 2)] == [3, 1, 2]


def test_transport_is_bidirectional_and_costlier_than_short_walk():
    conn = make_conn({1: [["a", 2]], 2: [["b", 3]], 3: [["c", 4]]})
    transports = [(1, 4, "ship", "배")]
    with patch.object(rf, "mapleland_ids", lambda kind: (1, 2, 3, 4)), patch.object(rf, "TRANSPORTS", transports):
        g = rf.build_graph(conn)
    # 걸어서 3번(비용 3) < 배(비용 8) — 양방향 모두 걷는 길
    assert [s[0] for s in rf.shortest_path(g, 1, 4)] == [1, 2, 3, 4]
    assert [s[0] for s in rf.shortest_path(g, 4, 1)] == [4, 3, 2, 1]


def test_ship_wins_over_long_walk_both_ways():
    chain = {i: [[f"p{i}", i + 1]] for i in range(1, 12)}  # 1→…→12, 11번 이동
    conn = make_conn(chain)
    with patch.object(rf, "mapleland_ids", lambda kind: tuple(range(1, 13))), patch.object(rf, "TRANSPORTS", [(1, 12, "ship", "배")]):
        g = rf.build_graph(conn)
    assert rf.shortest_path(g, 1, 12) == [(1, None, ""), (12, "ship", "배")]
    assert rf.shortest_path(g, 12, 1) == [(12, None, ""), (1, "ship", "배")]


def test_same_map_and_unknown():
    g = {1: [], 2: []}
    assert rf.shortest_path(g, 1, 1) == [(1, None, "")]
    assert rf.shortest_path(g, 1, 5) is None
