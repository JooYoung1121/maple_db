#!/usr/bin/env python3
"""드롭 정보가 비어 있는 메이플랜드 노출 몬스터에 메랜닷컴 드롭 목록 채우기 (2026-12-04).

배경:
- 노출 몬스터 중 mob_drops 행이 하나도 없는 몹이 300여 종 있었다(메랜DB·메팁·블로그 어디에도 없던 몹).
- 메랜닷컴(https://maple-land.itshim.dev, robots.txt 전체 허용)의 몬스터 페이지(/monster/<id>)에
  공개된 드롭 목록을 3초 간격으로 한 번 읽어 scripts/patch_20261204_drop_fill.json 에 저장했다.
  메랜닷컴 데이터의 원천은 maplestory.io(GMS) 덤프라 메이플랜드 실제 값과 다를 수 있다 → 출처 배지 'itshim'.

규칙:
- 이미 드롭 행이 하나라도 있는 몹은 건드리지 않는다(기존·실측 행 보존).
- 네오도쿄·에델슈타인 몹은 제외(메랜닷컴 값이 빅뱅 이후 GMS 수치 — 두 지역은 공지·실측만 쓴다).
- 확률 0% 행은 정보가 없으므로 넣지 않는다.
- 아이템은 메이플랜드 레퍼런스 화이트리스트에 있고 items 테이블에 있는 것만.
- drop_rate = 메랜닷컴 퍼센트 / 100, drop_rate_source = list_source = 'itshim'.
- INSERT OR IGNORE 라 여러 번 실행해도 같다.

사용:
  python3 scripts/patch_20261204_drop_fill.py          # dry-run
  python3 scripts/patch_20261204_drop_fill.py --apply
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from api.routes.mapleland_reference import mapleland_ids, mapleland_name_kr_map  # noqa: E402

DB_PATH = ROOT / "data" / "maple.db"
SRC_PATH = Path(__file__).with_suffix(".json")
SOURCE = "itshim"


def is_edelstein(mid: int) -> bool:
    return 150000 <= mid % 1000000 <= 150009 or 8105000 <= mid <= 8105005


def plan(conn: sqlite3.Connection, src: dict[str, list]) -> list[tuple[int, int, str, float]]:
    mobs = set(mapleland_ids("mobs"))
    items = mapleland_name_kr_map("items")
    have_items = {r[0] for r in conn.execute("SELECT id FROM items")}
    has_drops = {r[0] for r in conn.execute("SELECT DISTINCT mob_id FROM mob_drops")}
    neo = {m["id"] for m in json.loads((ROOT / "data/neo_tokyo.json").read_text())["monsters"]}
    rows = []
    for key, drops in src.items():
        mid = int(key)
        if not drops or mid not in mobs or mid in has_drops or mid in neo or is_edelstein(mid):
            continue
        seen = set()
        for item_id, pct in drops:
            if item_id in seen or item_id not in items or item_id not in have_items or not pct:
                continue
            seen.add(item_id)
            rows.append((mid, item_id, items[item_id], round(float(pct) / 100, 8)))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    src = json.loads(SRC_PATH.read_text())
    conn = sqlite3.connect(DB_PATH)
    rows = plan(conn, src)
    print(f"대상 몹 {len({r[0] for r in rows})}종, 드롭 {len(rows)}행 (원본 {len(src)}종)")
    for r in rows[:10]:
        print("  ", r)
    if not args.apply:
        print("dry-run — --apply 로 반영")
        return
    conn.executemany(
        "INSERT OR IGNORE INTO mob_drops (mob_id, item_id, item_name, drop_rate, drop_rate_source, list_source)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [(m, i, n, rate, SOURCE, SOURCE) for m, i, n, rate in rows],
    )
    conn.commit()
    print("반영 완료")


if __name__ == "__main__":
    main()
