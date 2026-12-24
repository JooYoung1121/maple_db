#!/usr/bin/env python3
"""아란(2026-12-24 출시) 선반영 — 스킬 · 퀘스트 · 리엔 맵 · 몬스터 · NPC · 아이템 · 마스터리북.

근거
  NOTICE  12/22 메이플랜드 공지(12/24 점검, 신규 직업군 [아란]) https://maple.land/board/notices/h5bnj7g4kfik5r1vw6aqdgx6
  TEST    5/19 테스트 서버 공지("빅뱅 이전(2009년) … 기능을 토대로") https://maple.land/board/notices/zarq8pvdw1l304ktu78aqqt9
  KMS     2009-07-09 KMS 1.2.78 공지(스킬 · 장비 · 맵 · 몬스터 · 퀘스트 70종의 이름과 레벨)
          https://maplestory.nexon.com/News/Update/104
  수치    maplestory.io GMS v83(스킬 레벨표 · 퀘스트 조건과 보상) · GMS v92(맵 구조) — 원작 참고값
  마북    기분안기모띠(빅뱅 전 KMS) https://maplekibun.tistory.com/99 — 저장소 blog_posts 에 있던 사본을 사용

  PATCH   12/24 메이플랜드 패치노트(스킬 6종 조정) https://maple.land/board/notices/eprczvb2pqzqttbcvsujojpa → OFFICIAL

패치노트에 없는 값은 전부 원작 참고값이고, 공지 · 실측으로 고친다. 출시 후 반영은 scripts/patch_20261224_launch.py 가 한다.
건드리는 것: skills · sim_jobs · sim_skills · quests · maps(area) · map_details · mob_spawns · mobs(is_hidden) ·
items(is_hidden) · mob_drops(아란 책의 목록 출처) · entity_names_en 과 data/*.json. 유저 테이블은 건드리지 않는다.
사용: .venv/bin/python scripts/patch_20261223_aran.py [--apply] [--db 경로] [--cache 원작 맵 JSON 폴더]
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
from scripts.patch_20261223_masteria import fetch, merge, put_name, write  # noqa: E402

DATA = ROOT / "data"
RESEARCH = DATA / "research" / "aran"
NOTICE = "https://maple.land/board/notices/h5bnj7g4kfik5r1vw6aqdgx6"
KMS = "https://maplestory.nexon.com/News/Update/104"
KIBUN = "https://maplekibun.tistory.com/99"
SKILL_SRC = "https://maplestory.io/api/gms/83/job/{}/skillbook"
AREA = "리엔"

JOBS = [
    (2100, "아란(1차)", "Aran (1st)", 1, 0),
    (2110, "아란(2차)", "Aran (2nd)", 2, 2100),
    (2111, "아란(3차)", "Aran (3rd)", 3, 2110),
    (2112, "아란(4차)", "Aran (4th)", 4, 2111),
]
POLEARM = "폴암"
# ID: (이름, 종류, 설명, 효과 문구, 폴암 필요). 이름은 KMS 1.2.78 공지, 문구의 #값 은 GMS v83 레벨표
SKILLS = {
    21000000: ("콤보 어빌리티", "passive", "콤보가 10 쌓일 때마다 능력치가 오른다.",
               "콤보 10마다 능력치 상승 · 최대 #x단계(원작 데이터 해석) · 오르는 양은 실측 필요", True),
    21000002: ("더블 스윙", "active", "공격 키를 두 번 눌러 연속으로 휘두른다.", "MP #mpCon 소비 · 데미지 #damage% · 최대 #mobCount마리", True),
    21001001: ("컴뱃 스텝", "active", "방향키를 같은 쪽으로 두 번 눌러 짧은 거리를 빠르게 이동한다.", "MP #mpCon 소비 · 돌진 거리 원본 값 #x", False),
    21001003: ("폴암 부스터", "active", "HP와 MP를 써서 폴암 공격 속도를 올린다.", "HP #hpCon · MP #mpCon 소비 · #time초 지속", True),
    21100000: ("폴암 마스터리", "passive", "폴암 숙련도와 명중률이 오른다.", "폴암 숙련도 #masteryPct% · 명중률 +#x", True),
    21100001: ("트리플 스윙", "active", "공격 키를 세 번 눌러 3연속으로 휘두른다. 수치는 세 번째 타격 기준이다.", "MP #mpCon 소비 · 데미지 #damage% · 최대 #mobCount마리", True),
    21100002: ("파이널 차지", "active", "트리플 스윙 직후에만 쓸 수 있다. 적을 앞으로 밀어낸다.\n조작: 트리플 스윙 후 앞 방향키 + 공격", "MP #mpCon 소비 · 데미지 #damage% · 최대 #mobCount마리", True),
    21100004: ("콤보 스매쉬", "active", "콤보 30 이상일 때 콤보를 써서 앞쪽 적에게 큰 피해를 준다.\n조작: ↓ + 앞 방향키 + 공격", "콤보 30 필요 · 데미지 #damage% · 최대 #mobCount마리", True),
    21100005: ("콤보 드레인", "active", "콤보 30 이상일 때 쓰는 버프. 준 피해의 일부를 HP로 회복한다.\n조작: ↓ + ↓ + 공격", "콤보 30 필요 · #time초 동안 준 피해의 #x% 회복 · 한 번에 최대 체력의 #cap%까지", True),
    21101003: ("바디 프레셔", "active", "일정 시간 몸에 닿은 적에게 피해를 주고 확률로 행동 불능으로 만든다.", "MP #mpCon 소비 · #time초 동안 접촉 데미지 #damage% · 행동 불능 확률 #prop%", False),
    21110000: ("콤보 크리티컬", "passive", "콤보가 10 쌓일 때마다 크리티컬 확률과 크리티컬 데미지가 오른다.",
               "콤보 10마다 크리티컬 확률 +#y% · 크리티컬 데미지 +#damage%#src · 최대 #x단계(원작 데이터 해석)", False),
    21110002: ("풀 스윙", "passive", "더블 스윙과 트리플 스윙이 강해진다.\n원작에서는 Lv.70 퀘스트 '나인하트의 감사'를 끝내야 배울 수 있다.",
               "더블 스윙 #doubleDamage%×2 (MP #doubleMp) · 트리플 스윙 #damage% (MP #mpCon) · 최대 #mobCount마리", False),
    21110003: ("파이널 토스", "active", "트리플 스윙 직후에만 쓸 수 있다. 적을 공중으로 띄운다.\n조작: 트리플 스윙 후 ↑ + 공격", "MP #mpCon 소비 · 데미지 #damage%#src · 최대 #mobCount마리", True),
    21110004: ("콤보 펜릴", "active", "콤보 100 이상일 때 늑대의 기운을 앞으로 쏜다.\n조작: ↓ + 앞 방향키 + 공격", "콤보 100 필요 · 데미지 #damage%×#attackCount · 최대 #mobCount마리", True),
    21110006: ("롤링 스핀", "active", "회전하며 양옆의 적을 날려 보낸다.\n조작: ↑ + ↑ + 공격", "MP #mpCon 소비 · 데미지 #damage% · 최대 #mobCount마리 · 기절 확률 #prop%(원작 데이터 해석)", True),
    21111001: ("스마트 넉백", "active", "일정 시간 더 적은 피해로도 적을 밀어낸다.", "MP #mpCon 소비 · #time초 동안 넉백에 필요한 피해가 평소의 #x%(원작 데이터 해석)", False),
    21111005: ("스노우 차지", "active", "일정 시간 폴암에 얼음 속성을 더한다. 맞은 적은 느려진다.", "MP #mpCon 소비 · #time초 지속 · 데미지 #damage% · 적 이동속도 #x", True),
    21120001: ("하이 마스터리", "passive", "폴암 숙련도와 공격력이 더 오른다.", "폴암 숙련도 #masteryPct%(원작 데이터 해석) · 공격력 +#x", True),
    21120002: ("오버 스윙", "passive", "더블 스윙과 트리플 스윙을 최고 단계로 강화한다.",
               "더블 스윙 #doubleDamage%×2 (MP #doubleMp) · 트리플 스윙 #damage%×#attackCount (MP #mpCon) · 최대 #mobCount마리", False),
    21120004: ("하이 디펜스", "passive", "받는 피해가 항상 줄어든다.", "받는 피해 #reduce% 감소#src", False),
    21120005: ("파이널 블로우", "active", "트리플 스윙 직후에만 쓸 수 있다. 폴암을 크게 휘둘러 강한 피해를 준다.\n조작: 트리플 스윙 후 ↓ + 공격", "MP #mpCon 소비 · 데미지 #damage% · 최대 #mobCount마리", True),
    21120006: ("콤보 템페스트", "active", "콤보 200 이상일 때 넓은 범위에 얼음을 일으킨다. 일반 몬스터는 빙결, 보스에게는 큰 피해를 준다.\n조작: ↓ + 앞 방향키 + 공격", "콤보 200 필요 · #time초 빙결 · 보스 데미지 #damage%×#attackCount · 최대 #mobCount마리", True),
    21120007: ("콤보 배리어", "active", "콤보 200 이상일 때 쓰는 파티 버프. 받는 피해를 줄인다.\n조작: ↓ + ↓ + 공격", "콤보 200 필요 · #time초 동안 파티가 받는 피해 #reduce% 감소#src", True),
    21121000: ("메이플 용사", "active", "일정 시간 파티원의 모든 능력치를 올린다.", "MP #mpCon 소비 · #time초 동안 모든 능력치 +#x%", False),
    21121003: ("프리즈 스탠딩", "active", "일정 시간 적의 공격에 밀려나지 않는다.", "MP #mpCon 소비 · #time초 동안 #prop% 확률로 밀려나지 않음#src", False),
    21121008: ("용사의 의지", "active", "상태 이상에서 벗어난다.", "MP #mpCon 소비 · 재사용 대기 #cooltime초", False),
}
# 강화 스윙의 실제 수치는 숨은 스킬 행에 있다: 스킬 → (더블 행, 트리플 행)
SWING = {21110002: (21110007, 21110008), 21120002: (21120009, 21120010)}

# 12/24 패치노트가 공개한 조정: 스킬 → (마스터 레벨의 값, 변경 내용). 중간 레벨은 공개되지 않아 원작 값을 두고 #src 로 표시한다
# 패치노트의 '변경 전' 값은 원작 GMS v83과 같다(콤보 드레인의 회복 상한 10%만 원자료에 없어 대조하지 못함)
PATCH = "https://maple.land/board/notices/eprczvb2pqzqttbcvsujojpa"
ADJUSTED = "[메이플랜드 12/24 조정]"
OFFICIAL = {
    21100005: ({}, "한 번에 회복하는 최대량: 전체 체력의 10% → 5%"),  # 레벨 구분 없이 공개 → 모든 레벨에 cap
    21110000: ({"y": "5", "damage": "7"}, "Lv.20 · 콤보 10마다 크리티컬 확률 6% → 5%, 크리티컬 데미지 10% → 7%"),
    21110003: ({"damage": "160"}, "Lv.30 · 띄울 때 데미지 110% → 160%"),
    21121003: ({"prop": "95"}, "Lv.30 · 스탠스 확률 90% → 95%"),
    21120004: ({"reduce": "20"}, "Lv.30 · 피해 감소 15% → 20%"),
    21120007: ({"reduce": "10"}, "Lv.30 · 파티 피해 흡수 20% → 10%"),
}

# ID: (지역, 이름)
RIEN, TUTORIAL = "리엔", "아란 튜토리얼"
MAPS = {
    **{i: (RIEN, n) for i, n in {
        140000000: "리엔", 140000001: "리린의 집", 140010000: "리엔 서쪽 필드", 140010100: "리엔 수련장 입구",
        140010110: "달인의 전각", 140010200: "얼음 벌판", 140010210: "늑대의 벌판",
        140020000: "눈 덮인 벌판1", 140020100: "눈 덮인 벌판2", 140020110: "푸니의 벌판", 140020200: "눈 덮인 벌판3",
        140020300: "펭귄 항구", 140030000: "거울 동굴", 140090000: "얼음 동굴",
        140090100: "차가운 숲1", 140090200: "차가운 숲2", 140090300: "차가운 숲3", 140090400: "차가운 숲4", 140090500: "차가운 숲5",
        914010000: "수련장1", 914010100: "수련장2", 914010200: "수련장3", 914020000: "마하와의 대련", 914030000: "늑대의 시험",
    }.items()},
    **{i: (TUTORIAL, n) for i, n in {
        914000000: "부상병의 막사", 914000100: "피난 준비 중", 914000200: "타오르는 숲1", 914000210: "타오르는 숲2",
        914000220: "타오르는 숲3", 914000300: "막다른 숲", 914000500: "피난 준비 완료",
    }.items()},
}
# ID: (이름, 레벨)
MOBS = {
    9001012: ("흉터곰", 35), 9001013: ("도둑까마귀", 80), 9001014: ("폭주한 마하", 140), 9300274: ("시니컬한 주황버섯", 8),
    9300341: ("수련용 슬라임", 6), 9300342: ("수련용 주황버섯", 8), 9300343: ("수련용 돼지", 7),
    9300344: ("인형사", 28), 9300345: ("인형사", 31), 9300346: ("인형사", 37), 9300347: ("거대 네펜데스", 45), 9300348: ("거인", 45),
    9300350: ("무공의 분신", 54), 9300351: ("그림자 무사", 54), 9300354: ("부하 늑대", 150), 9300355: ("변신술사", 63),
    9300383: ("튜토리얼 무루", 1),
}
EXTRA_NPCS = {1200000: "푸슬라", 1200001: "푸노운", 1200002: "푸리푸리", 1200003: "푸로", 1202000: "리린", 1202009: "파수꾼 늑대",
              1202010: "푸딘", 1209001: "피난민", 1209003: "피난민 세 명"}
GEAR = {1442077: "연습용 폴암", 1442080: "스틸 폴암", 1442081: "트루의 미스릴 폴암", 1042167: "수수한 무사 상의", 1062115: "수수한 무사 하의",
        1112405: "리린의 반지", 1142129: "깨어난 아란", 1142130: "기억속의 아란", 1142131: "시련속의 아란", 1142132: "희망속의 아란",
        1142133: "영웅 아란", 1142134: "콤보 매니아의 훈장", 1142135: "콤보의 달인의 훈장", 1142136: "콤보왕의 훈장",
        1902015: "류호", 1902016: "류호", 1902017: "류호", 1902018: "류호", 1912011: "늑대 안장"}
SKILL_BOOKS = {2280013: "[스킬북] 파이널 블로우", 2280014: "[스킬북] 하이 디펜스", 2280015: "[스킬북] 콤보 템페스트", 2280016: "[스킬북] 콤보 배리어"}
# 로그지지가 고대 얼음 가루(아이스 데몬 습득 아이템)에 '[스킬북] 돌진' 이름을 붙여 두었다. 돌진은 2280012 다
BOOK_FIX = {2280011: "고대 얼음 가루", 2280012: "[스킬북] 돌진"}
BLUE_TURTLE, PAPULATUS, HORNTAIL, ZAKUM = 8140700, 8500002, 8810018, 8800002
# 빅뱅 전 KMS 자료의 드롭처. 전부 메팁 드롭 행과 겹친다 → '미확인' 표시를 떼고, 여기 없는 행은 미확인으로 남긴다
BOOK_DROPS = {
    2290126: (BLUE_TURTLE, PAPULATUS), 2290127: (8150300, 8220004), 2290128: (8150302, 8180001), 2290129: (8200001, PAPULATUS),
    2290130: (8190004, 8180000), 2290131: (8200002, 8220005), 2290132: (8140600, 8510000), 2290133: (8200008, HORNTAIL),
    2290134: (8200004, 8220004), 2290135: (8150200, 8220006), 2290136: (8200007, 8220005), 2290137: (8200011, HORNTAIL),
    2290138: (8200006, 8220006), 2290139: (8200012, HORNTAIL),
    **{i: (ZAKUM,) for i in SKILL_BOOKS},
}
CHAINS = [(range(21000, 21019), "아이를 구해주세요1"), (range(21100, 21501), "다섯 명의 영웅"),
          (range(21600, 21619), "푸니의 부탁"), (range(21700, 21759), "새로운 시작"), (range(21766, 21768), "수상한 존")]
UNMATCHED = [
    "리엔 서고(140000002): KMS 공지에 이름만 있고 원작 맵 자료를 받지 못함",
    "퀘스트 정보원의 일 · 인형사의 초대 · 인형사를 퇴치하라!: 이름 · 시작 NPC · 레벨만 확인, 조건과 보상 미확인",
    "콤보 어빌리티 상승폭 · 파이널 토스 추가 수치 · 스노우 차지 나머지 값: 원본 숫자의 뜻을 확인하지 못함",
]


def load(name):
    return json.loads((RESEARCH / name).read_text(encoding="utf-8"))


def build_skills():
    raw = {r["id"]: r for r in load("skills_gms83.json")}
    out = []
    for sid, (name, kind, desc, tpl, weapon) in SKILLS.items():
        levels = [dict(x) for x in raw[sid]["levels"]]
        for i, lv in enumerate(levels):
            if sid in SWING:
                double, triple = (raw[x]["levels"][i] for x in SWING[sid])
                lv.update({k: v for k, v in triple.items() if k != "hs"})
                lv.update(doubleDamage=double["damage"], doubleMp=double["mpCon"])
            if "mastery" in lv:  # 60% = 10×5+10. 기존 직업 마스터리와 같은 환산
                lv["masteryPct"] = str(int(lv["mastery"]) * 5 + 10)
            if sid in (21120004, 21120007):  # 995 → 0.5% 감소
                lv["reduce"] = f"{(1000 - int(lv['x'])) / 10:g}"
            if sid == 21100005:
                lv["cap"] = "5"
            elif sid in OFFICIAL:
                top = i == len(levels) - 1
                lv.update(OFFICIAL[sid][0] if top else {}, src="" if top else f"(원작 값 · 메랜은 Lv.{len(levels)}만 공개)")
        out.append({"id": sid, "job_id": raw[sid]["job_id"], "name": name, "kind": kind, "description": desc, "template": tpl,
                    "master": len(levels), "weapons": [POLEARM] if weapon else [], "required": raw[sid]["required"], "levels": levels})
    return out


def render(tpl, props):
    for k in sorted((k for k in props if k != "hs"), key=len, reverse=True):
        tpl = tpl.replace(f"#{k}", str(props[k]))
    return tpl


def patch_skills(conn):
    conn.execute("DELETE FROM sim_skills WHERE job_id IN (2100,2110,2111,2112)")
    conn.execute("DELETE FROM sim_jobs WHERE faction='aran'")
    jobs = [[i, ko, en, "아란", "aran", branch, parent] for i, ko, en, branch, parent in JOBS]
    conn.executemany("INSERT INTO sim_jobs VALUES (?,?,?,?,?,?,?)", jobs)
    rows = []
    for s in build_skills():
        dump = lambda v: json.dumps(v, ensure_ascii=False)  # noqa: E731
        rows.append([s["id"], s["job_id"], s["name"], s["description"], s["template"], s["master"], dump(s["weapons"]),
                     dump(s["required"]), dump(s["levels"]), f"/skill-icons/{s['id']}.png", SKILL_SRC.format(s["job_id"])])
        effects = [{"level": i, "effect": render(s["template"], lv)} for i, lv in enumerate(s["levels"], 1)]
        if any("#" in e["effect"] for e in effects):
            raise SystemExit(f"{s['name']}: 치환되지 않은 값이 있음")
        conn.execute(
            """INSERT INTO skills (job_class, job_branch, skill_name, master_level, skill_type, description, level_data, source_post_url)
               VALUES ('아란',?,?,?,?,?,?,?) ON CONFLICT(job_class, skill_name) DO UPDATE SET job_branch=excluded.job_branch,
               master_level=excluded.master_level, skill_type=excluded.skill_type, description=excluded.description,
               level_data=excluded.level_data, source_post_url=excluded.source_post_url""",
            (f"{s['job_id'] % 10 + 2 if s['job_id'] > 2100 else 1}차", s["name"], s["master"], s["kind"],
             s["description"] + "\n(원작 GMS v83 참고값)" + (f"\n{ADJUSTED}{s['description']}\n{OFFICIAL[s['id']][1]}" if s["id"] in OFFICIAL else ""), dump(effects), rows[-1][-1]))
    conn.executemany(f"INSERT INTO sim_skills VALUES ({','.join('?' * 11)})", rows)
    return jobs, rows


QUEST_TAG = "[아란 · 원작 기준]"
QUEST_TIP = "12/24 패치노트에 퀘스트별 조건과 보상은 나오지 않았습니다. 게임과 다를 수 있습니다."


def quest_rows():
    names = {q["id"]: q["name"] for q in load("quests.json")}
    for q in load("quests.json"):
        chain = next(parent for ids, parent in CHAINS if q["id"] in ids)
        if q["detail"]:
            start, end = q["start_npc"][1], q["end_npc"][1]
            cond = [f"{n} {c}마리 처치" for _, n, c in q["mobs"]] + [f"{n} {c}개 모으기" for _, n, c in q["items"]]
            if q["meso"] < 0:
                cond.append(f"{-q['meso']:,}메소 지불")
            cond = cond or [f"{end}에게 말 걸기" if end != start else f"{start}의 안내에 따라 진행"]
            note = "이름 · 레벨은 KMS 1.2.78 공지, 조건 · 보상은 GMS v83 원작 참고값입니다."
        else:
            start, end, cond = q["official_line"].split(",")[0].replace("???", "정체 모를 인물"), None, ["조건 · 보상 확인 필요"]
            note = "이름 · 시작 NPC · 레벨만 KMS 1.2.78 공지에서 확인했습니다."
        if q["prereq"] if q["detail"] else False:
            cond.insert(0, "선행: " + " · ".join(names[p] for p in q["prereq"] if p in names))
        extra = "풀 스윙을 배울 수 있게 됨" if q["id"] == 21758 else "류호 타기 스킬" if q["id"] == 21604 else "영웅의 메아리" if q["id"] == 21500 else None
        yield {
            "name": q["name"], "level_req": q["level"], "area": AREA, "start_location": start,
            "quest_conditions": json.dumps(cond, ensure_ascii=False), "exp_reward": q.get("exp", 0), "meso_reward": max(q.get("meso", 0), 0),
            "item_reward": " · ".join(f"{n} {c}개" for _, n, c in q.get("rewards", [])) or None, "extra_reward": extra,
            "note": f"{QUEST_TAG} {note}", "tip": QUEST_TIP,
            "difficulty": "필수" if 21100 <= q["id"] <= 21500 else None, "is_chain": int(q["name"] != chain),
            "chain_parent": chain if q["name"] != chain else None, "quest_type": "직업", "is_mapleland": 0, "category": "아란",
            "start_level": q["level"],
        }


def patch_quests(conn):
    conn.execute("DELETE FROM quests WHERE category='아란' AND is_mapleland=0")
    rows = list(quest_rows())
    for r in rows:
        conn.execute(f"INSERT INTO quests ({','.join(r)}) VALUES ({','.join(':' + k for k in r)})", r)
    return len(rows)


def reference_rows(conn, ref):
    """화이트리스트에 더할 NPC · 아이템. 퀘스트에 나오는 것만 뽑고 이미 있는 것은 뺀다."""
    have = {k: {r["id"] for r in ref["entities"][k]["records"] if "id" in r} for k in ("npcs", "items")}
    npcs, items = dict(EXTRA_NPCS), {**GEAR, **SKILL_BOOKS}
    for q in load("quests.json"):
        for npc in (q.get("start_npc"), q.get("end_npc")):
            if npc:
                npcs.setdefault(*npc)
        for iid, name, _ in [*q.get("items", []), *q.get("rewards", []), *q.get("start_items", [])]:
            items.setdefault(iid, name)
    shown = lambda t, i: conn.execute(f"SELECT 1 FROM {t} WHERE id=?", (i,)).fetchone()  # noqa: E731
    hidden = {r[0] for r in conn.execute("SELECT id FROM items WHERE is_hidden=1")} - set(GEAR)
    npcs = {i: n for i, n in npcs.items() if i not in have["npcs"] and shown("npcs", i)}
    items = {i: n for i, n in items.items() if i not in have["items"] and i not in hidden and shown("items", i)}
    return npcs, items


def patch_world(conn, raw, listed_mobs, listed_npcs):
    from crawler.fetch_map_details import extract, extract_portals
    now = datetime.now(timezone.utc).isoformat()
    for mid, (name, level) in MOBS.items():
        row = conn.execute("SELECT level FROM mobs WHERE id=?", (mid,)).fetchone()
        if not row or row[0] != level:
            raise SystemExit(f"몬스터 {mid} {name}: DB 레벨 {row} ≠ {level}")
        conn.execute("UPDATE mobs SET is_hidden=0 WHERE id=?", (mid,))
    log = []
    for mid, (region, name) in MAPS.items():
        if not conn.execute("UPDATE maps SET area=? WHERE id=?", (AREA, mid)).rowcount:
            raise SystemExit(f"없는 맵 {mid}")
        put_name(conn, "map", mid, name, "kms", KMS)
        d = extract(raw[mid])
        # 원작 캡처에 섞인 이벤트 · 유저 조각상 NPC와 연출용 몬스터는 뺀다
        spawns = [s for s in json.loads(d["spawns_json"]) if s[0] in listed_mobs]
        npcs = [n for n in json.loads(d["npcs_json"]) if n[0] in listed_npcs]
        d.update(spawns_json=json.dumps(spawns, separators=(",", ":")), npcs_json=json.dumps(npcs, separators=(",", ":")),
                 portals_json=extract_portals(raw[mid], mid), crawled_at=now)
        cols = ["map_id", *d]
        conn.execute(f"INSERT OR REPLACE INTO map_details ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", (mid, *d.values()))
        counts = Counter(s[0] for s in spawns)
        conn.execute("DELETE FROM mob_spawns WHERE map_id=?", (mid,))
        conn.executemany("INSERT INTO mob_spawns (mob_id, map_id, map_name, spawn_count) VALUES (?,?,?,?)",
                         [(m, mid, name, c) for m, c in counts.items()])
        log.append(f"맵 {region}: {name} ({mid}) · 몬스터 {dict(counts)} · NPC {len(npcs)}")
    return log


def patch_books(conn):
    for iid, mobs in BOOK_DROPS.items():
        for mob in mobs:
            if not conn.execute("UPDATE mob_drops SET list_source=NULL WHERE item_id=? AND mob_id=? AND COALESCE(list_source,'matip')='matip'",
                                (iid, mob)).rowcount:
                raise SystemExit(f"드롭 행 없음: {iid} ← {mob}")
        name = conn.execute("SELECT name_en FROM entity_names_en WHERE entity_type='item' AND entity_id=? AND source='kms'", (iid,)).fetchone()[0]
        conn.execute("UPDATE mob_drops SET item_name=? WHERE item_id=?", (name, iid))
    return sum(map(len, BOOK_DROPS.values()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--db", default=str(DATA / "maple.db"))
    ap.add_argument("--cache", type=Path)
    args = ap.parse_args()
    ref = json.loads((DATA / "mapleland_reference.json").read_text(encoding="utf-8"))
    conn = sqlite3.connect(args.db)
    npcs, items = reference_rows(conn, ref)
    listed = {k: {r["id"] for r in ref["entities"][k]["records"]} for k in ("mobs", "npcs")}
    log = patch_world(conn, fetch(MAPS, args.cache), listed["mobs"] | set(MOBS), listed["npcs"] | set(npcs))
    jobs, skills = patch_skills(conn)
    quests = patch_quests(conn)
    books = patch_books(conn)
    conn.executemany("UPDATE items SET is_hidden=0 WHERE id=?", [(i,) for i in GEAR])
    print("\n".join(log))
    print(f"스킬 {len(skills)}종 · 퀘스트 {quests}종 · 맵 {len(MAPS)}곳 · 몬스터 {len(MOBS)}종 · NPC {len(npcs)}명 · 아이템 {len(items)}종 · "
          f"책 드롭 확인 {books}건\n미확정:\n- " + "\n- ".join(UNMATCHED))
    if not args.apply:
        conn.rollback()
        print("dry-run: 변경 없음. --apply 로 적용합니다.")
        return

    cur = lambda sql, i: conn.execute(sql, (i,)).fetchone()[0]  # noqa: E731
    new = {
        "maps": [{"id": i, "name_kr": f"{region}: {name}", "source_url": KMS} for i, (region, name) in MAPS.items()],
        "mobs": [{"id": i, "name_kr": n, "level": lv, "hp": cur("SELECT hp FROM mobs WHERE id=?", i), "source_url": KMS} for i, (n, lv) in MOBS.items()],
        "npcs": [{"id": i, "name_kr": n, "source_url": KMS} for i, n in npcs.items()],
        "items": [{"id": i, "name_kr": n, "level": cur("SELECT level_req FROM items WHERE id=?", i) or 0,
                   "jobs": "전사" if i // 10000 == 144 else "공용", "source_url": KMS} for i, n in items.items()]
        + [{"id": i, "name_kr": n, "level": 0, "jobs": "공용"} for i, n in BOOK_FIX.items()],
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
    # 라이브의 mobs 는 is_hidden 이 시드로 덮이지 않는다 → 서버 시작 때 이 목록으로 숨김을 푼다
    ov["visible_mobs"] = sorted(set(ov.get("visible_mobs", [])) | set(MOBS))
    write("mapleland_overrides.json", ov)

    write_bundle(jobs, skills)

    from crawler.db import apply_mapleland_overrides, apply_mapleland_reference_names, rebuild_search_index
    conn.commit()
    apply_mapleland_overrides(conn)
    apply_mapleland_reference_names(conn)
    rebuild_search_index(conn)
    conn.commit()
    conn.close()
    print("적용 완료 (유저 테이블 변경 없음)")


def write_bundle(jobs, skills):
    bundle_path = DATA / "skill_sim_data.json"
    raw_bundle = bundle_path.read_text(encoding="utf-8")
    bundle = json.loads(raw_bundle)
    bundle["jobs"] = [j for j in bundle["jobs"] if j[4] != "aran"] + jobs
    bundle["skills"] = [s for s in bundle["skills"] if s[1] not in {j[0] for j in jobs}] + skills
    indent = 2 if raw_bundle.startswith("{\n  ") else 1 if raw_bundle.startswith("{\n ") else None
    bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=indent) + ("\n" if raw_bundle.endswith("\n") else ""), encoding="utf-8")


if __name__ == "__main__":
    main()
