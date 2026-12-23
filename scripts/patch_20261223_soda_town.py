#!/usr/bin/env python3
"""2026-12-23 소다타운(행복한 마을 · 눈 덮인 숲) 몬스터 · 스노우보드 드롭 + 점검에서 찾은 데이터 수정.

근거
  EVENT  이벤트 공지 https://maple.land/board/events/o2n8rme35zch7jvkc26dv3qn — 몬스터 12종 이름 · 레벨, 보드 드롭 이벤트
  VIDEO  난동군 영상(12/21) https://www.youtube.com/watch?v=DSkoeJwUqDU — 소다타운 HP · EXP · 드롭, 보드별 드롭 몬스터
         "유저 제보와 코크타운 원작을 함께 정리 … 참고용"(영상 설명). 확률은 나오지 않으므로 넣지 않는다.
         주문서 성공률은 아이콘 색으로 읽었다: 청록 100% · 붉은색 60% · 금색 10% (원작 2040000/2040001/2040002 아이콘과 같음)
  PATCH  12/18 패치노트 https://maple.land/board/notices/anm97wv2oacm6l63ilxfxz6s — 리버스 4종 공격속도, 크림슨 재료, 무릉 진진
  CWK    1/9 패치노트 https://maple.land/board/notices/ni0iwqua6h7urj76flpfvfpi — 크림슨우드 산맥 몬스터 이름 · 레벨 · 경험치

추론: 소다타운 몬스터는 원작 코크타운(9500143~9500154)을 다시 꾸민 것이라 같은 ID에 이름 · 수치를 덮는다.
  앞 4종의 HP · EXP와 영상의 주문서가 원작 표와 같다. 단 골렘 2종의 ID 짝은 레벨 순서로 맞춘 것이다.

건드리는 것: mobs · items · mob_drops · npcs · maps · entity_names_en(추가) 와 data/*.json. 유저 테이블은 건드리지 않는다.
사용: .venv/bin/python scripts/patch_20261223_soda_town.py [--apply] [--db 경로]
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data"
EVENT = "https://maple.land/board/events/o2n8rme35zch7jvkc26dv3qn"
PATCH = "https://maple.land/board/notices/anm97wv2oacm6l63ilxfxz6s"
CWK = "https://maple.land/board/notices/ni0iwqua6h7urj76flpfvfpi"
SRC = "event"  # DropRateBadge '이벤트'

# id: (이름, 레벨, HP, EXP, 재료 ID, 재료 이름, 그 밖의 드롭)
SODA = {
    9500144: ("아이스 달팽이", 32, 120, 19, 4000214, "소다 젬", (2040705, 2040702)),
    9500151: ("메-리 슬라임", 35, 240, 26, 4000209, "메-리 슬라임의 액체", (2040705, 2040707)),
    9500152: ("메-리 버섯", 38, 350, 32, 4000221, "소다 병뚜껑", (2044502, 2044301)),
    9500143: ("메-리 돼지", 38, 1400, 72, 4000210, "메-리 돼지의 크리스마스 리본", (2043300, 2043700)),
    9500153: ("아이스 페페", 73, 15500, 488, 4000216, "특제 소다 캔", (2044602, 2044302)),
    9500154: ("아이스 다크페페", 78, 20000, 650, 4000217, "특제 제로 소다 캔", (2043202, 2044101)),
    9500145: ("아이스 스파커", 68, 12000, 378, 4000211, "소다병 큐브", (2043002, 2043102)),
    9500146: ("아이스 프리져", 72, 15200, 479, 4000212, "소다 문양 큐브", (2041017, 2041020)),
    9500148: ("아이스 엄티", 75, 15800, 498, 4000218, "아이스 엄티의 등껍질", (2040031, 2043701)),
    9500149: ("아이스 골렘", 82, 28000, 1250, 4000219, "아이스 골렘의 돌조각", (2040026, 2040316)),
    9500150: ("아이스 다크골렘", 87, 36000, 2000, 4000220, "아이스 다크골렘의 돌조각", (2044401, 2070005)),
    9500147: ("아이스 예티와 페페", 94, 43000, 2500, 4000213, "소다 카드", (2040701, 2044402)),
}
# 레벨이 크게 바뀌어 원작 값을 그대로 보여주면 틀리는 스탯은 비운다(미공개)
UNKNOWN = {k: None for k in ("mp", "defense", "accuracy", "evasion", "physical_damage", "magic_damage", "magic_defense", "speed")}

# 보드 ID: 드롭 몬스터 ID — 이번 영상
BOARDS = {
    1442012: [210100, 9400573, 1130100, 2130103, 2110200, 2130100, 2230101, 2110300, 9400400, 9400404],
    1442013: [9600003, 2110301, 9600004, 3230400, 5200001, 3210100, 9600006, 3230101, 3230100],
    1442014: [5400000, 3230200, 9600005, 3230302, 3210208, 3230405, 9600007, 9410007, 4230101, 4230100, 4230201],
    1442015: [4110300, 4230117, 4230124, 4230123, 4230106, 4230300, 9400583, 4230115, 4240000],
    1442016: [9410011, 5130100, 5120000, 5120502, 5120506, 5100004, 5120500, 5130108, 5130102, 6230600, 6130209, 9400576],
    1442017: [7130104, 7130002, 8140001, 7130020, 7130010, 7160000, 8141000, 9400580],
    1442030: [8150301, 8150101, 8150302, 8150201, 8190002, 8190004],
}
# 같은 제작자의 12/10 영상(https://www.youtube.com/watch?v=ppCxmdNxb4k, 작년 제보)에만 있던 몬스터
BOARDS_PREV = {
    1442012: [1110101, 2230102],
    1442013: [3000005, 3110102, 3110100, 3210205],
    1442014: [3210800, 9410006],
    1442016: [5120002, 5110301, 5130107, 6230602, 6230601],
    1442017: [8140300, 8140101],
}
# 크림슨우드 산맥 — 도감 화이트리스트에 통째로 빠져 있던 공식 몬스터: (이름, 레벨, 경험치 변경값)
CWK_MOBS = {
    9400573: ("아기 티폰", 10, None), 9400583: ("레프러콘", 45, None), 9400587: ("팬텀 트리", 50, None),
    9400585: ("크림슨 트리", 50, None), 9400576: ("윈드레이더", 70, 650), 9400581: ("스톰브레이커", 80, None),
    9400577: ("파이어브랜드", 90, None), 9400580: ("엘더레이스", 95, None), 9400574: ("티폰", 100, 1600),
    9400579: ("나이트섀도우", 100, None), 9400582: ("크림슨 가디언", 120, None),
    9400549: ("머리없는 기수", 101, None), 9400575: ("빅풋", 110, None),
}
CWK_ITEMS = {4032004: "진홍색 장작", 4032005: "티폰의 깃털", 4032012: "크림슨 하트"}
# 12/18 공격속도 — 숫자 코드: 5 빠름 · 6 보통 (공지는 단계 이름만 밝힘, '빠름'은 4·5 중 한 단계 위인 5로 둔다)
SPEED = {1442067: ("리버스 디에스이라에", "6", "느림 → 보통"), 1322061: ("리버스 알라르간도", "5", "보통 → 빠름"),
         1312038: ("리버스 버디슈", "5", "보통 → 빠름"), 1422038: ("리버스 벨로체", "6", "느림 → 보통")}
# 6/2 패치노트로 닫힌 지역(버섯의 성 · 커닝스퀘어) 몬스터 — 이 몬스터만 주는 카드는 공개하지 않는다
CLOSED_MOBS = set(range(3300000, 3300009)) | set(range(3400000, 3400009))


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def ref_records(d, kind):
    return d["entities"][kind]["records"] if "entities" in d else d[kind]


def publish_items(conn, ref_items, ref_mobs):
    """드롭 자료에 있는데 도감에 없던 것 중 메이플랜드에 있는 것이 확실한 묶음만 고른다."""
    kms = dict(conn.execute("SELECT entity_id, name_en FROM entity_names_en WHERE entity_type='item' AND source='kms'"))
    out = {i: kms[i] for i in [*range(4007000, 4007008), *range(4130018, 4130023), 2290113]}
    for iid, mobs in conn.execute(
        "SELECT item_id, GROUP_CONCAT(mob_id) FROM mob_drops WHERE item_id/10000=238 GROUP BY item_id"
    ).fetchall():
        live = {int(m) for m in mobs.split(",")} & ref_mobs - CLOSED_MOBS
        if live and kms.get(iid):
            out[iid] = kms[iid]
    return {i: n for i, n in sorted(out.items()) if i not in ref_items}


def upsert_drop(conn, mob, item, name, keep_rate=False):
    conn.execute(
        """INSERT INTO mob_drops (mob_id, item_id, item_name, drop_rate, drop_rate_source, list_source)
           VALUES (?,?,?,NULL,?,?) ON CONFLICT(mob_id, item_id) DO UPDATE SET
             item_name=excluded.item_name, drop_rate=NULL, drop_rate_source=excluded.drop_rate_source,
             list_source=excluded.list_source WHERE mob_drops.drop_rate_source IS NOT 'community'""",
        (mob, item, name, SRC, SRC))


def patch_db(conn, published, names):
    log = []
    for mid, (name, lv, hp, exp, mat, mat_name, etc) in SODA.items():
        conn.execute("UPDATE items SET name=? WHERE id=?", (mat_name, mat))
        conn.execute("UPDATE mob_drops SET item_name=? WHERE item_id=?", (mat_name, mat))
        for item in (mat, *etc):
            upsert_drop(conn, mid, item, mat_name if item == mat else names[item])
        log.append(f"{name}: {mat_name} · {' · '.join(names[i] for i in etc)}")
    for group in (BOARDS, BOARDS_PREV):
        for board, mobs in group.items():
            for mid in mobs:
                if not conn.execute("SELECT 1 FROM mobs WHERE id=?", (mid,)).fetchone():
                    raise SystemExit(f"없는 몬스터 {mid}")
                upsert_drop(conn, mid, board, names[board])
            log.append(f"{names[board]}: {len(mobs)}종")
    for mid, (name, lv, exp) in CWK_MOBS.items():
        conn.execute("UPDATE mobs SET level=?, exp=COALESCE(?, exp), is_hidden=0 WHERE id=?", (lv, exp, mid))
    for iid, (_n, speed, _t) in SPEED.items():
        conn.execute("UPDATE items SET attack_speed=? WHERE id=?", (speed, iid))
    conn.executemany("UPDATE items SET is_hidden=0 WHERE id=?", [(i,) for i in published])
    conn.execute("INSERT OR IGNORE INTO maps (id, name, street_name, area, source_url, is_town) VALUES (802000100,'망각의 숲','일본','일본','https://maplestory.io/api/JMS/404/map/802000100',0)")
    conn.execute("INSERT OR IGNORE INTO npcs (id, name, map_id, map_name, icon_url, source_url) VALUES (9120025,'Asia',NULL,NULL,'https://maplestory.io/api/GMS/200/npc/9120025/icon','https://maplestory.io/api/SEA/198/npc/9120025')")
    conn.execute("UPDATE npcs SET map_id=250000000, map_name='무릉' WHERE id=2091008")
    return log


def patch_reference(d, conn, published):
    mobs, items = ref_records(d, "mobs"), ref_records(d, "items")
    by_mob, by_item = {m["id"]: m for m in mobs}, {i["id"]: i for i in items}

    def put(index, records, rid, **values):
        row = index.get(rid)
        if row is None:
            row = index[rid] = {"id": rid}
            records.append(row)
        row.update(values)

    for mid, (name, lv, hp, exp, mat, mat_name, _e) in SODA.items():
        put(by_mob, mobs, mid, name_kr=name, level=lv, hp=hp, source_url=EVENT)
        put(by_item, items, mat, name_kr=mat_name)
    for mid, (name, lv, _exp) in CWK_MOBS.items():
        hp = conn.execute("SELECT hp FROM mobs WHERE id=?", (mid,)).fetchone()[0]
        put(by_mob, mobs, mid, name_kr=name, level=lv, hp=hp, source_url=CWK)
    # 에델슈타인 8종: 기준 파일만 옛 원작 값이었다. DB(9/7 공지 레벨 · 실측 HP)에 맞춘다
    for mid in (1150000, 1150001, 1150002, 3150000, 7150000, 7150004, 8105000, 8105004, 8105005):
        if mid in by_mob:
            lv, hp = conn.execute("SELECT level, hp FROM mobs WHERE id=?", (mid,)).fetchone()
            by_mob[mid].update(level=lv, hp=hp)
    for iid, name in {**published, **CWK_ITEMS}.items():
        put(by_item, items, iid, name_kr=name, level=0, jobs="not")
    npcs = ref_records(d, "npcs")
    if not any(n["id"] == 2091008 for n in npcs):
        npcs.append({"id": 2091008, "name_kr": "진진", "source_url": PATCH})
    for kind in ("mobs", "items", "npcs"):
        node = d["entities"][kind] if "entities" in d else d
        if "total" in node:
            node["total"] = len(ref_records(d, kind))


def write(name, d, indent):
    path = DATA / name
    end = "\n" if path.read_text(encoding="utf-8").endswith("\n") else ""
    path.write_text(json.dumps(d, ensure_ascii=False, indent=indent) + end, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", default=str(DATA / "maple.db"))
    args = ap.parse_args()
    ref = load("mapleland_reference.json")
    conn = sqlite3.connect(args.db)
    names = {r["id"]: r["name_kr"] for r in ref_records(ref, "items")}
    published = publish_items(conn, set(names), {r["id"] for r in ref_records(ref, "mobs")})
    print("\n".join(patch_db(conn, published, names)))
    print(f"도감 공개 추가: 아이템 {len(published)}종 (카드 {sum(i // 10000 == 238 for i in published)}) · 크림슨우드 몬스터 {len(CWK_MOBS)}종 · 재료 {len(CWK_ITEMS)}종")
    if not args.apply:
        conn.rollback()
        print("dry-run: 변경 없음. --apply 로 적용합니다.")
        return

    patch_reference(ref, conn, published)
    write("mapleland_reference.json", ref, 2)
    for kind, indent in (("items", 1), ("mobs", 2), ("npcs", 2)):
        # 단독 파일은 한 종류만 담는다 → 같은 함수를 쓰도록 임시로 묶는다
        solo = load(f"mapleland_{kind}.json")
        full = {r["id"]: r for r in ref_records(ref, kind)}
        touched = (set(SODA) | set(CWK_MOBS) | set(range(1150000, 1150003)) | {3150000, 7150000, 7150004, 8105000, 8105004, 8105005}
                   if kind == "mobs" else {2091008} if kind == "npcs"
                   else set(published) | set(CWK_ITEMS) | {v[4] for v in SODA.values()})
        have = {r["id"]: r for r in solo[kind]}
        for rid in sorted(touched & set(full)):
            if rid in have:
                have[rid].update({k: v for k, v in full[rid].items() if k in have[rid] or k == "source_url"})
            else:
                solo[kind].append(dict(full[rid]))
        solo["total"] = len(solo[kind])
        write(f"mapleland_{kind}.json", solo, indent)

    ov = load("mapleland_overrides.json")
    for mid, (name, lv, hp, exp, *_r) in SODA.items():
        ov["mobs"][str(mid)] = {"level": lv, "hp": hp, "exp": exp, **UNKNOWN}
    for mid, (_n, lv, exp) in CWK_MOBS.items():
        ov["mobs"][str(mid)] = {"level": lv, **({"exp": exp} if exp else {})}
    for iid, (_n, speed, text) in SPEED.items():
        ov["items"][str(iid)] = {**ov["items"].get(str(iid), {}), "attack_speed": speed, "updated_at": "2026-12-23",
                                 "source_note": f"2026-12-18 공식 패치노트 — 공격속도 {text}: {PATCH}"}
    ov["renames"] = {
        "mob": {str(m): v[0] for m, v in SODA.items()} | {str(m): v[0] for m, v in CWK_MOBS.items()},
        "item": {str(v[4]): v[5] for v in SODA.values()},
    }
    ov["updated_at"] = "2026-12-23"
    write("mapleland_overrides.json", ov, 2)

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
