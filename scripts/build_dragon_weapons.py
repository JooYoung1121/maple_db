#!/usr/bin/env python3
"""리프레 모스(Mos) 110제 드래곤 무기 제작 레시피 → data/dragon_weapons.json

레시피 출처 (2026-12-04 확인):
- 메랜닷컴 아이템 도감 '제작 방법' (메이플랜드 기준): https://maple-land.itshim.dev/item/<id>
  16종 모두 120,000 메소 + 기본 100제 무기 1 + 드래곤의 영혼 20 + 드래곤의 비늘 25 + 크리스탈/판 + 해당 무기 촉진제 1
- 교차 확인(원작 사설 서버 가이드, 크리스탈 수량 일치): https://royals.ms/forum/threads/lemurs-dragon-weapons-crafting-guide.33654/
  · 이 가이드는 해적 무기를 영혼·비늘 20/20으로 적었지만 메이플랜드 도감은 20/25 → 메랜 도감 값을 쓴다.
기본 스탯: 로컬 DB items.stats (원작 v62 기준 정옵), 이름은 mapleland_reference 한글명.

촉진제 규칙(원작 가이드): 촉진제 없이 만들면 항상 정옵, 촉진제를 넣으면 드롭 아이템처럼 옵션이 굴러가고
10% 확률로 제작이 실패해 재료가 사라진다. 메이플랜드 실측 확률은 공개된 적 없음 → 화면에 '원작 가정'으로 표기.

사용: python3 scripts/build_dragon_weapons.py
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from api.routes.mapleland_reference import mapleland_name_kr_map  # noqa: E402

SPIRIT, SCALE = 4000244, 4000245
STR_C, INT_C, DEX_C, LUK_C = 4005000, 4005001, 4005002, 4005003
MITHRIL, ADAMANTIUM = 4011002, 4011003
STIM = {  # 무기 종류 → 촉진제
    "한손검": 4130002, "한손도끼": 4130003, "한손둔기": 4130004, "두손검": 4130005, "두손도끼": 4130006,
    "두손둔기": 4130007, "창": 4130008, "폴암": 4130009, "완드": 4130010, "스태프": 4130011, "활": 4130012,
    "석궁": 4130013, "단검": 4130014, "아대": 4130015, "너클": 4130016, "건": 4130017,
}
# (완성품, 종류, 직업, 기본 무기, [(재료, 수량)...])
RECIPES = [
    (1302059, "한손검", "전사", 1302056, [(STR_C, 8)]),
    (1312031, "한손도끼", "전사", 1312030, [(STR_C, 8)]),
    (1322052, "한손둔기", "전사", 1322045, [(STR_C, 8)]),
    (1402036, "두손검", "전사", 1402035, [(STR_C, 8)]),
    (1412026, "두손도끼", "전사", 1412021, [(STR_C, 8)]),
    (1422028, "두손둔기", "전사", 1422027, [(STR_C, 8)]),
    (1432038, "창", "전사", 1432030, [(STR_C, 8)]),
    (1442045, "폴암", "전사", 1442044, [(STR_C, 8)]),
    (1372032, "완드", "마법사", 1372010, [(INT_C, 6), (LUK_C, 2)]),
    (1382036, "스태프", "마법사", 1382035, [(INT_C, 6), (LUK_C, 2)]),
    (1452044, "활", "궁수", 1452019, [(STR_C, 3), (DEX_C, 5)]),
    (1462039, "석궁", "궁수", 1462015, [(STR_C, 5), (DEX_C, 3)]),
    (1332049, "단검", "도적", 1332051, [(STR_C, 5), (DEX_C, 3)]),
    (1332050, "단검", "도적", 1332052, [(DEX_C, 3), (LUK_C, 5)]),
    (1472051, "아대", "도적", 1472053, [(DEX_C, 2), (LUK_C, 6)]),
    (1482013, "너클", "해적", 1482012, [(MITHRIL, 5), (INT_C, 3)]),
    (1492013, "건", "해적", 1492012, [(ADAMANTIUM, 5), (STR_C, 3)]),
]
STAT_KEYS = ["incPAD", "incMAD", "incSTR", "incDEX", "incINT", "incLUK", "incACC", "incEVA", "incMHP", "incMMP"]


def main() -> int:
    names = mapleland_name_kr_map("items")
    conn = sqlite3.connect(ROOT / "data" / "maple.db")
    out = []
    for wid, kind, job, base, extra in RECIPES:
        stats_raw, level = conn.execute("SELECT stats, level_req FROM items WHERE id=?", (wid,)).fetchone()
        stats = json.loads(stats_raw or "{}")
        mats = [(base, 1), (SPIRIT, 20), (SCALE, 25), *extra]
        for iid, _ in mats + [(STIM[kind], 1), (wid, 1)]:
            assert iid in names, f"노출 목록에 없는 아이템 {iid}"
        out.append({
            "id": wid,
            "name": names[wid],
            "kind": kind,
            "job": job,
            "level": level,
            "stats": {k: stats[k] for k in STAT_KEYS if stats.get(k)},
            "req": {k[3:]: v for k, v in stats.items() if k.startswith("req") and v},
            "materials": [{"id": i, "name": names[i], "count": c} for i, c in mats],
            "stimulator": {"id": STIM[kind], "name": names[STIM[kind]]},
            "meso": 120000,
        })
    data = {
        "npc": "모스",
        "location": "리프레 (마을 오른쪽 위, 정거장 입구 근처)",
        "sources": [
            {"label": "메랜닷컴 아이템 도감(메이플랜드 제작 레시피)", "url": "https://maple-land.itshim.dev/item/1332050"},
            {"label": "원작 기반 제작 가이드(MapleRoyals, 촉진제 규칙)", "url": "https://royals.ms/forum/threads/lemurs-dragon-weapons-crafting-guide.33654/"},
        ],
        "stimulator_fail_rate": 0.1,
        "notes": [
            "레시피(재료·수량·메소)는 메이플랜드 아이템 도감 기준입니다. 게임 안 모스 대화창과 다르면 게임 화면이 우선입니다.",
            "촉진제 없이 만들면 항상 기본 옵션(정옵)으로 나옵니다.",
            "촉진제를 넣으면 드롭 아이템처럼 옵션이 굴러가고, 10% 확률로 제작에 실패해 재료가 모두 사라집니다(원작 규칙).",
            "옵션 편차 폭·확률은 메이플랜드에서 공개된 적이 없어 메이커 시뮬과 같은 커뮤니티 실측 모델을 가정합니다.",
        ],
        "weapons": out,
    }
    path = ROOT / "data" / "dragon_weapons.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(out)}종 → {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
