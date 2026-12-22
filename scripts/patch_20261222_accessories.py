#!/usr/bin/env python3
"""2026-12-22 빠진 장신구 반영 — 장비 세팅 시뮬레이터 제보(페이스페인팅 · 허리띠 · 훈장 · 견장 · 반지).

items / item_source_stats / entity_names_en(추가) 와 화이트리스트 JSON 두 개, 오버라이드만 바꾼다. 유저 테이블은 건드리지 않는다.

근거(source)
  maplelog   로그지지 item_db_custom.js (메랜 전용 수기 파일, 2026-12-22 확인)
  mlsetting  유저 제작 메랜 세팅 시뮬레이터 v2 카탈로그 — 다른 출처가 원작 수치뿐일 때만. 공식 값이 아니라 유저 확인값이다.
  override   공식 공지로 확인한 값 (엔젤릭 블레스 3종 · 2026-08 무릉도장 공지)
노란색·빨간색 허리띠와 드래곤 마스터(100제) 훈장은 우리 DB 에 있었지만 is_hidden=1 이라 안 보였다.

일부러 넣지 않은 것: 월묘 견장 · 황금 송편 목걸이(추석 60일 기간제, 만료) / 메이플 펜던트 · 이올렛 벨트·견장 · 렉스의 이어링(메랜 출시 근거 없음)

사용: .venv/bin/python scripts/patch_20261222_accessories.py [--apply] [--db 경로]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DAY = "2026-12-22T00:00:00+09:00"
MAPLELOG = "https://maplelog.gg/#item/{id}"
MLSETTING = "https://github.com/kyhong222/mapleland-setting-v2/tree/main/src/data/catalog"
MUREUNG = "https://maple.land/board/notices/ze975xgn5g5p18nra6i1a6wf"
XMAS_ICON = "https://maplestory.io/api/KMS/384/item/1152085/icon"  # 게임 그림과 같은 견장(원작 1152085)
ALL4 = ("incSTR", "incDEX", "incINT", "incLUK")


def all4(n: int, **extra: int) -> dict[str, int]:
    return {**{k: n for k in ALL4}, **extra}


def icon(version: str, iid: int) -> str:
    return f"https://maplestory.io/api/{version}/item/{iid}/icon"


XMAS_DESC = "교환 불가 · 사용 기한 2027년 2월 1일 00:00"
# (id, 이름, 부위, 레벨, 옵션, 업횟, 출처, 아이콘, 설명)
ITEMS = [
    (1019901, "얼음결정 페이스페인팅", "Face Accessory", 90, all4(3, incMHP=30, incMMP=30), 3, "maplelog", icon("KMS/389", 1012328), None),
    (1152053, "크리스마스 견장 (STR)", "Shoulder Accessory", 0, {"incSTR": 5}, 4, "maplelog", XMAS_ICON, XMAS_DESC),
    (1152054, "크리스마스 견장 (DEX)", "Shoulder Accessory", 0, {"incDEX": 5}, 4, "maplelog", XMAS_ICON, XMAS_DESC),
    (1152055, "크리스마스 견장 (INT)", "Shoulder Accessory", 0, {"incINT": 5}, 4, "maplelog", XMAS_ICON, XMAS_DESC),
    (1159999, "크리스마스 견장 (LUK)", "Shoulder Accessory", 0, {"incLUK": 5}, 4, "maplelog", XMAS_ICON, XMAS_DESC),
    (1152057, "크리스마스 견장 (공격력)", "Shoulder Accessory", 0, {"incPAD": 1}, 4, "maplelog", XMAS_ICON, XMAS_DESC),
    (1152058, "크리스마스 견장 (마력)", "Shoulder Accessory", 0, {"incMAD": 1}, 4, "maplelog", XMAS_ICON, XMAS_DESC),
    (1112585, "엔젤릭 블레스", "Ring", 30, {"incPAD": 5, "incMAD": 10}, 0, "override", icon("GMS/200", 1112585), "무릉도장 랭킹 기간제 보상"),
    (1112586, "다크 엔젤릭 블레스", "Ring", 70, {"incPAD": 10, "incMAD": 20}, 0, "override", icon("GMS/200", 1112586), "무릉도장 랭킹 기간제 보상"),
    (1112663, "화이트 엔젤릭 블레스", "Ring", 90, {"incPAD": 15, "incMAD": 30}, 0, "override", icon("GMS/200", 1112663), "무릉도장 랭킹 기간제 보상"),
    (1112670, "메이플 링", "Ring", 10, all4(1), 0, "mlsetting", icon("KMS/384", 1112670), None),
    (1142386, "소공의 후계자", "Medal", 80, all4(3, incMHP=100, incMMP=100), 0, "mlsetting", icon("GMS/200", 1142386), "무릉도장 오픈 기념 훈장 (2026-08-07 ~ 09-11)"),
    (1022123, "돌고래의 물안경", "Eye Decoration", 0, all4(1, incMHP=50, incPDD=30, incMDD=30), 0, "mlsetting", icon("GMS/200", 1022123), None),
    # 행은 있었지만 화이트리스트에 없고, 수치가 비었거나 원작 값이던 것
    (1142166, "2026 루돌프의 훈장", "Medal", 13, all4(4, incMHP=25, incMMP=25), 0, "mlsetting", icon("GMS/200", 1142166), None),
    (1092040, "눈꽃 방패", "Shield", 30, all4(1, incPDD=12, incMDD=12), None, "mlsetting", icon("GMS/200", 1092040), None),
]
ITEMS += [  # 요구 레벨이 출처끼리 달라(메팁 60·100 / 원작·유저 시뮬 70·120) 유저 시뮬 값으로 정한다
    (1142068, "상급기사의 훈장", "Medal", 70, all4(1, incMHP=150, incMMP=150), 0, "mlsetting", icon("GMS/92", 1142068), None),
    (1142069, "기사단장의 훈장", "Medal", 120, all4(2, incMHP=200, incMMP=200), 0, "mlsetting", icon("GMS/92", 1142069), None),
]
# 행·수치·아이콘은 있는데 화이트리스트에 없어서 안 보이던 것 — 화이트리스트에만 더한다
PUBLISH = {  # id: (이름, 레벨, 착용 직업, 근거)
    1142002: ("퀘스트 스페셜리스트의 훈장", 0, None, "maplelog"),  # 2026-09-04 패치 추가
    1132010: ("황금돼지 허리띠", 0, None, "mlsetting"),
    1142009: ("투신의 훈장", 200, ["전사"], "mlsetting"),
    1142010: ("현자의 훈장", 200, ["마법사"], "mlsetting"),
    1142011: ("스나이퍼 로드의 훈장", 200, ["궁수"], "mlsetting"),
    1142012: ("레전더리 시프의 훈장", 200, ["도적"], "mlsetting"),
    1142065: ("노블레스의 훈장", 0, None, "mlsetting"),
    1142066: ("수련기사의 훈장", 10, None, "mlsetting"),
    1142067: ("정식기사의 훈장", 30, None, "mlsetting"),
    1142111: ("정상에 서본 자의 훈장", 20, None, "mlsetting"),
}
UNHIDE = {1132001: "노란색 허리띠", 1132003: "빨간색 허리띠", 1142157: "드래곤 마스터"}
ICON_FIX = {i: icon("GMS/200", i) for i in (1122075, 1122077)}  # icon_url 이 비어 있던 파이롭 펜던트


def patch_db(conn: sqlite3.Connection) -> list[str]:
    log = []
    for iid, name, sub, level, stats, tuc, source, icon_url, desc in ITEMS:
        category = "Armor" if sub == "Shield" else "Accessory"
        url = {"maplelog": MAPLELOG.format(id=iid), "mlsetting": MLSETTING, "override": MUREUNG}[source]
        stats_json = json.dumps(stats, ensure_ascii=False)
        old = conn.execute("SELECT name, level_req, stats FROM items WHERE id=?", (iid,)).fetchone()
        log.append(f"{'수정' if old else '추가'} {iid} {name}: {tuple(old) if old else '-'} -> Lv.{level} {stats_json}")
        if old:
            conn.execute(
                "UPDATE items SET level_req=?, stats=?, icon_url=?, upgrade_slots=COALESCE(?, upgrade_slots), is_hidden=0 WHERE id=?",
                (level, stats_json, icon_url, tuc, iid))
        else:
            conn.execute(
                "INSERT INTO items (id, name, category, subcategory, level_req, job_req, stats, description, icon_url, source_url, "
                "last_crawled_at, upgrade_slots, overall_category, is_hidden) VALUES (?,?,?,?,?,'',?,?,?,?,?,?,'Equip',0)",
                (iid, name, category, sub, level, stats_json, desc, icon_url, url, DAY, tuc))
        if source != "override":
            conn.execute(
                "INSERT OR REPLACE INTO item_source_stats (item_id, source, name_kr, level, jobs, req_job, req_json, stats_json, "
                "ranges_json, tuc, description, note, source_url, fetched_at) VALUES (?,?,?,?,'공용',0,?,?,'{}',?,?,?,?,?)",
                (iid, source, name, level, json.dumps({k: 0 for k in ("STR", "DEX", "INT", "LUK", "POP")}), stats_json, tuc, desc,
                 "유저 제작 시뮬레이터 등록값 — 공식 수치 아님" if source == "mlsetting" else "로그지지 수기 관리 파일(메랜 전용·실측 보충)", url, DAY))
        conn.execute(
            "INSERT INTO entity_names_en (entity_type, entity_id, name_en, source, source_url, last_crawled_at) "
            "VALUES ('item', ?, ?, 'mapleland-current', ?, ?) "
            "ON CONFLICT(entity_type, entity_id, source) DO UPDATE SET name_en=excluded.name_en, source_url=excluded.source_url",
            (iid, name, url, DAY))
    for iid, name in UNHIDE.items():
        n = conn.execute("UPDATE items SET is_hidden=0 WHERE id=? AND is_hidden=1", (iid,)).rowcount
        log.append(f"숨김 해제 {iid} {name}: {n}행")
    for iid, (name, *_rest) in PUBLISH.items():
        ok = conn.execute("SELECT 1 FROM items WHERE id=? AND COALESCE(is_hidden, 0)=0", (iid,)).fetchone()
        if not ok:
            raise SystemExit(f"{iid} {name}: items 행이 없거나 숨김 상태")
        log.append(f"공개 {iid} {name}")
    for iid, url in ICON_FIX.items():
        conn.execute("UPDATE items SET icon_url=? WHERE id=? AND icon_url IS NULL", (url, iid))
    return log


def whitelist_rows() -> list[dict]:
    rows = [{"id": i[0], "name_kr": i[1], "level": i[3], "jobs": None, "source": i[6]} for i in ITEMS]
    levels = {1132001: 35, 1132003: 60, 1142157: 100}
    rows += [{"id": i, "name_kr": n, "level": lv, "jobs": jobs, "source": src} for i, (n, lv, jobs, src) in PUBLISH.items()]
    return rows + [{"id": i, "name_kr": n, "level": levels[i], "jobs": None, "source": "maplelog"} for i, n in UNHIDE.items()]


def merge_records(records: list[dict]) -> int:
    by_id = {r["id"]: r for r in records}
    added = 0
    for row in whitelist_rows():
        if row["id"] in by_id:
            by_id[row["id"]]["name_kr"] = row["name_kr"]
        else:
            records.append(row)
            added += 1
    return added


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "maple.db")
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)
    conn.row_factory = sqlite3.Row
    print("\n".join(patch_db(conn)))
    if not args.apply:
        conn.rollback()
        conn.close()
        print("dry-run: 변경 없음. --apply 로 적용합니다.")
        return
    from crawler.db import rebuild_search_index
    rebuild_search_index(conn)
    conn.commit()
    conn.close()

    for path, indent in ((ROOT / "data/mapleland_reference.json", 2), (ROOT / "data/mapleland_items.json", 1)):
        raw = path.read_text(encoding="utf-8")
        d = json.loads(raw)
        node = d["entities"]["items"] if "entities" in d else d
        records = node["records"] if "records" in node else node["items"]
        added = merge_records(records)
        if "total" in node:
            node["total"] = len(records)
        path.write_text(json.dumps(d, ensure_ascii=False, indent=indent) + ("\n" if raw.endswith("\n") else ""), encoding="utf-8")
        print(f"{path.name}: {added}건 추가")

    path = ROOT / "data/mapleland_overrides.json"
    raw = path.read_text(encoding="utf-8")
    d = json.loads(raw)
    for iid, name, _sub, level, stats, _tuc, source, _icon, _desc in ITEMS:
        if source == "override":
            d["items"][str(iid)] = {
                "stats": stats, "level_req": level, "job_req": "", "upgrade_slots": 0, "updated_at": "2026-12-22",
                "source_note": f"공식 공지(무릉도장 랭킹 보상)의 공격력·마력 상승 수치: {MUREUNG} · 요구 레벨은 원작 값",
            }
    path.write_text(json.dumps(d, ensure_ascii=False, indent=2) + ("\n" if raw.endswith("\n") else ""), encoding="utf-8")
    print("적용 완료 (유저 테이블 변경 없음)")


if __name__ == "__main__":
    main()
