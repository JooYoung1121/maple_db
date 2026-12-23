#!/usr/bin/env python3
"""마스테리아(뉴 리프 시티 · 팬텀 포레스트 · 크림슨우드 산맥) 맵과 뉴 리프 시티 몬스터 도감 추가.

근거
  NLC   11/21 패치노트 https://maple.land/board/notices/xzf1wv88uas63q4s6thszgii — 뉴 리프 시티 맵 이름 19곳
        ([몬스터] 절은 공지 원문도 비어 있다)
  CWK   1/9 패치노트 https://maple.land/board/notices/ni0iwqua6h7urj76flpfvfpi — 팬텀 포레스트 · 크림슨우드 맵 이름
  MALL  9/4 패치노트 https://maple.land/board/notices/u59poew390cw27yfl21j5fdf — "NLC 몰이 개방됩니다"
  PLAY  메이플랜드 실플레이 글(뉴 리프 시티 몬스터 이름 · 레벨)
        https://peak.nexon.com/post/552 · https://peak.nexon.com/post/565 · https://peak.nexon.com/post/571
  맵 구조 · 출현 마릿수: maplestory.io GMS v92(원작 참고값). 메랜닷컴(itshim.dev)과 맵 6곳을 대조했다.

짝짓기: 원작 영문 이름의 뜻 · 원작 포털 연결 · 공지에 적힌 순서가 모두 맞는 것만 넣었다.
넣지 않은 것 · 미확정은 UNMATCHED 참고(실행하면 출력한다).

건드리는 것: maps · map_details · mob_spawns · mobs(is_hidden) · entity_names_en 과 data/*.json. 유저 테이블은 건드리지 않는다.
사용: .venv/bin/python scripts/patch_20261223_masteria.py [--apply] [--db 경로] [--cache 원작 맵 JSON 폴더]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data"
API = "https://maplestory.io/api/gms/92/map"
NLC = "https://maple.land/board/notices/xzf1wv88uas63q4s6thszgii"
CWK = "https://maple.land/board/notices/ni0iwqua6h7urj76flpfvfpi"
MALL = "https://maple.land/board/notices/u59poew390cw27yfl21j5fdf"
PLAY = "https://peak.nexon.com/post/552"
PLAY2 = "https://peak.nexon.com/post/571"
CITY, FOREST, MOUNTAIN = "뉴 리프 시티", "팬텀 포레스트", "크림슨우드 산맥"

# (지역, 공지) → {원작 맵 ID: 공지에 적힌 이름}
MAPS = {
    (CITY, NLC): {
        600010004: "지하철<NLC행>", 600010005: "객실<NLC행>", 600010001: "지하철<NLC역>",
        600010002: "지하철<커닝시티행>", 600010003: "객실<커닝시티행>", 600000000: "뉴 리프 시티",
        600020000: "로비", 600020100: "신의 방", 600020200: "영혼의 회랑", 600020300: "울프 스파이더의 굴",
        600020400: "불꽃의 방", 600020500: "얼음의 방", 600020600: "수수께끼의 방",
        600010100: "정글 개척지", 600010300: "정글 계곡", 600010200: "크라키안 정글 분지",
        600010400: "산비탈", 600010500: "낭떠러지", 600010600: "고원",
    },
    (CITY, MALL): {600000001: "NLC 몰"},
    (FOREST, CWK): {
        682000000: "헌티드하우스", 682000001: "버려진 땅", 610010000: "굽은 나무", 610010001: "저주받은 언덕",
        610010002: "늪지대", 610010003: "유령의 길", 610010004: "망자의 협곡", 610010005: "잊힌 길",
        610010010: "감춰진 악", 610010011: "퍼져나가는 악", 610010012: "깨어나는 악", 610010013: "되살아난 악",
        610010100: "뒤틀린 길1", 610010101: "뒤틀린 길2", 610010102: "뒤틀린 길3", 610010103: "뒤틀린 길4",
        610010104: "뒤틀린 길5", 610010200: "갈림길1", 610010201: "갈림길2", 610010202: "갈림길3",
    },
    (MOUNTAIN, CWK): {
        610020000: "영웅의 골짜기1", 610020001: "영웅의 골짜기2", 610020002: "산비탈 초입",
        610020010: "공포의 동굴", 610020011: "고통의 동굴", 610020012: "수치의 동굴", 610020013: "명예의 동굴",
        610020014: "불굴의 동굴", 610020015: "용기의 동굴", 610020003: "힘의 길", 610020004: "위험의 길",
        610020005: "산비탈 후반부", 610020006: "크림슨우드 성채", 610030000: "성채 안뜰", 610030010: "통달의 전당",
        610030011: "폭풍의 회랑", 610030012: "지옥불의 방", 610030013: "밤의 분노", 610030014: "스톰홀",
        610030015: "감시의 방", 610030020: "성소로통하는길",
    },
}
# ID: (이름, 레벨, 이름 근거, 검색용 다른 이름). 레벨은 원작 값이며 부머를 뺀 전부가 실플레이 글과 같다
MOBS = {
    9400538: ("스트리트 슬라임", 19, PLAY, ("길거리 슬라임",)),
    9400539: ("도시 버섯", 21, PLAY, ("도심가 버섯",)),
    9400540: ("킬라 비", 25, PLAY2, ("킬러 비",)),
    9400542: ("파이어 터스크", 36, PLAY2, ()),
    9400543: ("일렉트로펀트", 41, PLAY, ()),
    9400544: ("그리폰", 50, PLAY, ()),
    9400545: ("울프 스파이더", 80, NLC, ()),  # 공지의 맵 이름 '울프 스파이더의 굴'
    9400546: ("I.AM.ROBOT", 44, PLAY, ("아이엠로봇",)),
    9400547: ("부머", 27, PLAY, ()),
    9400548: ("마이티 메이플 이터", 30, PLAY, ()),
}
# 원작이 필드에 놓는 변신 · 중복 ID → 도감에 있는 대표 ID
SAME_MOB = {9400584: 9400583, 9400586: 9400585, 9400588: 9400587}
UNMATCHED = [
    "맵 '비명의 동굴'(1/9 공지): 원작 v83 · v92 · v95 · v111 · v200에 짝이 되는 맵이 없음",
    "맵 600010000 Urban Underground: 원작에는 있으나 공지에 이름이 없음",
    "부머 레벨: 원작 v62~v95는 27, 실플레이 글(peak 552)은 18 — 인게임 확인 필요, 지금은 27",
    "울프 스파이더 레벨 80: 원작 값, 실플레이 확인 없음",
]


def all_maps():
    return {mid: (region, name, url) for (region, url), rows in MAPS.items() for mid, name in rows.items()}


def fetch(ids, cache: Path | None, api: str = API):
    def one(mid):
        path = cache / f"{mid}.json" if cache else None
        if path and path.exists():
            return mid, json.loads(path.read_text(encoding="utf-8"))
        req = urllib.request.Request(f"{api}/{mid}", headers={"User-Agent": "MapleDataCollector/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        return mid, json.loads(raw)
    with ThreadPoolExecutor(4) as ex:
        return dict(ex.map(one, sorted(ids)))


def put_name(conn, kind, eid, name, source, url):
    conn.execute(
        """INSERT INTO entity_names_en (entity_type, entity_id, name_en, source, source_url) VALUES (?,?,?,?,?)
           ON CONFLICT(entity_type, entity_id, source) DO UPDATE SET name_en=excluded.name_en, source_url=excluded.source_url""",
        (kind, eid, name, source, url))


def patch_db(conn, raw, listed_mobs):
    from crawler.fetch_map_details import extract, extract_portals
    now = datetime.now(timezone.utc).isoformat()
    log = []
    for mid, (name, level, url, aliases) in MOBS.items():
        row = conn.execute("SELECT level FROM mobs WHERE id=?", (mid,)).fetchone()
        if not row or row[0] != level:
            raise SystemExit(f"몬스터 {mid} {name}: DB 레벨 {row} ≠ {level}")
        conn.execute("UPDATE mobs SET is_hidden=0 WHERE id=?", (mid,))
        for i, alias in enumerate(aliases):
            put_name(conn, "mob", mid, alias, f"catalog-alias-{i}", url)
    for mid, (region, name, url) in all_maps().items():
        if not conn.execute("UPDATE maps SET area='마스테리아' WHERE id=?", (mid,)).rowcount:
            raise SystemExit(f"없는 맵 {mid}")
        put_name(conn, "map", mid, name, "kms", url)
        d = extract(raw[mid])
        spawns = [[SAME_MOB.get(m, m), x, y] for m, x, y in json.loads(d["spawns_json"])]
        d.update(spawns_json=json.dumps(spawns, separators=(",", ":")), portals_json=extract_portals(raw[mid], mid), crawled_at=now)
        cols = ["map_id", *d]
        conn.execute(f"INSERT OR REPLACE INTO map_details ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", (mid, *d.values()))
        counts = Counter(s[0] for s in spawns)
        if unknown := set(counts) - listed_mobs:
            raise SystemExit(f"{name}: 도감에 없는 몬스터 {unknown}")
        conn.execute("DELETE FROM mob_spawns WHERE map_id=?", (mid,))
        conn.executemany("INSERT INTO mob_spawns (mob_id, map_id, map_name, spawn_count) VALUES (?,?,?,?)",
                         [(m, mid, name, c) for m, c in counts.items()])
        log.append(f"{region}: {name} ({mid}) ← {raw[mid].get('name', '').strip()} · 몬스터 {len(counts)}종 {sum(counts.values())}마리")
    return log


def merge(rows, new):
    have = {r["id"]: r for r in rows}
    for r in new:
        if r["id"] in have:
            have[r["id"]].update(r)
        else:
            rows.append(dict(r))


def write(name, d, indent=2):
    path = DATA / name
    end = "\n" if path.read_text(encoding="utf-8").endswith("\n") else ""
    path.write_text(json.dumps(d, ensure_ascii=False, indent=indent) + end, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", default=str(DATA / "maple.db"))
    ap.add_argument("--cache", type=Path)
    args = ap.parse_args()
    ref = json.loads((DATA / "mapleland_reference.json").read_text(encoding="utf-8"))
    conn = sqlite3.connect(args.db)
    listed = {r["id"] for r in ref["entities"]["mobs"]["records"]} | set(MOBS)
    print("\n".join(patch_db(conn, fetch(all_maps(), args.cache), listed)))
    print(f"맵 {len(all_maps())}곳 · 몬스터 {len(MOBS)}종\n넣지 않음 · 미확정:\n- " + "\n- ".join(UNMATCHED))
    if not args.apply:
        conn.rollback()
        print("dry-run: 변경 없음. --apply 로 적용합니다.")
        return

    new = {
        "maps": [{"id": i, "name_kr": f"{region}: {name}", "source_url": url} for i, (region, name, url) in all_maps().items()],
        "mobs": [{"id": i, "name_kr": v[0], "level": v[1], "hp": conn.execute("SELECT hp FROM mobs WHERE id=?", (i,)).fetchone()[0],
                  "source_url": v[2]} for i, v in MOBS.items()],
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
