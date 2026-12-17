"""2026 크리스마스 이벤트 「행복한 마을의 크리스마스」 이벤트 정리(event_guides) 등록.

출처
- 이벤트 공지: https://maple.land/board/events/o2n8rme35zch7jvkc26dv3qn (2026-12-10)
- 패치노트:   https://maple.land/board/notices/s44tubzjubo9a9hycv98hk5y (2026-12-10)
- 난동군 공략 영상: https://www.youtube.com/watch?v=ppCxmdNxb4k (12/10, 퀘스트별 재료·사냥 위치·스노우보드 드롭처)
- 유저 정리 이미지(사용자 제공, "12.10 공지 및 실제 아이템 사진 기준"): 장비 수치, 토르의 뿔 캐시샵 구매, 축복·경쿠 중첩 불가
- 12/11 보강 — 커뮤니티 재료 정리 2건(서로 독립, 수치 일치):
  디시 https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4141112 (12/10 23:15, 퀘스트별 표)
  아카 https://arca.live/b/mapleland/191767401 (12/10 06:46, 재료 합계표)
  → 겨울 쉼터 돌조각 40/50, 페페 재료(특제 소다 캔·특제 제로 소다 캔), 큐브 이름(소다 문양·소다병)
- 12/14 보강 — 올해 스노우보드 추가 드롭처 제보(note에만, 제보 표기):
  아카 https://arca.live/b/mapleland/191866929 (12/11 작성, 12/14 수정, 댓글 포함)
- 12/15 보강 — 메랜 세팅 시뮬레이터 개발자가 주로 인게임 툴팁을 보고 넣은 수치(note에만, 제보 표기):
  https://github.com/kyhong222/mapleland-setting-v2/pull/198 · https://github.com/kyhong222/mapleland-setting-v2/pull/199 (12/10)
  → 슈퍼 스노우보드 능력치, 소다 알약 방어력·단계, 견장 혼줌 0~2
- 12/16 보강 — 첫 주말(12/12 토 · 12/13 일) 21시 이벤트 참여 글: 게임 배정, 승패 보상
  디시 https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4146719 · 4146754 (일요일 눈덩이) · 4145059 (토요일) · 4145034 · 4146730 (진 팀 보상) · 4146095 (이긴 팀 보상)
- 12/16 2차 보강 — 아카라이브 글(본문·댓글 텍스트만 확인, 첨부 이미지는 미확인)
  소다 알약 레벨 구간·수치: https://arca.live/b/mapleland/191958183 · https://arca.live/b/mapleland/191763438 · https://arca.live/b/mapleland/191795887
  이긴 팀 보상: https://arca.live/b/mapleland/192003942 · https://arca.live/b/mapleland/192023412 (12/12 토)
  실버 보드 스타픽시: https://arca.live/b/mapleland/192395972 (12/16) · 몬스터북 주장: 디시 no=4150130 · 4150766
  슈퍼 스노우보드 업그레이드 0회(12/10 글): https://arca.live/b/mapleland/191769078 · 이동속도 +20: https://arca.live/b/mapleland/192330575
  견장 혼줌 +2 빈도 체감: 디시 no=4151262 · https://arca.live/b/mapleland/192356706
- 12/17 정정 — 보드 드랍처 글 본문의 '이시가루'는 같은 글 12/12 댓글의 '아시가루'(Lv.30, data/mapleland_reference.json id 9400404)로 판단
  https://arca.live/b/mapleland/191866929 (댓글 텍스트만 확인, 제보)

공지 > 영상(게임 화면) > 유저 정리 순으로 쓴다. 영상 자막과 게임 화면이 다른 값은 note에 둘 다 적는다.
실측이 더 나오면 이 파일의 표를 고치고 다시 --apply 한다(같은 slug는 PUT으로 덮어씀).

사용법
  python3 scripts/event_20261210_christmas.py            # 미리보기(JSON 출력만)
  python3 scripts/event_20261210_christmas.py --apply    # 백업(GET) 후 POST, 이미 있으면 PUT

--apply 는 환경변수 GAME_ADMIN_PASSWORD 또는 저장소 루트 .env 의 같은 키를 쓴다.
API 주소는 EVENTS_API_BASE(기본 https://memorymapledb.up.railway.app).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_BASE = os.environ.get("EVENTS_API_BASE", "https://memorymapledb.up.railway.app").rstrip("/")
EVENT_URL = "https://maple.land/board/events/o2n8rme35zch7jvkc26dv3qn"
PATCH_URL = "https://maple.land/board/notices/s44tubzjubo9a9hycv98hk5y"
VIDEO_URL = "https://www.youtube.com/watch?v=ppCxmdNxb4k"
SLUG = "happy-village-christmas-2026"
COUPON = "경쿠(15분)"

# 위치는 '행복한 마을 기준'. (퀘스트, 레벨, NPC · 선행, 할 일, 보상) — 할 일은 난동군 영상 기준
WINTER_QUESTS = [
    ("산타 피아의 반짝이는 별", "27+", "산타 피아",
     "왼쪽 1칸 · 아이스 달팽이 → 소다 젬 100개", f"경험치 · {COUPON} 3"),
    ("산타 피아의 하늘 구경", "33+", "산타 피아 · 반짝이는 별 완료 후",
     "왼쪽 2칸 · 메-리 버섯 → 소다 병뚜껑 200개", f"경험치 · {COUPON} 3"),
    ("행복한 마을의 비밀 특제 소다 원액", "33+", "산타 피아",
     "주변 아무 몬스터 → 소다나무 열매 · 탄산수 · 캐러멜 각 1개", f"경험치 · {COUPON} 3 · 다음 퀘스트 재료"),
    ("산타 카밀라의 시원한 특제 소다", "33+", "산타 카밀라 · 비밀 특제 소다 원액 완료 후",
     "맑은 물 1개 (거래소 구매, 영상 당시 약 1,720메소)", f"{COUPON} 3 · 산타 모자 · 눈꽃 방패"),
    ("친구를 걱정하는 푸치", "67+", "북극곰 푸치",
     "오른쪽 1칸 · 아이스 스파커 · 아이스 프리져 각 100마리 (파티 사냥도 카운트)", f"경험치 · {COUPON} 3"),
    ("산타 카밀라의 특제 소다 나눔", "68+", "산타 카밀라",
     "소다나무 열매 · 탄산수 1개 (주변 몬스터) + 왼쪽 끝 아이스 페페 → 특제 소다 캔 50개", f"파란 하트 귀고리 · {COUPON} 3"),
    ("산타 카밀라의 화해 선물", "68+", "산타 카밀라",
     "특제 소다 나눔과 같음 (소다나무 열매 · 탄산수 1개 + 특제 소다 캔 50개)", f"빨간 하트 귀고리 · {COUPON} 3"),
    ("산타 카밀라의 썰매 만들기", "75+", "산타 카밀라",
     "왼쪽 · 메-리 슬라임의 액체 10개 → 2칸 더 · 메-리 돼지의 크리스마스 리본 10개 → 1칸 더 · 특제 소다 캔 · 특제 제로 소다 캔 각 30개", f"경험치 · {COUPON} 3"),
    ("산타 피아의 하늘로 가는 사다리 1", "75+", "산타 피아 · 하늘 구경 완료 후",
     "왼쪽 끝까지 · 페페들 → 특제 소다 캔 · 특제 제로 소다 캔 각 100개", f"경험치 · {COUPON} 3"),
    ("산타 피아의 하늘로 가는 사다리 2", "75+", "산타 피아 · 사다리 1 완료 후",
     "오른쪽 1칸 · 아이스 스파커 · 아이스 프리져 → 소다 문양 큐브 · 소다병 큐브 각 100개", f"경험치 · {COUPON} 3"),
    ("푸치와 산타 카밀라의 겨울 쉼터", "82+", "친구를 걱정하는 푸치 완료 후",
     "오른쪽 2칸 아이스 엄티의 등껍질 100 · 3칸 아이스 골렘의 돌조각 40 · 4칸 아이스 다크골렘의 돌조각 50", f"경험치 · {COUPON} 3"),
    ("산타 카밀라의 작은 휴식", "89+", "산타 카밀라",
     "오른쪽 끝 다크골렘 맵 맨 오른쪽 눈사람 포탈 → 아이스 예티와 페페 → 소다 카드 100개", f"경험치 · {COUPON} 3"),
]

ONE_TIME_COUPONS = 5 + 3 * len(WINTER_QUESTS)  # 토르의 뿔 5 + 1회 퀘스트 12개 × 3 = 41

SNOWBOARDS = [
    ("스카이 스노우보드", "0", "다크 스텀프(10) · 뿔버섯(22) · 와일드 보어(25) · 하급닌자(25)"),
    ("아쿠아 스노우보드", "12", "브라운 테니(30) · 라츠(32) · 리게이터(32) · 블랙 라츠(34)"),
    ("실버 스노우보드", "24", "레츠(36) · 루팡(37) · 주니어씰(38) · 옐로우 버블티(38)"),
    ("골든 스노우보드", "36", "아이언 뮤테(42) · 제타 그레이(42) · 스파커(43) · 월묘(45) · 마스터 크로노스(46)"),
    ("다크 스노우보드", "48", "라이오너(53) · 로이드(54) · 쿨리좀비(57) · 스켈레톤 장교(63) · 다크 드레이크(68)"),
    ("블러드 스노우보드", "60", "다크 클라크(76) · 하프(80) · 듀얼파이렛(87) · 검은 켄타우로스(88) · 바이킹(93)"),
    ("메이플 스노우보드", "70", "블루 와이번(101) · 콜드샤크(102) · 다크 와이번(103) · 네스트 골렘(110) · 스켈로스(113)"),
]

EVENT_MONSTERS = [
    ("아이스 달팽이", 32, "왼쪽 1칸", "소다 젬"), ("메-리 슬라임", 35, "왼쪽", "메-리 슬라임의 액체"),
    ("메-리 버섯", 38, "왼쪽 2칸", "소다 병뚜껑"), ("메-리 돼지", 38, "왼쪽", "메-리 돼지의 크리스마스 리본"),
    ("아이스 스파커", 68, "오른쪽 1칸", "소다 문양 큐브 / 소다병 큐브 중 하나"), ("아이스 프리져", 72, "오른쪽 1칸", "소다 문양 큐브 / 소다병 큐브 중 하나"),
    ("아이스 페페", 73, "왼쪽 끝", "특제 소다 캔"), ("아이스 엄티", 75, "오른쪽 2칸", "아이스 엄티의 등껍질"),
    ("아이스 다크페페", 78, "왼쪽 끝", "특제 제로 소다 캔 (추정)"), ("아이스 골렘", 82, "오른쪽 3칸", "아이스 골렘의 돌조각"),
    ("아이스 다크골렘", 87, "오른쪽 4칸", "아이스 다크골렘의 돌조각"),
    ("아이스 예티와 페페", 94, "다크골렘 맵 오른쪽 끝 눈사람 포탈", "소다 카드"),
]

CONTENT = {
    "tldr": [
        "기간: 12월 10일(목) 점검 후 ~ 2027년 1월 7일 0시 · Lv.13 이상 · 캐릭터 단위라 본캐·부캐 모두 따로 받습니다",
        "가는 법: 마을 화면 왼쪽 '차원의 거울' 아이콘 → 왼쪽으로 한 칸 → 행복한 마을 (각 마을 루피 NPC로도 이동)",
        f"경쿠 1회성 {ONE_TIME_COUPONS}장 = 토르의 뿔 5장(캐시샵에 랜덤으로 뜨는 '토르의 뿔'을 1메소에 구매) + 겨울 준비 퀘스트 12개 × 3장. 받은 뒤 7일 안에 써야 합니다",
        "견장: 2시간마다 클리프의 부탁(레벨 범위 몬스터 200마리) → STR·DEX·INT·LUK +5 또는 공격력·마력 +1 중 선택 / 30분마다 토르는 어디에?(가루 30개 넣어 사진 인화) → 견장 전용 혼줌 60%",
        "매일: 카산드라의 슬러쉬(접속 60분) → 1시간 경험치 2배(경쿠와 중첩 안 됨) · 산타 카밀라 특제 소다 만들기(Lv.30+) → 레벨대별 버프 알약(제보: 공격력·마력 +8 / +12 / +15)",
        "주말 21:00 정각 초대장: 일요일 눈덩이굴리기 · 토요일 크리스마스 시즌(추정) → 이기면 견장(선택) · 견장 혼줌 · 이벤트 트로피 · 악마의 문서",
        "스노우보드 7종이 일반 사냥터 몬스터에서 드롭(영구·교환 가능). 메이플 제외 6종을 푸치에게 주면 슈퍼 스노우보드(교환 불가)",
    ],
    "deadlines": [
        {"label": "이벤트 종료 · 견장 전용 혼돈의 주문서 60%", "at": "2027-01-07T00:00:00+09:00"},
        {"label": "크리스마스 견장 · 악마의 문서", "at": "2027-02-01T00:00:00+09:00"},
        {"label": "특제 소다 알약 · 농축 특제 제로 소다 알약", "at": "2027-02-01T00:00:00+09:00",
         "note": "공지는 '2/1까지', 아이템 설명은 2월 1일 00시 00분"},
        {"label": f"경험치 2배 쿠폰(15분)", "note": "받은 시각부터 7일 · 교환·판매 불가"},
        {"label": "카산드라의 슬러쉬 완료 아이템", "note": "60분 접속 후 생긴 완료 아이템은 1시간이 지나면 사라집니다(공지. 유저 정리에는 당일 자정으로 적혀 있음). 사라지면 퀘스트를 포기하고 다시 받으세요"},
    ],
    "sections": [
        {
            "heading": "매일 · 반복 퀘스트",
            "table": {
                "headers": ["주기", "퀘스트 (NPC)", "할 일", "보상"],
                "rows": [
                    ["매일 1회", "카산드라의 슬러쉬 (화면 왼쪽 별 · 카산드라) · Lv.13~200",
                     "퀘스트를 받고 게임을 끄지 않고 60분 기다린 뒤 왼쪽 별로 완료",
                     "크리스마스의 축복: 완료 즉시 1시간 사냥 경험치 2배"],
                    ["매일 1회", "산타 카밀라의 특제 소다 만들기 · Lv.30+",
                     "주변 몬스터 → 소다나무 열매 · 탄산수 · 캐러멜 각 1개",
                     "알약 4개 (유저 정리). 레벨별 종류(제보): Lv.30~70 특제 소다 · 71~100 특제 제로 소다 알약 · 101+ 농축 특제 제로 소다 알약"],
                    ["2시간마다", "클리프의 부탁 (왼쪽 별) · Lv.13~200",
                     "레벨 범위 몬스터 200마리", "크리스마스 견장 1개 (스탯 선택)"],
                    ["30분마다", "토르는 어디에? (왼쪽 별) · Lv.13~200",
                     "레벨 범위 몬스터에서 나오는 가루를 사진(인벤 더블클릭)에 30번 드래그 → 사진이 나오면 가루 1개 더 획득해 완료",
                     "크리스마스 견장 전용 혼돈의 주문서 60%"],
                    ["토·일 21:00", "추억의 이벤트 (초대장)",
                     "21시 정각 초대장 → 대기 후 팀전. 일요일 눈덩이굴리기 · 토요일 크리스마스 시즌(추정)",
                     "견장(선택) · 견장 혼줌 · 이벤트 트로피(상점 판매 가능) · 악마의 문서(기간제)"],
                ],
            },
            "note": (
                "크리스마스의 축복은 경험치 2배 쿠폰과 중첩되지 않습니다(유저 정리). 찰리 중사 같은 퀘스트 보상 경험치에는 적용되지 않았습니다(영상). "
                "농축 특제 제로 소다 알약은 15분간 공격력·마력 +15이고 알케미스트 효과는 받지 않습니다(유저 정리). 레벨별 알약은 유저 제보 기준으로 Lv.30~70 특제 소다(공격력·마력 +8) · Lv.71~100 특제 제로 소다 알약(+12) · Lv.101 이상 농축 특제 제로 소다 알약(+15)입니다. 구간은 12/12 아카라이브 글과 댓글이 맞춘 값이고, 12/10 다른 글의 캐릭터별 결과(Lv.51 +8 · 20분, Lv.83 +12 · 15분, Lv.111 +15)와 맞습니다. 구간 경계를 다르게 추측한 댓글(79 이하 / 80~100 / 101 이상)도 1건 있습니다. 근거: https://arca.live/b/mapleland/191958183 · https://arca.live/b/mapleland/191763438 · https://arca.live/b/mapleland/191795887 · https://arca.live/b/mapleland/192269949 . 가운데 단계 수치는 출처끼리 다릅니다. 메랜 세팅 시뮬레이터(12/10)는 농축 특제 제로 소다 알약을 공격력·마력·방어력 +15로, 소다 알약 전체를 +8 / +10 / +15 세 단계로 넣었습니다. +8·+10 알약의 이름은 개발자도 게임에서 확인하지 못한 임시값이라고 밝혔습니다. 근거: https://github.com/kyhong222/mapleland-setting-v2/pull/198 (12/10). 소다 버프 알약은 비약과는 중첩되고, 사이다·타코야끼 같은 버프와는 중첩되지 않습니다(영상). "
                "영상에서는 Lv.101 이상 캐릭터가 '산타 카밀라의 농축 특제 제로 소다' 계열 퀘스트로 같은 재료(소다나무 열매·탄산수·캐러멜 1개씩)를 냈습니다. 레벨대별로 퀘스트 이름이 다를 수 있습니다. "
                "제보(1건): Lv.30~70 캐릭터가 '농축 특제 소다 만들기' 퀘스트를 완료하면 농축 특제 제로 소다 알약이 아니라 '특제 소다' 3개를 받았다고 합니다. 거래할 수 있고 개당 약 8천 메소라는 댓글도 있습니다. "
                "위 표의 '알약 4개'(유저 정리)와 개수가 달라 둘 다 적어 둡니다. 근거: https://arca.live/b/mapleland/191773819 (12/10, 첨부 이미지 1장 · 내용 미확인). "
                "주말 이벤트는 첫 주말 참여 글 기준입니다. 12/13(일) 21시대에 눈덩이굴리기 참여 글이 여러 건 있고, 12/12(토)에는 이벤트 직후 '내일 눈덩이'를 묻는 글이 있어 토요일은 남은 게임인 크리스마스 시즌으로 추정합니다. "
                "진 팀은 이벤트 트로피 1개만 받았다는 글이 토·일 모두 있습니다. 이긴 팀 보상은 견장 1개(선택권) · 견장 혼줌 4장 · 악마의 문서라는 제보가 2건(디시 · 아카라이브 12/12)으로 서로 맞습니다. 토요일에 이겨 악마의 문서를 받았다는 글도 따로 있습니다(모두 게임 화면 확인 전). "
                "근거: https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4146719 · https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4146754 · https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4145059 · https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4145034 · https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4146730 · https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4146095 · https://arca.live/b/mapleland/192003942 · https://arca.live/b/mapleland/192023412 . "
                "'레벨 범위 몬스터'는 캐릭터 레벨 ±10, Lv.80 이상이면 Lv.70 이상 몬스터 전부입니다(공지)."
            ),
        },
        {
            "heading": f"경험치 2배 쿠폰 — 1회성 {ONE_TIME_COUPONS}장",
            "table": {
                "headers": ["퀘스트", "레벨", "NPC · 선행", "할 일 (행복한 마을 기준 위치)", "보상"],
                "rows": [["토르의 뿔", "13~200", "토르 (행복한 마을 집 안)",
                          "캐시샵 품목을 넘기다 랜덤으로 나오는 '토르의 뿔'을 1메소에 구매해 전달", f"{COUPON} 5"]]
                + [list(q) for q in WINTER_QUESTS],
            },
            "note": (
                f"모두 이벤트 기간 중 1번만 깰 수 있고, 쿠폰은 받은 시각부터 7일 안에 써야 합니다. {ONE_TIME_COUPONS}장이면 "
                f"{ONE_TIME_COUPONS * 15 // 60}시간 {ONE_TIME_COUPONS * 15 % 60}분 분량이라, 일주일 안에 다 못 쓸 것 같으면 재료만 모아 두고 완료를 나눠 하세요. "
                "퀘스트 재료는 일부를 빼면 교환할 수 있어 거래소에서 살 수 있습니다(영상). 소다나무 열매·탄산수는 인벤토리에 있으면 더 이상 드롭되지 않습니다. "
                "겨울 쉼터 돌조각은 아이스 골렘 40개 · 아이스 다크골렘 50개로 고쳤습니다. 커뮤니티 재료 정리 2건(디시 12/10 23:15, 아카라이브 12/10 06:46)이 같은 값이고, "
                "다크골렘 50개는 영상의 게임 추적창(1/50)과도 맞습니다. 영상 자막의 100개는 오기로 보입니다. 게임 화면으로 직접 확인한 값은 아직 아닙니다. "
                "재료 이름(특제 소다 캔 · 특제 제로 소다 캔 · 소다 문양 큐브 · 소다병 큐브 · 메-리 돼지의 크리스마스 리본)도 같은 정리 기준입니다. 리본 이름은 디시 정리 표기이고, 아카라이브에는 '메-리 돼지의 리본'으로 적혀 있습니다. 아카라이브 합계표의 특제 소다 캔 230 · 특제 제로 소다 캔 130은 "
                "나눔 50 + 화해 50 + 썰매 30 + 사다리 100, 썰매 30 + 사다리 100과 맞습니다. 어느 몬스터가 어느 캔·큐브를 주는지는 아직 확인 중입니다. "
                "근거: https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4141112 · https://arca.live/b/mapleland/191767401"
            ),
        },
        {
            "heading": "주요 장비 능력치 (교환 불가 · 강화 전)",
            "table": {
                "headers": ["장비", "얻는 곳", "능력치", "업그레이드"],
                "rows": [
                    ["크리스마스 견장 (Lv.0 어깨장식)", "클리프의 부탁 · 주말 이벤트",
                     "STR / DEX / INT / LUK +5 또는 공격력 +1 / 마력 +1 중 고른 1종", "4회 · 2/1 0시까지"],
                    ["크리스마스 견장 전용 혼돈의 주문서 60%", "토르는 어디에? · 주말 이벤트",
                     "성공 시 견장의 붙어 있는 능력치가 각각 0~2 오름 · 실패해도 줄지 않음", "1/7 0시까지"],
                    ["산타 모자 (Lv.10 모자)", "산타 카밀라의 시원한 특제 소다",
                     "올스탯 +7 · HP·MP +12 · 물리방어력 +35 · 마법방어력 +50", "7회"],
                    ["눈꽃 방패 (Lv.30 방패)", "산타 카밀라의 시원한 특제 소다",
                     "올스탯 +1 · 물리방어력 +12 · 마법방어력 +12", "7회"],
                    ["파란 · 빨간 하트 귀고리 (Lv.30)", "특제 소다 나눔 · 화해 선물",
                     "올스탯 +1 · HP·MP +10 · 마법방어력 +15 (두 귀고리 같음)", "5회"],
                ],
            },
            "note": "능력치는 사용자가 공유한 유저 정리 이미지(12/10 공지·실제 아이템 사진 기준) 값입니다. 견장 혼줌 동작은 영상 설명과 일치하고, 메랜 세팅 시뮬레이터도 같은 값(0 / +1 / +2, 0이면 업그레이드 횟수만 소모)으로 넣었습니다. 각 결과가 나올 확률은 미공개입니다. 제보: 공격력 견장에 50장 넘게 발라 +2는 한 번이었다는 글(12/16)과 +2가 0보다 훨씬 드물다는 체감 댓글이 있지만, 표본이 적어 비율로 쓰지 않습니다. 근거: https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4151262 · https://arca.live/b/mapleland/192356706 . "
                    "슈퍼 스노우보드 제보(1곳): 공격력 75 · 마력 75 · 이동속도 +20 · 공격속도 빠름 · 업그레이드 7회. 같은 시뮬레이터가 인게임 툴팁 캡처를 보고 넣은 것으로 보이는 값이고, 업그레이드 횟수는 툴팁 캡처에 줄이 없어 0회로 넣었다가 7회로 정정했습니다. 반면 12/10 아카라이브 글과 댓글은 업그레이드 0회로 적어 서로 다릅니다. 이동속도 +20은 12/15 착용 후기 글도 같습니다. 근거: https://arca.live/b/mapleland/191769078 · https://arca.live/b/mapleland/192330575 . "
                    "근거: https://github.com/kyhong222/mapleland-setting-v2/pull/198 · https://github.com/kyhong222/mapleland-setting-v2/pull/199 (12/10)",
        },
        {
            "heading": "스노우보드 (공용 폴암) 드롭처",
            "table": {
                "headers": ["스노우보드", "요구 레벨", "드롭 몬스터 (Lv)"],
                "rows": [list(s) for s in SNOWBOARDS]
                + [["슈퍼 스노우보드 (+치장용 캐시 보드)", "50", "북극곰 푸치에게 메이플을 뺀 스노우보드 6종을 가져다주기 · 교환 불가"]],
            },
            "note": "드롭 보드는 영구·교환 가능이고 이벤트 기간에만 드롭됩니다(공지). 레벨 범위 몬스터가 아니어도 위 몬스터에서 나옵니다. 드롭처는 난동군 영상이 작년(2025) 크리스마스 이벤트 제보를 모아 정리한 것으로, 올해 같은지는 확인 중입니다. "
                "올해(12/11~12/16) 아카라이브 '수정) 보드 드랍처' 글과 댓글에 위 표에 없는 드롭처 제보가 더 있습니다. 실버: 콜드아이(Lv.40) · 좀비루팡(Lv.40) — 몬스터북 기준이라는 댓글 포함 여러 명. "
                "아쿠아: 스콜피언(Lv.29) · 북치는 토끼(Lv.30) · 아시가루(Lv.30) · 아이스 스톤볼(Lv.30, 사냥 중 획득 댓글) — 각각 1명씩의 제보. 스카이: 모래 두더지(Lv.24) — 1명 제보. 실버: 스타픽시(Lv.35) — 몬스터북을 보고 추적해 확인했다는 글(12/16)이 있고 드롭처 글에도 추가됐습니다. 몬스터북의 전리품을 보면 보스를 뺀 비슷한 레벨대 몬스터가 거의 다 보드를 준다는 글도 2건(12/15, 12/16 · 같은 사람일 수 있음) 있어, 위 표와 이 제보가 전체 목록이 아닐 수 있습니다. "
                "아시가루는 글 본문에 '이시가루'로 적혀 있지만, 12/12 댓글의 '아시가루'를 옮기며 생긴 오타로 보입니다. 다른 글 댓글의 '아기 티폰'(스카이)은 메이플랜드 몬스터 이름과 맞는 것이 없어 뺐습니다. 모두 게임 화면으로 직접 확인한 값은 아니라 제보로만 적습니다. "
                "근거: https://arca.live/b/mapleland/191866929 (12/11 작성, 12/16 수정) · https://arca.live/b/mapleland/191880903 (몬스터북 캡처 재가공 이미지 · 내용 미확인) · https://arca.live/b/mapleland/192395972 · https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4150130 · https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4150766",
        },
        {
            "heading": "행복한 마을 · 이벤트 사냥터",
            "body": (
                "마을 화면 왼쪽의 '차원의 거울' 아이콘에서 왼쪽으로 한 칸 넘기면 행복한 마을로 갑니다(영상). 일부 마을의 루피 NPC로도 이동합니다(공지). "
                "마을의 양동이·나뭇가지·밀짚모자 눈사람은 크리스마스의 언덕(트리 꾸미기)으로 보내 주고, 트리는 루디가 파는 장식이나 내 아이템을 드롭해 꾸밉니다. "
                "드롭한 아이템은 다른 사람이 줍지 못하고 맵을 나가면 자동 회수됩니다. 캐시·교환 불가 아이템은 드롭할 수 없습니다."
            ),
            "table": {
                "headers": ["이벤트 몬스터", "레벨", "위치 (행복한 마을 기준)", "퀘스트 재료"],
                "rows": [[n, str(lv), where, item] for n, lv, where, item in EVENT_MONSTERS],
            },
            "note": "레벨은 공지, 위치와 재료는 난동군 영상 기준입니다. 몬스터 HP·경험치는 공지에 없습니다.",
        },
        {
            "heading": "아직 확인 중인 것",
            "body": (
                "· 겨울 쉼터 돌조각 40 / 50과 재료 이름의 게임 화면 확인(지금은 커뮤니티 정리 2건 기준)\n"
                "· 특제 제로 소다 캔(아이스 다크페페로 추정), 소다 문양 큐브 · 소다병 큐브가 각각 어느 몬스터에서 나오는지\n"
                "· 레벨대별 소다 알약(30~70 / 71~100 / 101+)과 수치(+8 / +12 / +15)의 게임 화면 확인 — 가운데 단계는 +10이라는 자료도 있음. Lv.30~70은 '특제 소다' 3개라는 제보 1건과 유저 정리(알약 4개)의 개수가 다름\n"
                "· 슈퍼 스노우보드 공격력·마력 75(제보 1곳)와 업그레이드 횟수(7회 / 0회로 출처가 다름)의 게임 화면 확인\n"
                "· 토요일 게임이 크리스마스 시즌이 맞는지(일요일 눈덩이굴리기는 확인), 주말 이벤트 이긴 팀 보상(견장 1 · 혼줌 4 · 악마의 문서, 제보 2건)의 게임 화면 확인\n"
                "· 올해 스노우보드 드롭처가 작년과 같은지(올해 추가 드롭처 제보: 실버 콜드아이·좀비루팡·스타픽시, 아쿠아 스콜피언·북치는 토끼·아시가루·아이스 스톤볼, 스카이 모래 두더지 — 화면 확인 전), 비슷한 레벨대 몬스터가 전부 주는지\n"
                "· 크리스마스 견장 전용 혼돈의 주문서 60% 실제 결과(0~2가 각각 나오는 비율)"
            ),
            "note": "공식 공지에 없는 값은 커뮤니티 실측이 확인되면 고칩니다.",
        },
    ],
    "links": [
        {"label": "공식 이벤트 공지", "url": EVENT_URL},
        {"label": "12/10 패치노트", "url": PATCH_URL},
        {"label": "난동군 공략 영상 (퀘스트 재료·스노우보드 드롭처)", "url": VIDEO_URL},
        {"label": "디시 퀘스트 재료 정리 (12/10)", "url": "https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4141112"},
        {"label": "아카라이브 퀘스트 재료 합계 (12/10)", "url": "https://arca.live/b/mapleland/191767401"},
        {"label": "아카라이브 스노우보드 드롭처 제보 (12/11~12/16)", "url": "https://arca.live/b/mapleland/191866929"},
        {"label": "메랜 세팅 시뮬레이터 크리스마스 아이템 수치 (12/10, 제보)", "url": "https://github.com/kyhong222/mapleland-setting-v2/pull/198"},
        {"label": "아카라이브 레벨별 소다 알약 (12/12, 제보)", "url": "https://arca.live/b/mapleland/191958183"},
    ],
}

PAYLOAD = {
    "slug": SLUG,
    "title": "행복한 마을의 크리스마스",
    "world": "메이플랜드",
    "status": "active",
    "period_start": "2026-12-10",
    "period_end": "2027-01-07T00:00:00+09:00",
    "source_post_id": "o2n8rme35zch7jvkc26dv3qn",
    "content_json": json.dumps(CONTENT, ensure_ascii=False),
}


def _password() -> str:
    pw = os.environ.get("GAME_ADMIN_PASSWORD", "").strip()
    env = ROOT / ".env"
    if not pw and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "GAME_ADMIN_PASSWORD":
                pw = value.strip().strip('"').strip("'")
    if not pw:
        sys.exit("GAME_ADMIN_PASSWORD가 없습니다. 환경변수나 .env에 넣어 주세요.")
    return pw


def _request(method: str, path: str, body: dict | None = None, pw: str | None = None):
    req = urllib.request.Request(API_BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json",
                                          **({"X-Admin-Password": pw} if pw else {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, json.loads(res.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if not args.apply:
        print(json.dumps({**PAYLOAD, "content": CONTENT, "content_json": "…"}, ensure_ascii=False, indent=1))
        print(f"\n[dry-run] 1회성 경쿠 {ONE_TIME_COUPONS}장 · --apply 로 {API_BASE} 에 등록합니다.")
        return
    pw = _password()
    status, current = _request("GET", f"/api/events/{SLUG}")
    if status == 200:
        backup = Path(tempfile.gettempdir()) / f"event_backup_{SLUG}_{datetime.now():%Y%m%d%H%M%S}.json"
        backup.write_text(json.dumps(current, ensure_ascii=False, indent=1), encoding="utf-8")
        print("기존 정리 백업:", backup)
        status, result = _request("PUT", f"/api/events/{SLUG}", PAYLOAD, pw)
    else:
        status, result = _request("POST", "/api/events", PAYLOAD, pw)
    print(status, result)
    if status != 200:
        sys.exit(1)
    print(f"확인: {API_BASE.replace('/api', '')}/events/{SLUG}")


if __name__ == "__main__":
    main()
