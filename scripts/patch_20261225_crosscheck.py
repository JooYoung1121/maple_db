#!/usr/bin/env python3
"""2026-12-25 교차 검증 후속: 확률로 읽을 수 없는 드롭률을 '확률 미상'으로 돌린다.

근거
  - 혼테일(8810018) → 혼테일의 목걸이(1122000): 메팁 원본에 같은 짝이 세 줄(60% · 140% · 200%, 수량은 모두 1개)이고
    https://matip.kr/com/db/api.php?action=monster_detail&id=8810018 (row_id 16833 · 16813 · 16818)
    수집기가 한 줄(2.0)만 남겼다. 100%를 넘는 값이 확률인지 기대 수량인지 원본에 설명이 없고,
    메이플기분 값(66.48%)과도 맞지 않아 어느 쪽으로도 고쳐 쓰지 않는다. 드롭한다는 사실은 두 자료에 모두 있다.
  - 메팁 값이 0인 12건: '드롭하지 않음'인지 '값 없음'인지 알 수 없다. 2026-09-02 패치에서 0.0을 NULL로 바꾼 것과 같은 처리.

원본 값은 mob_drop_sources 에 그대로 남는다. community(실측) 행과 유저 테이블은 건드리지 않는다.
사용: .venv/bin/python scripts/patch_20261225_crosscheck.py [--apply] [--db 경로]
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "data" / "maple.db"
BAD = "drop_rate IS NOT NULL AND (drop_rate <= 0 OR drop_rate > 1) AND COALESCE(drop_rate_source, '') <> 'community'"


def patch(conn: sqlite3.Connection) -> list[tuple]:
    rows = conn.execute(
        f"SELECT mob_id, item_id, item_name, drop_rate, drop_rate_source, list_source FROM mob_drops WHERE {BAD} ORDER BY 1, 2"
    ).fetchall()
    # 목록 출처가 비면 '무출처 행'으로 지워질 수 있어서, 드롭 목록에 있던 자료를 적어 둔다
    conn.execute(
        f"""UPDATE mob_drops SET
              list_source = COALESCE(list_source, CASE WHEN EXISTS (
                SELECT 1 FROM mob_drop_sources s WHERE s.mob_id = mob_drops.mob_id AND s.item_id = mob_drops.item_id
                  AND s.source = 'maplekibun') THEN 'maplekibun' ELSE drop_rate_source END),
              drop_rate = NULL, drop_rate_source = NULL
            WHERE {BAD}"""
    )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", default=str(DB))
    args = ap.parse_args()
    conn = sqlite3.connect(args.db)
    count = lambda: conn.execute("SELECT COUNT(*), SUM(drop_rate IS NULL) FROM mob_drops").fetchone()
    before = count()
    for row in patch(conn):
        print(*row, sep=" | ")
    print("전체 · 확률 미상:", before, "→", count(), "· 범위 밖 남음:",
          conn.execute(f"SELECT COUNT(*) FROM mob_drops WHERE {BAD}").fetchone()[0])
    if args.apply:
        conn.commit()
        print("적용했습니다.")
    else:
        conn.rollback()
        print("dry-run: 변경 없음. --apply 로 적용합니다.")


if __name__ == "__main__":
    main()
