#!/usr/bin/env python3
"""황금사원 실측 반영 — 몬스터 경험치 7종 정정, 게임 표기 이름, NPC 2명, 돌 도깨비 드롭.

근거 (모두 12/24 이후 메이플랜드 화면)
  JANGSU  장수단풍잎 12/24 패치노트 https://youtu.be/kzCTmMtp31M?t=156 — 7종 경험치 47 · 61 · 89 · 126 · 218 · 301 · 555, 제한 시간 30분
          설명란에 "경험치와 제한 시간은 게임에서 직접 확인한 값"이라고 적혀 있다
  JONGHAP 종합게임정보통 파트2 https://youtu.be/XmZwEZrK9tw?t=62 — 같은 7개 값. 170 · 336 · 501은 게임과 다르다고 정정했다
  FARM    멍딩이 돌 도깨비 사냥 https://youtu.be/eqzksGLPi5c — 획득 기록 "경험치를 얻었습니다 (+555)", 이름표 "돌 도깨비",
          툴팁: 빨간색 가이아의 망토(0:27) · 귀 장식 체력 60%(0:45) · 폴암 공격력 60%(1:01) · 창 공격력 60%(1:25), 기타: 빨간 속옷(0:24)
  NDG     난동군 https://youtu.be/nnEJvNGiHPA?t=170 — NPC 쏨차이(원작 이름은 씀차이)와 돌 도깨비 퀘스트
  GUWON   구원의 메이플노트 https://youtu.be/RxYyYNCW_oc?t=1295 — 리타야의 퀘스트 「어미 원숭이가 훔쳐간 것」 창

골든 티켓의 조각은 황금사원 밖에서 모은다(장수단풍잎 https://youtu.be/QTur_BRUzM4?t=198, JONGHAP 파트1 댓글) → 원작 표의 도깨비 3종 드롭을 뺀다.
HP · 방어 · 회피는 메이플랜드 값이 공개되지 않아 원작 값을 그대로 둔다. 새로 넣는 드롭은 확률을 모르므로 NULL이다.
건드리는 것: mobs(exp · name) · entity_names_en · map_details(950100000의 NPC) · mob_drops 와 data/*.json. 유저 테이블은 건드리지 않는다.
사용: .venv/bin/python scripts/patch_20261226_golden_temple.py [--apply] [--db 경로] [--cache 원작 맵 JSON 폴더]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import patch_20261224_launch as launch  # noqa: E402
from scripts.patch_20261223_masteria import fetch, merge, put_name, write  # noqa: E402

DATA = ROOT / "data"
TOWN = 950100000
STONE = 9500389
JANGSU = "https://youtu.be/kzCTmMtp31M?t=156"
FARM = "https://youtu.be/eqzksGLPi5c"
NPC_SOURCES = {9000072: "https://youtu.be/nnEJvNGiHPA?t=170", 9000079: "https://youtu.be/RxYyYNCW_oc?t=1295"}
TICKET_PIECE = 4032605
# 영상 화면(툴팁 · 획득 기록)으로 확인한 돌 도깨비 드롭
STONE_DROPS = {4000565: "돌도깨비의 빨간 속옷", 1102022: "빨간색 가이아의 망토", 2040326: "귀 장식 체력 주문서 60%",
               2044401: "폴암 공격력 주문서 60%", 2044301: "창 공격력 주문서 60%"}


def patch(conn, raw):
    for mid, (name, _, _, exp) in launch.MOBS.items():
        old = conn.execute("SELECT exp FROM mobs WHERE id=?", (mid,)).fetchone()[0]
        conn.execute("UPDATE mobs SET exp=? WHERE id=?", (exp, mid))
        print(f"{name}: 경험치 {old} → {exp}")

    for nid, url in NPC_SOURCES.items():
        put_name(conn, "npc", nid, launch.NPCS[nid], "kms", url)
    from crawler.fetch_map_details import extract
    npcs = [n for n in json.loads(extract(raw)["npcs_json"]) if n[0] in launch.NPCS]
    if {n[0] for n in npcs} != set(launch.NPCS):
        raise SystemExit(f"황금사원 NPC가 다르다: {npcs}")
    conn.execute("UPDATE map_details SET npcs_json=? WHERE map_id=?", (json.dumps(npcs, separators=(",", ":")), TOWN))

    marks = ",".join("?" * len(launch.MOBS))
    gone = conn.execute(f"DELETE FROM mob_drops WHERE item_id=? AND mob_id IN ({marks}) AND COALESCE(drop_rate_source,'')<>'community'",
                        (TICKET_PIECE, *launch.MOBS)).rowcount
    for iid, name in STONE_DROPS.items():
        if not conn.execute("SELECT 1 FROM items WHERE id=? AND COALESCE(is_hidden,0)=0", (iid,)).fetchone():
            raise SystemExit(f"없는 아이템 {iid} {name}")
        # 원작 표의 확률(속옷 100%)은 메이플랜드 값이 아니라서 목록만 확인으로 남긴다
        if not conn.execute("UPDATE mob_drops SET list_source='community', drop_rate=NULL, drop_rate_source=NULL WHERE mob_id=? AND item_id=?",
                            (STONE, iid)).rowcount:
            conn.execute("INSERT INTO mob_drops (mob_id, item_id, item_name, list_source) VALUES (?,?,?,'community')", (STONE, iid, name))
    print(f"NPC {len(npcs)}명 · 티켓 조각 드롭 {gone}건 제거 · 돌 도깨비 확인 드롭 {len(STONE_DROPS)}종")


def patch_json():
    ref = json.loads((DATA / "mapleland_reference.json").read_text(encoding="utf-8"))
    new = {"mobs": [{"id": STONE, "name_kr": launch.MOBS[STONE][0]}],
           # 사이트 공개 목록에 없던 드롭. 없으면 몬스터 화면의 드롭에서 빠진다
           "items": [{"id": 4000565, "name_kr": STONE_DROPS[4000565], "level": 0, "jobs": "공용"}],
           "npcs": [{"id": i, "name_kr": launch.NPCS[i], "source_url": url, "map_ids": [TOWN]} for i, url in NPC_SOURCES.items()]}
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
    # 라이브의 mobs 행은 시드로 덮이지 않는다 → 서버가 시작할 때 이 값으로 고친다
    ov = json.loads((DATA / "mapleland_overrides.json").read_text(encoding="utf-8"))
    ov["updated_at"] = "2026-12-26"
    for mid, (_, level, _, exp) in launch.MOBS.items():
        ov["mobs"][str(mid)] = {"level": level, "exp": exp, "source_note": f"level: official event notice {launch.TEMPLE} / exp: in-game check {JANGSU}"}
    ov["renames"]["mob"][str(STONE)] = launch.MOBS[STONE][0]
    write("mapleland_overrides.json", ov)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", default=str(DATA / "maple.db"))
    ap.add_argument("--cache", type=Path)
    args = ap.parse_args()
    conn = sqlite3.connect(args.db)
    patch(conn, fetch([TOWN], args.cache)[TOWN])
    if not args.apply:
        conn.rollback()
        print("dry-run: 변경 없음. --apply 로 적용합니다.")
        return
    patch_json()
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
