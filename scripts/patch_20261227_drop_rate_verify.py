#!/usr/bin/env python3
"""2026-12-27 드롭률 검증 후속: 옛메 블로그(maplekibun) 값뿐인 확률을 '확률 미상'으로 돌린다.

근거: 같은 (몹, 아이템)에 메랜DB·메팁 값이 함께 있는 짝에서 블로그 값은 중앙값 기준 장비 43배, 주문서 35배,
기타 26배 높다. 척도가 다른 값을 확률로 보여주면 돼지 → 악의 기운 100% 처럼 읽히므로 숫자를 내린다.
드롭한다는 목록은 남기고(list_source='maplekibun'), 원래 숫자는 mob_drop_sources 에 보존한다.
community(실측) 행과 유저 테이블은 건드리지 않는다.
사용: .venv/bin/python scripts/patch_20261227_drop_rate_verify.py [--apply] [--db 경로]
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "data" / "maple.db"
KIBUN = "drop_rate_source = 'maplekibun' AND drop_rate IS NOT NULL"


def patch(conn: sqlite3.Connection) -> int:
    conn.execute(
        f"""INSERT OR IGNORE INTO mob_drop_sources (mob_id, item_id, source, rate, drop_source, fetched_at)
            SELECT mob_id, item_id, 'maplekibun', drop_rate, 'maplekibun.tistory.com/892', '2026-12-27 00:00:00'
            FROM mob_drops WHERE {KIBUN}"""
    )
    return conn.execute(
        f"""UPDATE mob_drops SET list_source = COALESCE(list_source, 'maplekibun'), drop_rate = NULL, drop_rate_source = NULL
            WHERE {KIBUN}"""
    ).rowcount


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", default=str(DB))
    args = ap.parse_args()
    conn = sqlite3.connect(args.db)

    def count():
        return conn.execute("SELECT COUNT(*), SUM(drop_rate IS NULL) FROM mob_drops").fetchone()

    before = count()
    print("옛메 값 → 확률 미상:", patch(conn), "행 · 전체/미상:", before, "→", count())
    if args.apply:
        conn.commit()
        print("적용했습니다.")
    else:
        conn.rollback()
        print("dry-run: 변경 없음. --apply 로 적용합니다.")


if __name__ == "__main__":
    main()
