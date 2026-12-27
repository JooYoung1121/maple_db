#!/usr/bin/env python3
"""2026-12-27 그림이 비어 있던 공개 아이템 17종의 icon_url 채우기.

기본 주소(GMS 92)에는 없지만 같은 ID 의 그림이 GMS 255 에 있고, 그쪽 이름도 우리 이름과 대응한다(2026-12-27 확인).
이름 확인: https://maplestory.io/api/GMS/255/item/{id}/name

일부러 넣지 않은 것: 2040210 눈 장식 체력 주문서 10% — GMS · KMS 에 없고, TWMS 217 의 같은 ID 는 성공률 60% 인 다른 주문서다.

items.icon_url 이 비어 있을 때만 채운다. 다른 칸과 유저 테이블은 건드리지 않는다.
사용: .venv/bin/python scripts/patch_20261227_item_icons.py [--apply] [--db 경로]
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ICON = "https://maplestory.io/api/GMS/255/item/{id}/icon"
ITEMS = {  # id: GMS 255 이름
    1082283: "Strong Machine Gloves",
    1402286: "Blast Reverse Nibleheim",
    2002039: "Moon-Crystal Power",
    2330007: "Armor-Piercing Bullet",
    4000896: "Thunder Spear",
    4000897: "Rainbow Drop",
    4000898: "Fiery Jewel",
    4000899: "Elderwraith Bone",
    4000900: "Hunter's Mask",
    4000901: "Old Dust",
    4000902: "Predator Helm",
    4000903: "Red Guard Helm",
    4000904: "Blue Guard Helm",
    4021013: "Basic Item Crystal",
    4021014: "Intermediate Item Crystal",
    4021015: "Advanced Item Crystal",
    4021016: "Superior Item Crystal",
}


def patch(conn: sqlite3.Connection) -> int:
    changed = 0
    for iid, name_en in ITEMS.items():
        n = conn.execute(
            "UPDATE items SET icon_url=? WHERE id=? AND COALESCE(icon_url, '')=''", (ICON.format(id=iid), iid)
        ).rowcount
        row = conn.execute("SELECT name FROM items WHERE id=?", (iid,)).fetchone()
        print(f"{iid} {row[0] if row else '(행 없음)'} / {name_en}: {n}행")
        changed += n
    return changed


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "maple.db")
    args = ap.parse_args()
    conn = sqlite3.connect(args.db)
    print(f"합계 {patch(conn)}행")
    if args.apply:
        conn.commit()
        print("적용 완료")
    else:
        conn.rollback()
        print("dry-run: 변경 없음. --apply 로 적용합니다.")
    conn.close()


if __name__ == "__main__":
    main()
