#!/usr/bin/env python3
"""마스테리아 나머지: 크림슨우드 성채 공략(파티퀘스트) 맵 · 헌티드하우스 내부 맵과 몬스터 · 마스테리아 NPC.

근거
  PQ     1/23 패치노트 https://maple.land/board/notices/y71qps22nn1ze094s3rpctfh — 파티퀘스트 맵 이름
  HOUSE  10/16 패치노트 https://maple.land/board/notices/divstulm9zktgp8sbljleudu — 헌티드하우스 맵 · 몬스터 이름
  BOOK   11/20 패치노트 https://maple.land/board/notices/m1sznin3e0vhesd1v84lwfow — 일반 스펙 전환, 입장 제한 해제
  EVENT  할로윈의 헌티드 하우스 https://maple.land/board/events/rdk5v4uj3nptv3v4whx13618 — 이벤트 NPC 이름
  HUB    메랜Hub https://maplelandhub.com/monster/9400559 등 — 몬스터 이름과 ID의 짝, 출현 맵
  ITS    메랜닷컴 https://www.itshim.dev/npc/9201096 등 — NPC 한글 이름과 서 있는 맵

원작 버전: 파티퀘스트는 GMS v92, 헌티드하우스 내부는 GMS v64를 쓴다. 공지에 '날아다니는 책'이 있고
올리비아 계열 맵 · NPC · 몬스터가 없으며, 메랜Hub의 폭식 구울(도서관만) · 부두(8곳) 출현 맵이 v64와만 맞는다.

건드리는 것: maps · map_details · mob_spawns · mobs(is_hidden) · entity_names_en 과 data/*.json. 유저 테이블은 건드리지 않는다.
NPC가 서 있는 맵은 data/mapleland_npcs.json 의 map_ids 에 둔다(라이브 npcs 행은 시드로 덮이지 않는다).
사용: .venv/bin/python scripts/patch_20261223_masteria_rest.py [--apply] [--db 경로] [--cache 원작 맵 JSON 폴더]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.patch_20261223_masteria import API, DATA, fetch, merge, put_name, write  # noqa: E402

API_V64 = API.replace("/92/", "/64/")
PQ = "https://maple.land/board/notices/y71qps22nn1ze094s3rpctfh"
HOUSE = "https://maple.land/board/notices/divstulm9zktgp8sbljleudu"
EVENT = "https://maple.land/board/events/rdk5v4uj3nptv3v4whx13618"
STATUE = "https://maple.land/board/notices/lmbhto76aqcltrrmewfmna61"
LEAP = "https://maple.land/board/events/q4ttzpuf0wkkougo8ip39oko"
HUB = "https://maplelandhub.com/monster/"
ITS = "https://www.itshim.dev/npc/"

PQ_MAPS = {
    610030100: "성소의복도", 610030200: "잊힌보관소", 610030300: "민첩성의시험", 610030400: "지혜의시험",
    610030500: "결속의시험", 610030510: "전사통달의방", 610030520: "마법사통달의방1", 610030521: "마법사통달의방2",
    610030522: "마법사통달의방3", 610030530: "도적통달의방", 610030540: "궁수통달의방", 610030550: "해적통달의방",
    610030600: "그랜드마스터의회의장", 610030700: "비밀의방", 610030800: "크림슨우드무기고",
}
ROOMS = ("소필리아의 방", "치장실", "서재", "피아노방", "장난감방", "비어있는 방")
HOUSE_MAPS = {
    682000100: "맨션 중앙홀", 682000200: "유령 굴뚝",
    # 공지에도 '복도 : 잃어버린 나'가 두 번 적혀 있다 (원작 Where am I? / Where are you?)
    682000300: "복도", 682000400: "복도 : 잃어버린 나", 682000500: "복도 : 잃어버린 나", 682000600: "복도 : 반복되는 미로",
    **{hall + i: room for hall in (682000300, 682000400, 682000500, 682000600) for i, room in enumerate(ROOMS, 1)},
    682000700: "호박 금고", 682000800: "도서관", 682000900: "인형공방",
}
MAPS = {**{m: ("크림슨우드 성채 공략", n, PQ) for m, n in PQ_MAPS.items()},
        **{m: ("헌티드하우스", n, HOUSE) for m, n in HOUSE_MAPS.items()}}
# ID: (이름, 레벨, 근거). 레벨 · HP · 경험치는 원작 값이고 메랜Hub 표기와 같다
MOBS = {
    9400556: ("폭식 구울", 21, HUB + "9400556"),
    9400557: ("사이코 잭 상자", 30, HOUSE),
    9400558: ("사이코 잭", 30, HUB + "9400558"),
    9400559: ("소필리아 인형", 50, HUB + "9400559"),
    9400560: ("소필리아 인형의 머리", 50, HUB + "9400560"),
    9400561: ("부두", 60, HUB + "9400561"),
    9400562: ("후두", 60, HUB + "9400562"),
    9400563: ("나이트메어", 40, HUB + "9400563"),
}
CITY = 600000000
SEASON = "할로윈 이벤트(2026-10-16 ~ 2026-11-14)에 나온 NPC입니다."
# ID: (이름, 서 있는 맵, 근거[, 안내])
NPCS = {
    9201050: ("아이스버드 슬림", [CITY], None),
    9201051: ("존 바리케이드", [600020000, CITY], None),
    9201052: ("폭스윗 교수", [CITY], None),
    9201053: ("잭 마스크", [CITY], None),
    9201054: ("리타 롤리스", [CITY], None),
    9201055: ("엘팜 골랍", [CITY], None),
    9201056: ("NLC 택시", [CITY, 682000000], None),
    9201057: ("벨", [103000100, 600010001], None),
    9201058: ("델피", [CITY], None),
    9201059: ("카일", [CITY], None),
    9201060: ("미키", [CITY], None),
    9201068: ("개찰구", [600010001], LEAP),
    9201071: ("태양석 묘비", [600020400], None),
    9201072: ("월석묘비", [600020500], None),
    9201073: ("묘비", [600020600], None),
    9201083: ("글리머맨", [CITY], None),
    9201095: ("피오나", [610010004], None),
    9201096: ("잭", [610020011], None),
    9201097: ("조코", [610010004], None),
    9201098: ("루칸", [610010003], None),
    9201099: ("모", [610010004], None),
    9201100: ("태그린", [610010004], None),
    9201102: ("스티지맨", [CITY], None),
    9201103: ("리들리", [610020006], None),
    9201104: ("현자", [610020000, 610020001, 610020004], None),
    9201105: ("현자", [610020000, 610020001, 610020005], None),
    9201107: ("마스터 워리어", [610030000], None),
    9201108: ("마스터 보우맨", [610030000], None),
    9201109: ("마스터 메이지", [610030000], None),
    9201110: ("마스터 시프", [610030000], None),
    9201111: ("마스터 파이렛", [610030000], None),
    9201113: ("잭", [610030020], None),
    9201115: ("전투 석상", [610030600], STATUE),
    9201075: ("요원 팔콘", [], EVENT, SEASON),
    9201076: ("루드밀라", [], EVENT, SEASON),
    9201077: ("조나스 프렌더개스트", [], EVENT, SEASON),
    9201078: ("소필리아", [], EVENT, SEASON),
    9201079: ("톰 할아버지", [], EVENT, SEASON),
    9201080: ("에드먼드", [], EVENT, SEASON),
}
UNMATCHED = [
    "몬스터 '먹보 구울': 원작의 다른 구울(9400565)로 추정되지만 이름과 ID를 함께 적은 자료가 없음(도서관 16마리)",
    "몬스터 '날아다니는 책': 원작에 보라 · 주황 · 파랑(9400553~9400555) 세 종이 있어 하나로 짝지을 수 없음",
    "원작 거울 유령(9400564): 공지에 이름이 없음",
    "원작 올리비아 계열 맵(682010000~682010203) · NPC · 몬스터: 공지에 이름이 없음",
    "NPC 9201081 Rob: 메랜닷컴 표기 '도둑'이 이름(Rob)을 뜻으로 옮긴 것으로 보여 인게임 확인 필요",
    "NPC 9201066 · 9201087 · 9201093 · 9201094 · 9201101: 한글 이름 근거 없음(메랜닷컴도 영문)",
    "NLC 몰의 미용 NPC(9201061~9201065 등), 9201112 · 9201114: 한글 이름 근거 없음",
    "헌티드하우스 이벤트 NPC 6명의 위치: 맵 이름이 확인된 자료가 없어 비워 둠",
    "파티퀘스트 몬스터(마르가나 · 레드 너그 · 마스터 가디언 등): 이번 범위 밖, 맵에는 도감에 있는 몬스터만 표시",
]


def patch_db(conn, raw, listed):
    from crawler.fetch_map_details import extract, extract_portals
    now = datetime.now(timezone.utc).isoformat()
    log = []
    for mid, (name, level, _url) in MOBS.items():
        row = conn.execute("SELECT level FROM mobs WHERE id=?", (mid,)).fetchone()
        if not row or row[0] != level:
            raise SystemExit(f"몬스터 {mid} {name}: DB 레벨 {row} ≠ {level}")
        conn.execute("UPDATE mobs SET is_hidden=0 WHERE id=?", (mid,))
    for nid, (name, _maps, url, *_note) in NPCS.items():
        if not conn.execute("SELECT 1 FROM npcs WHERE id=?", (nid,)).fetchone():
            raise SystemExit(f"없는 NPC {nid}")
        put_name(conn, "npc", nid, name, "kms", url or f"{ITS}{nid}")
    for mid, (region, name, url) in MAPS.items():
        if not conn.execute("UPDATE maps SET area='마스테리아' WHERE id=?", (mid,)).rowcount:
            raise SystemExit(f"없는 맵 {mid}")
        put_name(conn, "map", mid, name, "kms", url)
        d = extract(raw[mid])
        every = json.loads(d["spawns_json"])
        spawns = [s for s in every if s[0] in listed]
        left = Counter(s[0] for s in every if s[0] not in listed)
        d.update(spawns_json=json.dumps(spawns, separators=(",", ":")), portals_json=extract_portals(raw[mid], mid), crawled_at=now)
        cols = ["map_id", *d]
        conn.execute(f"INSERT OR REPLACE INTO map_details ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", (mid, *d.values()))
        counts = Counter(s[0] for s in spawns)
        conn.execute("DELETE FROM mob_spawns WHERE map_id=?", (mid,))
        conn.executemany("INSERT INTO mob_spawns (mob_id, map_id, map_name, spawn_count) VALUES (?,?,?,?)",
                         [(m, mid, name, c) for m, c in counts.items()])
        log.append(f"{region}: {name} ({mid}) ← {raw[mid].get('name', '').strip()} · 몬스터 {len(counts)}종 {sum(counts.values())}마리"
                   + (f" · 도감에 없어 뺀 것 {dict(left)}" if left else ""))
    return log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", default=str(DATA / "maple.db"))
    ap.add_argument("--cache", type=Path)
    args = ap.parse_args()
    ref = json.loads((DATA / "mapleland_reference.json").read_text(encoding="utf-8"))
    conn = sqlite3.connect(args.db)
    listed = {r["id"] for r in ref["entities"]["mobs"]["records"]} | set(MOBS)
    sub = lambda v: args.cache / v if args.cache else None  # noqa: E731
    raw = {**fetch(PQ_MAPS, sub("v92")), **fetch(HOUSE_MAPS, sub("v64"), API_V64)}
    print("\n".join(patch_db(conn, raw, listed)))
    print(f"맵 {len(MAPS)}곳 · 몬스터 {len(MOBS)}종 · NPC {len(NPCS)}명\n넣지 않음 · 미확정:\n- " + "\n- ".join(UNMATCHED))
    if not args.apply:
        conn.rollback()
        print("dry-run: 변경 없음. --apply 로 적용합니다.")
        return

    new = {
        "maps": [{"id": i, "name_kr": f"{region}: {name}", "source_url": url} for i, (region, name, url) in MAPS.items()],
        "mobs": [{"id": i, "name_kr": v[0], "level": v[1], "hp": conn.execute("SELECT hp FROM mobs WHERE id=?", (i,)).fetchone()[0],
                  "source_url": v[2]} for i, v in MOBS.items()],
        "npcs": [{"id": i, "name_kr": name, "source_url": url or f"{ITS}{i}", **({"map_ids": maps} if maps else {}),
                  **({"note": note[0]} if note else {})} for i, (name, maps, url, *note) in NPCS.items()],
    }
    for kind, rows in new.items():
        node = ref["entities"][kind]
        merge(node["records"], rows)
        node["total"] = len(node["records"])
        solo = json.loads((DATA / f"mapleland_{kind}.json").read_text(encoding="utf-8"))
        merge(solo[kind], rows)
        solo["total"] = len(solo[kind])
        write(f"mapleland_{kind}.json", solo)
    write("mapleland_reference.json", ref)
    # 라이브의 mobs.name 은 시드로 덮이지 않는다 → 서버 시작 때 이 표로 맞춘다
    ov = json.loads((DATA / "mapleland_overrides.json").read_text(encoding="utf-8"))
    ov["renames"]["mob"].update({str(i): v[0] for i, v in MOBS.items()})
    write("mapleland_overrides.json", ov)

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
