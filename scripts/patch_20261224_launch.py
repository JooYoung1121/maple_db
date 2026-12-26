#!/usr/bin/env python3
"""아란 출시(12/24) 패치노트 · 이벤트 반영 — 스킬 6종 조정, 이벤트 장비 수치, 황금사원.

근거
  PATCH   12/24 패치노트 https://maple.land/board/notices/eprczvb2pqzqttbcvsujojpa — 스킬 조정(값은 patch_20261223_aran.OFFICIAL)
  GROW    아란 성장 지원 이벤트 https://maple.land/board/events/h0yilmafqk7vvi0yiqo4t8m2 — 첨부 툴팁의 반지 · 훈장 수치
  TEMPLE  황금사원으로의 초대 https://maple.land/board/events/agphah8s33r2bfm0aqdsnk9w — 첨부 대화창의 사원 · 동굴 이름과 몬스터 레벨
  KIBUN   빅뱅 전 KMS 황금사원 몬스터 https://maplekibun.tistory.com/655 (저장소 blog_posts 사본) — HP가 DB와 같다
  경험치: 게임 확인값(patch_20261226_golden_temple.py). 원작 자료의 52 · 70 · 120 · 200 · 170 · 336 · 501과 다르다
  맵 구조 · 마릿수: maplestory.io GMS v92 — 원작 참고값

라바나(보스) · 태양의 불꽃 · 프리미엄 골든 티켓은 원작에 있지만 공지에 없어 공개하지 않는다.
건드리는 것: skills · sim_* · quests(안내 문구) · items(stats) · mobs(is_hidden) · maps · map_details · mob_spawns ·
entity_names_en 과 data/*.json. 유저 테이블은 건드리지 않는다. 퀘스트는 ID가 바뀌지 않게 문구만 고친다.
사용: .venv/bin/python scripts/patch_20261224_launch.py [--apply] [--db 경로] [--cache 원작 맵 JSON 폴더]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import patch_20261223_aran as aran  # noqa: E402
from scripts.patch_20261223_masteria import fetch, merge, put_name, write  # noqa: E402

DATA = ROOT / "data"
GROW = "https://maple.land/board/events/h0yilmafqk7vvi0yiqo4t8m2"
TEMPLE = "https://maple.land/board/events/agphah8s33r2bfm0aqdsnk9w"
AREA = "황금사원"


def stat(all_stats=0, **rest):
    return {**({k: all_stats for k in ("incSTR", "incDEX", "incINT", "incLUK")} if all_stats else {}), **rest}


# 공지 첨부 툴팁. 원작(반지 공 · 마 +3, 훈장 올스탯 +1/+2/+3)과 다르다
EVENT_GEAR = {
    1112405: stat(3, incPAD=1, incMAD=4, incMHP=30, incMMP=30),
    1142134: stat(incACC=2),
    1142135: stat(1, incACC=3),
    1142136: stat(2, incACC=5, incMHP=50),
}
MAPS = {950100000: "황금사원", 950100100: "원숭이 사원1", 950100200: "원숭이 사원2", 950100300: "원숭이 사원3", 950100400: "원숭이 사원4",
        950100500: "도깨비 동굴1", 950100600: "도깨비 동굴2", 950100700: "도깨비 동굴3"}
# ID: (이름, 레벨, HP, 경험치)
MOBS = {9500383: ("사나운 원숭이", 15, 250, 47), 9500384: ("어미 원숭이", 21, 350, 61), 9500385: ("흰털 아기 원숭이", 27, 650, 89),
        9500386: ("흰털 어미 원숭이", 34, 1040, 126), 9500387: ("파란 도깨비", 43, 2200, 218), 9500388: ("빨간 도깨비", 54, 4150, 301),
        9500389: ("돌 도깨비", 66, 9300, 555)}
# 공지나 게임 화면에 보이는 NPC만
NPCS = {9000072: "쏨차이", 9000079: "리타야", 9000073: "룽 대사", 9000075: "찬", 9000076: "따이", 9000077: "토니쟈", 9000078: "유스", 9000080: "다오"}
ITEMS = {4001431: "골든 티켓", 4032605: "골든 티켓의 조각"}


def patch_temple(conn, raw):
    from crawler.fetch_map_details import extract, extract_portals
    now = datetime.now(timezone.utc).isoformat()
    for mid, (name, *want) in MOBS.items():
        row = conn.execute("SELECT hp, exp FROM mobs WHERE id=?", (mid,)).fetchone()
        if not row or list(row) != want[1:]:
            raise SystemExit(f"몬스터 {mid} {name}: DB {row} ≠ {want}")
        # 흰털 아기 원숭이는 원작 덤프가 20, 공지는 27
        conn.execute("UPDATE mobs SET is_hidden=0, level=? WHERE id=?", (want[0], mid))
    for mid, name in MAPS.items():
        if not conn.execute("UPDATE maps SET area=? WHERE id=?", (AREA, mid)).rowcount:
            raise SystemExit(f"없는 맵 {mid}")
        put_name(conn, "map", mid, name, "kms", TEMPLE)
        d = extract(raw[mid])
        npcs = [n for n in json.loads(d["npcs_json"]) if n[0] in NPCS]
        d.update(npcs_json=json.dumps(npcs, separators=(",", ":")), portals_json=extract_portals(raw[mid], mid), crawled_at=now)
        cols = ["map_id", *d]
        conn.execute(f"INSERT OR REPLACE INTO map_details ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", (mid, *d.values()))
        counts = Counter(s[0] for s in json.loads(d["spawns_json"]))
        if set(counts) - set(MOBS):
            raise SystemExit(f"{name}: 모르는 몬스터 {counts}")
        conn.execute("DELETE FROM mob_spawns WHERE map_id=?", (mid,))
        conn.executemany("INSERT INTO mob_spawns (mob_id, map_id, map_name, spawn_count) VALUES (?,?,?,?)",
                         [(m, mid, name, c) for m, c in counts.items()])
        print(f"맵 {name} ({mid}) · {dict(counts)} · NPC {len(npcs)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", default=str(DATA / "maple.db"))
    ap.add_argument("--cache", type=Path)
    args = ap.parse_args()
    conn = sqlite3.connect(args.db)
    patch_temple(conn, fetch(MAPS, args.cache))
    jobs, skills = aran.patch_skills(conn)
    quests = 0
    for q in aran.quest_rows():
        quests += conn.execute("UPDATE quests SET note=?, tip=? WHERE category='아란' AND is_mapleland=0 AND name=?", (q["note"], q["tip"], q["name"])).rowcount
    print(f"스킬 {len(skills)}종(공식 조정 {len(aran.OFFICIAL)}) · 퀘스트 안내 {quests}종 · 이벤트 장비 {len(EVENT_GEAR)}종")
    if not args.apply:
        conn.rollback()
        print("dry-run: 변경 없음. --apply 로 적용합니다.")
        return

    ref = json.loads((DATA / "mapleland_reference.json").read_text(encoding="utf-8"))
    new = {
        "maps": [{"id": i, "name_kr": f"{AREA}: {n}", "source_url": TEMPLE} for i, n in MAPS.items()],
        "mobs": [{"id": i, "name_kr": n, "level": lv, "hp": hp, "source_url": TEMPLE} for i, (n, lv, hp, _) in MOBS.items()],
        "npcs": [{"id": i, "name_kr": n, "source_url": TEMPLE, "map_ids": [950100000]} for i, n in NPCS.items()],
        "items": [{"id": i, "name_kr": n, "level": 0, "jobs": "공용", "source_url": TEMPLE} for i, n in ITEMS.items()],
    }
    for kind, rows in new.items():
        node = ref["entities"][kind]
        merge(node["records"], rows)
        node["total"] = len(node["records"])
        text = (DATA / f"mapleland_{kind}.json").read_text(encoding="utf-8")
        solo = json.loads(text)
        merge(solo[kind], rows)
        solo["total"] = len(solo[kind])
        write(f"mapleland_{kind}.json", solo, 1 if text.startswith('{\n "') else 2)
    write("mapleland_reference.json", ref)
    ov = json.loads((DATA / "mapleland_overrides.json").read_text(encoding="utf-8"))
    ov["updated_at"] = "2026-12-24"
    ov["visible_mobs"] = sorted(set(ov["visible_mobs"]) | set(MOBS))
    # 라이브의 mobs 행은 시드로 덮이지 않는다 → 공지와 다른 레벨은 여기서도 고친다
    for mid, (_, level, _, exp) in MOBS.items():
        ov["mobs"].setdefault(str(mid), {}).update(level=level, exp=exp)
    for iid, stats in EVENT_GEAR.items():
        ov["items"][str(iid)] = {"stats": stats, "source_note": f"2026-12-24 official event notice: {GROW}"}
    write("mapleland_overrides.json", ov)
    aran.write_bundle(jobs, skills)

    from crawler.db import apply_mapleland_overrides, apply_mapleland_reference_names, rebuild_search_index
    conn.commit()
    apply_mapleland_overrides(conn)
    apply_mapleland_reference_names(conn)
    rebuild_search_index(conn)
    conn.commit()
    conn.close()
    print("적용 완료 (유저 테이블 변경 없음)")


if __name__ == "__main__":
    main()
