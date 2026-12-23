"""길찾기 — 메이플랜드 맵 사이 최단 이동 경로.

그래프 = 맵 포털(map_details.portals_json, GMS v92 원본 출구 포털) + 정기선·NPC 이동수단(TRANSPORTS).
노출 맵(mapleland_reference)만 노드로 쓴다.
포털은 양방향으로 취급한다 — maplestory.io 응답에서 일부 포털이 null로 빠지는 경우가 있어
(예: 헤네시스 동쪽 출구) 반대편 맵의 돌아오는 포털로 빈 곳을 메우기 위해서다.
그래서 떨어지는 구멍 같은 일방통행 길도 역방향으로 안내될 수 있다(화면에 안내). 확인된 곳은 ONE_WAY로 막는다.
정거장 입구 ↔ 승강장은 티켓 NPC로 넘어가므로 정기선은 양쪽 "정거장 입구" 맵끼리 잇는다.
비용: 포털 1, NPC 즉시 이동 3, 정기선 8(평균 대기 + 탑승 시간을 맵 이동 몇 번 정도로 환산).
"""
from __future__ import annotations

import heapq
import json
import random
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from crawler.db import get_connection
from api.routes.mapleland_reference import mapleland_ids, mapleland_name_kr_map

router = APIRouter()

PORTAL_COST = 1
INSTANT_COST = 3
SHIP_COST = 8

# (출발 맵, 도착 맵, 종류, 안내 문구) — 양방향으로 등록한다. 시간표는 /ship 과 같은 기준.
TRANSPORTS: list[tuple[int, int, str, str]] = [
    (101000300, 200000100, "ship", "배 (매 15분 출발 · 약 10분, 티켓 5,000 메소)"),
    (200000100, 220000100, "ship", "장난감 열차 (매 10분 출발 · 약 5분, 티켓 6,000 메소)"),
    (200000100, 240000100, "ship", "배 (매 10분 출발 · 약 5분, 티켓 6,000 메소)"),
    (200000100, 260000100, "ship", "배 (매 10분 출발 · 약 5분, 티켓 6,000 메소)"),
    (200000100, 250000000, "instant", "학 (NPC, 6,000 메소)"),
    (250000000, 251000000, "instant", "학 (NPC, 500 메소)"),
    (251000000, 230000000, "instant", "돌고래 택시 (NPC, 10,000 메소)"),
    (260000000, 261000000, "instant", "낙타 택시 (NPC, 1,500 메소)"),
    (103000100, 600010001, "ship", "지하철 (벨에게 티켓 구매 후 개찰구 입장, 커닝시티 출발 5,000 메소)"),
    (600000000, 682000000, "instant", "NLC 택시 (NPC)"),
]

# 떨어지는 구멍 · 추락 포털처럼 되돌아갈 수 없는 길 (출발, 도착) — 역방향을 만들지 않는다
ONE_WAY: set[tuple[int, int]] = {
    (600010600, 600010200),  # 고원 → 크라키안 정글 분지
    (610020002, 610020000),  # 산비탈 초입 → 영웅의 골짜기1
    (610020003, 610020000),  # 힘의 길 → 영웅의 골짜기1
    (610020004, 610020001),  # 위험의 길 → 영웅의 골짜기2
    (682000700, 682000000),  # 호박 금고 → 헌티드하우스
    (682000900, 682000100),  # 인형공방 → 맨션 중앙홀
    (682000200, 682000401), (682000200, 682000601), (682000200, 682000800),  # 유령 굴뚝 → 방 · 도서관
}

_lock = threading.Lock()
_graph: Optional[dict[int, list[tuple[int, int, str, str]]]] = None
_names: dict[int, str] = {}
_main: set[int] = set()  # 헤네시스와 이어진 맵 (그 밖은 퀘스트·스크립트로만 들어가거나 연결 정보가 없는 맵)
HUB_MAP = 100000000


def connected_from(graph: dict[int, list[tuple[int, int, str, str]]], start: int) -> set[int]:
    seen = {start} if start in graph else set()
    stack = list(seen)
    while stack:
        u = stack.pop()
        for v, *_ in graph.get(u, ()):
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return seen


def _short(name: str) -> str:
    return name.split(":", 1)[-1].strip()


def _region(name: str) -> str:
    return name.split(":", 1)[0].strip() if ":" in name else ""


def build_graph(conn) -> dict[int, list[tuple[int, int, str, str]]]:
    """{map_id: [(to_map, cost, kind, label), ...]}"""
    allowed = set(mapleland_ids("maps"))
    graph: dict[int, list[tuple[int, int, str, str]]] = {m: [] for m in allowed}
    rows = conn.execute(
        "SELECT map_id, portals_json FROM map_details WHERE portals_json IS NOT NULL"
    ).fetchall()
    for row in rows:
        src = row["map_id"] if hasattr(row, "keys") else row[0]
        raw = row["portals_json"] if hasattr(row, "keys") else row[1]
        if src not in allowed:
            continue
        try:
            portals = json.loads(raw) or []
        except Exception:
            continue
        for item in portals:
            if not isinstance(item, list) or len(item) < 2:
                continue
            name, dst = item[0], item[1]
            if dst in allowed and dst != src:
                graph[src].append((dst, PORTAL_COST, "portal", str(name)))
                if (src, dst) not in ONE_WAY:
                    graph[dst].append((src, PORTAL_COST, "portal", ""))
    for a, b, kind, label in TRANSPORTS:
        if a in allowed and b in allowed:
            cost = SHIP_COST if kind == "ship" else INSTANT_COST
            graph[a].append((b, cost, kind, label))
            graph[b].append((a, cost, kind, label))
    return graph


def _load():
    global _graph, _names, _main
    with _lock:
        if _graph is None:
            conn = get_connection()
            try:
                _graph = build_graph(conn)
            finally:
                conn.close()
            _names = mapleland_name_kr_map("maps")
            _main = connected_from(_graph, HUB_MAP)
    return _graph, _names


def shortest_path(graph: dict[int, list[tuple[int, int, str, str]]], src: int, dst: int):
    """Dijkstra. 같은 비용이면 이동 횟수가 적은 쪽. 반환: [(map_id, kind, label)] (첫 원소 kind=None) 또는 None"""
    if src not in graph or dst not in graph:
        return None
    dist = {src: (0, 0)}
    prev: dict[int, tuple[int, str, str]] = {}
    heap = [(0, 0, src)]
    while heap:
        cost, hops, u = heapq.heappop(heap)
        if (cost, hops) != dist.get(u):
            continue
        if u == dst:
            break
        for v, w, kind, label in graph.get(u, ()):
            cand = (cost + w, hops + 1)
            if v not in dist or cand < dist[v]:
                dist[v] = cand
                prev[v] = (u, kind, label)
                heapq.heappush(heap, (cand[0], cand[1], v))
    if dst not in dist:
        return None
    hops_back: list[tuple[int, Optional[str], str]] = []
    node = dst
    while node != src:
        parent, kind, label = prev[node]
        hops_back.append((node, kind, label))
        node = parent
    return [(src, None, "")] + hops_back[::-1]


@router.get("/route/maps")
def route_maps():
    graph, names = _load()
    maps = [
        {"id": mid, "name": _short(name), "region": _region(name), "linked": mid in _main}
        for mid, name in names.items()
    ]
    maps.sort(key=lambda m: (m["region"], m["name"]))
    return {"maps": maps}


@router.get("/route")
def find_route(
    from_id: int = Query(alias="from"),
    to_id: int = Query(alias="to"),
):
    graph, names = _load()
    if from_id not in names or to_id not in names:
        raise HTTPException(status_code=404, detail="메이플랜드 맵이 아닙니다")
    path = shortest_path(graph, from_id, to_id)
    if path is None:
        return {"found": False, "steps": [], "moves": 0, "transports": []}
    steps = [
        {
            "map_id": mid,
            "name": _short(names.get(mid, str(mid))),
            "region": _region(names.get(mid, "")),
            "via": kind,
            "label": label,
        }
        for mid, kind, label in path
    ]
    transports = [s["label"] for s in steps if s["via"] in ("ship", "instant")]
    return {"found": True, "steps": steps, "moves": len(steps) - 1, "transports": transports}


QUIZ_ROUNDS = 5
QUIZ_MIN_MOVES = 3
QUIZ_MAX_MOVES = 12
KST = timezone(timedelta(hours=9))


def quiz_rounds(graph, names: dict[int, str], linked: set[int], seed: str, rounds: int = QUIZ_ROUNDS) -> list[dict]:
    """날짜 시드로 같은 날엔 모두 같은 문제. 헤네시스와 이어진 맵 중 이동 3~12번 거리의 쌍을 고른다(맵은 하루에 한 번만)."""
    rng = random.Random(seed)
    pool = sorted(m for m in linked if m in names and _region(names[m]))
    out: list[dict] = []
    used: set[int] = set()
    for _ in range(400):
        if len(out) >= rounds or len(pool) < 2:
            break
        a, b = rng.sample(pool, 2)
        if a in used or b in used:
            continue
        path = shortest_path(graph, a, b)
        if not path:
            continue
        moves = len(path) - 1
        if not QUIZ_MIN_MOVES <= moves <= QUIZ_MAX_MOVES:
            continue
        used.update((a, b))
        # 정답 위치(정렬했을 때 몇 번째인지)를 균등하게 — 오프셋만 무작위로 고르면 정답이 가운데에 몰린다
        lower = list(range(max(1, moves - 6), moves))
        k = rng.randrange(min(4, len(lower) + 1))
        below = rng.sample(lower, k)
        above = rng.sample(range(moves + 1, moves + 7), 3 - k)
        choices = sorted(below + above + [moves])
        out.append({
            "from": {"id": a, "name": _short(names[a]), "region": _region(names[a])},
            "to": {"id": b, "name": _short(names[b]), "region": _region(names[b])},
            "moves": moves,
            "choices": choices,
        })
    return out


@router.get("/route/quiz")
def route_quiz(date: Optional[str] = None):
    """오늘의 '몇 번 만에 갈까?' — KST 날짜별 고정 5문제. 순위 없는 혼자 놀기라 정답을 함께 보낸다."""
    graph, names = _load()
    day = date or datetime.now(KST).strftime("%Y-%m-%d")
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="date 형식은 YYYY-MM-DD 입니다")
    return {"date": day, "rounds": quiz_rounds(graph, names, _main, f"route-quiz:{day}")}
