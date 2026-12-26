"""12/24 이벤트 2종 — 아란 성장 지원 이벤트 · 황금사원으로의 초대 이벤트 정리(event_guides) 등록.

출처
- 아란 성장 지원 이벤트: https://maple.land/board/events/h0yilmafqk7vvi0yiqo4t8m2 (본문 + 첨부 대화창 · 툴팁 이미지)
- 황금사원으로의 초대:   https://maple.land/board/events/agphah8s33r2bfm0aqdsnk9w (본문 + 첨부 대화창 · 툴팁 이미지)
- 패치노트:              https://maple.land/board/notices/eprczvb2pqzqttbcvsujojpa
- 원작 콤보 수(50 · 200 · 500): 2009년 유저 글 https://archive.maplestory.nexon.com/MapleArt/Story/22687038?c=3
- 황금사원 HP: 빅뱅 전 KMS https://maplekibun.tistory.com/655 · 경험치와 실측: 12/24~26 유튜브 영상(TEMPLE의 links, 시각 포함)
  12/26에 황금사원 정리를 실측으로 다시 썼다. 아란 정리는 그대로다.

상자 횟수 · 쿠폰 장수 · 조각 개수는 공지 본문이 아니라 첨부 이미지에 있다. 공지에 없는 값은 note에 원작이라고 적는다.

사용법 (등록 방식은 event_20261210_christmas.py와 같다)
  python3 scripts/event_20261224_aran.py            # 미리보기
  python3 scripts/event_20261224_aran.py --apply    # 백업(GET) 후 POST, 이미 있으면 PUT
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from event_20261210_christmas import API_BASE, _password, _request  # noqa: E402

GROW_ID, TEMPLE_ID = "h0yilmafqk7vvi0yiqo4t8m2", "agphah8s33r2bfm0aqdsnk9w"
EVENT_URL = "https://maple.land/board/events/"
PATCH_URL = "https://maple.land/board/notices/eprczvb2pqzqttbcvsujojpa"
END = "2027-02-01T00:00:00+09:00"
CAUTION = "이벤트 아이템은 버리면 다시 받을 수 없습니다."

GROW = {
    "tldr": [
        "기간: 12/24 점검 후 ~ 2027년 2월 1일 0시 (1/31까지)",
        "아란 Lv.10: 리린에게 성장 지원 상자. 하루 1번, 총 10번 열고 열 때마다 경험치 3배 쿠폰(15분) 4장",
        "모든 직업: 계정당 1번, 리린에게 경험치 3배 쿠폰(15분) 10장",
        "아란 Lv.80: 메이플 운영자에게 리린의 반지. 같은 계정 안에서 옮길 수 있음",
        "아란 Lv.15: 카산드라의 콤보 이벤트로 훈장 3종",
    ],
    "sections": [
        {"heading": "받는 법", "table": {
            "headers": ["이벤트", "대상", "NPC", "보상"],
            "rows": [
                ["아란 성장 지원 선물", "Lv.10 이상 아란", "리엔 · 리린", "아란 성장 지원 상자 1개"],
                ["아란 오픈 기념 선물", "직업 무관 · 계정당 1번", "리엔 · 리린", "경험치 3배 쿠폰(15분) 10장"],
                ["리린의 선물", "Lv.80 달성한 아란", "각 마을 · 메이플 운영자", "리린의 반지"],
                ["콤보 능력자를 찾아라", "Lv.15 이상 아란", "각 마을 · 카산드라", "콤보 훈장 3종"],
            ]}, "note": "화면 왼쪽 퀘스트 알림이로도 받을 수 있습니다."},
        {"heading": "성장 지원 상자", "body":
            "하루에 한 번, 총 열 번 열 수 있고 다 열면 쿠폰은 40장입니다.\n"
            "상자는 2월 1일 0시에 사라집니다. 열 번을 다 열려면 늦어도 1월 22일에는 열기 시작해야 합니다.\n"
            "쿠폰은 상자에서 꺼낸 때부터 7일 동안 쓸 수 있습니다."},
        {"heading": "반지와 훈장 능력치", "table": {
            "headers": ["아이템", "능력치", "거래"],
            "rows": [
                ["리린의 반지", "올스탯 +3 · HP +30 · MP +30 · 공격력 +1 · 마력 +4", "계정 내 이동만 가능 · 고유 장착"],
                ["콤보 매니아의 훈장", "명중률 +2", "교환 불가"],
                ["콤보의 달인의 훈장", "올스탯 +1 · 명중률 +3", "교환 불가"],
                ["콤보왕의 훈장", "올스탯 +2 · 명중률 +5 · HP +50", "교환 불가"],
            ]}, "note": "공지에 첨부된 툴팁 값입니다. 네 개 모두 착용 레벨 10, 기간 제한이 없습니다."},
        {"heading": "콤보 훈장", "body":
            "몬스터를 때려 콤보를 쌓고, 정해진 수에 도달할 때마다 훈장을 받습니다.\n필요한 콤보 수는 공지에 없습니다.",
            "note": "원작 2009년 이벤트는 콤보 매니아 50 · 콤보의 달인 200 · 콤보왕 500이었습니다. 메이플랜드도 같은지는 게임에서 확인해야 합니다."},
    ],
    "links": [
        {"label": "공식 이벤트 안내", "url": EVENT_URL + GROW_ID},
        {"label": "12/24 패치노트", "url": PATCH_URL},
        {"label": "아란 종합 가이드", "url": "/aran"},
        {"label": "황금사원 이벤트", "url": "/events/golden-temple-2026"},
    ],
    "deadlines": [
        {"label": "이벤트 종료 · 성장 지원 상자 삭제", "at": END, "note": CAUTION},
        {"label": "상자를 열 번 다 열려면 시작해야 하는 날", "at": "2027-01-23T00:00:00+09:00", "note": "하루 1번이라 1/22부터 매일 열어야 1/31에 끝남"},
        {"label": "경험치 3배 쿠폰(15분)", "note": "받은 때부터 7일"},
        {"label": "콤보 훈장 · 리린의 반지", "note": "기간 제한 없음"},
    ],
}

# 물리 필요 명중 = trunc((55 + 2 × 레벨 차) × 회피 ÷ 15) — web/lib/damageFormula.ts 의 requiredAccuracy 와 같은 식. 회피는 원작 값
def need_acc(level, avoid, mine):
    return (55 + 2 * max(level - mine, 0)) * avoid // 15


# 던전, 몬스터, 레벨, HP, 경험치, 회피, 필요 명중을 보여줄 내 레벨
TEMPLE_MOBS = [
    ("원숭이 사원1", "사나운 원숭이", 15, 250, 47, 0, ()),
    ("원숭이 사원2", "어미 원숭이", 21, 350, 61, 4, (15, 18, 21)),
    ("원숭이 사원3", "흰털 아기 원숭이", 27, 650, 89, 7, (21, 24, 27)),
    ("원숭이 사원4", "흰털 어미 원숭이", 34, 1040, 126, 12, (25, 30, 34)),
    ("도깨비 동굴1", "파란 도깨비", 43, 2200, 218, 15, (31, 35, 40, 43)),
    ("도깨비 동굴2", "빨간 도깨비", 54, 4150, 301, 17, (45, 50, 54)),
    ("도깨비 동굴3", "돌 도깨비", 66, 9300, 555, 22, (55, 60, 63, 66)),
]
YT = "https://youtu.be/"

TEMPLE = {
    "tldr": [
        "기간: 12/24 점검 후 ~ 2027년 2월 1일 0시 (1/31까지)",
        "Lv.15 이상, 골든 티켓 1장으로 원숭이 사원이나 도깨비 동굴에 혼자 1번 입장. 제한 시간 30분",
        "티켓은 캐릭터마다 하루 1장 무료, 골든 티켓의 조각 10개로 하루 1장 더",
        "추천: Lv.15~30 원숭이 사원 → Lv.31~50 파란 도깨비 → Lv.60부터 돌 도깨비",
        "도깨비 동굴은 명중부터 확인. 파란 도깨비는 Lv.31에 79, 돌 도깨비는 Lv.60에 98이 필요",
    ],
    "sections": [
        {"heading": "던전별 몬스터", "table": {
            "headers": ["던전", "몬스터", "레벨", "HP", "경험치"],
            "rows": [[d, m, str(lv), f"{hp:,}", str(exp)] for d, m, lv, hp, exp, _, _ in TEMPLE_MOBS],
        }, "note": "경험치는 쿠폰 없이 한 마리 기준이고 유저들이 게임에서 확인한 값입니다. 12/26 전에 이 페이지에 있던 52 · 70 · 120 · 200 · 170 · 336 · 501은 원작 자료라 바로잡았습니다. HP는 원작 참고값입니다."},
        {"heading": "필요 명중 (물리)", "table": {
            "headers": ["몬스터", "내 레벨 → 빗나가지 않는 명중"],
            "rows": [[m, " · ".join(f"Lv.{v} → {need_acc(lv, avoid, v)}" for v in mine) or "회피 0 (명중 걱정 없음)"]
                     for _, m, lv, _, _, avoid, mine in TEMPLE_MOBS],
        }, "note": "원작 회피와 커뮤니티 공식으로 계산한 값입니다. 영상마다 1~2 높게 적기도 하니 2 정도 여유를 두세요. 실제로 소울마스터 Lv.45가 명중 87로 빨간 도깨비를, 아란이 명중 79~85로 파란 도깨비를 빗나가지 않고 잡았습니다."},
        {"heading": "분당 경험치 실측", "table": {
            "headers": ["던전", "직업 · 레벨", "분당 경험치"],
            "rows": [
                ["사원4", "아란 25→29", "9,480 (3배 쿠폰)"],
                ["동굴1", "아란 30→34 (명중 80)", "16,738 (3배 쿠폰)"],
                ["동굴1", "아란 31→36 (명중 82~85)", "22,525 (3배 쿠폰)"],
                ["동굴1", "소울마스터 40→42", "28,694 (3배 쿠폰)"],
                ["동굴2", "아란 48", "36,279 (3배 쿠폰)"],
                ["동굴2", "소울마스터 55", "28,000~30,000 (3배 쿠폰)"],
                ["동굴3", "나이트 75", "19,710"],
                ["동굴3", "용기사 78", "20,000"],
                ["동굴3", "배틀메이지 72", "22,000"],
                ["동굴3", "소울마스터 78", "27,000"],
                ["동굴3", "크루세이더 74→75", "40,163 (2배 쿠폰)"],
                ["동굴3", "소울마스터 71", "45,000 (2배 쿠폰)"],
                ["동굴3", "레인저 81", "52,000 (2배 쿠폰)"],
            ]}, "note": "12/24~26 개인 기록이고 장비와 스펙에 따라 크게 달라집니다. (2배 쿠폰) 표시가 없으면 쿠폰 없이 잰 값입니다. 쿠폰 배율이 다른 줄끼리 바로 비교하지 마세요."},
        {"heading": "아란 예상 분당 경험치 (장수단풍잎)", "table": {
            "headers": ["내 레벨", "몬스터", "쿠폰 없이"],
            "rows": [
                ["15~21", "어미 원숭이", "1,300"], ["21~31", "흰털 아기 원숭이", "2,225"], ["25~31", "흰털 어미 원숭이", "3,150"],
                ["31~35", "파란 도깨비", "5,000"], ["35~40", "파란 도깨비", "6,500"], ["40~45", "파란 도깨비", "8,000"],
                ["45~50", "파란 도깨비", "9,000"], ["50~60", "파란 도깨비", "11,000"], ["60~65", "돌 도깨비", "15,000"],
                ["65~70", "돌 도깨비", "17,000"], ["70~80", "돌 도깨비", "20,000"],
            ]}, "note": "실측이 아니라 무자본 · 저자본 기준으로 계산한 예상값입니다. 빨간 도깨비는 파란 도깨비보다 효율이 낮다고 보고 뺐습니다."},
        {"heading": "티켓 얻는 법", "table": {
            "headers": ["퀘스트", "NPC", "조건", "횟수"],
            "rows": [
                ["황금사원의 관광객 유치", "각 마을 · 카산드라 → 황금사원 · 유스", "Lv.15 이상", "하루 1번"],
                ["재활용 골든 티켓", "황금사원 · 유스", "Lv.15 이상 · 골든 티켓의 조각 10개", "하루 1번"],
            ]}, "note": "황금사원 마을에는 차원의 거울로 갑니다. 조각은 레벨과 상관없이 아무 몬스터에게서 나오지만, 황금사원 던전 안에서는 나오지 않는다는 제보가 있으니 밖에서 모으세요. 드롭 확률은 공개되지 않았습니다."},
        {"heading": "입장", "body":
            "원숭이 사원은 다오, 도깨비 동굴은 찬에게 말을 겁니다.\n들어가는 순간 티켓이 사라지고 30분이 지나면 끝납니다. 중간에 나오면 다시 들어갈 수 없습니다.\n"
            "경험치 쿠폰이 적용됩니다. 쿠폰은 15분짜리라 한 판에 2장이 필요합니다."},
        {"heading": "황금사원 퀘스트", "table": {
            "headers": ["퀘스트", "NPC", "조건", "보상"],
            "rows": [
                ["돌 도깨비 사냥 (이름 미확인)", "쏨차이", "돌 도깨비 200마리 · 1시간 뒤 다시 가능", "경험치 92,550"],
                ["어미 원숭이가 훔쳐간 것", "리타야", "Lv.21~26 · 리타야의 핸드폰 5개 · 카메라 5개", "확인 중"],
            ]}, "note": "던전에 들어가기 전에 받아 두세요. 리타야의 물건은 어미 원숭이(원숭이 사원2)가 가지고 있습니다. 레벨에 따라 다른 사냥 퀘스트가 나온다는 제보가 있지만 보상은 아직 모릅니다."},
        {"heading": "돌 도깨비 드롭", "body":
            "영상에서 확인: 빨간색 가이아의 망토, 폴암 공격력 60%, 창 공격력 60%, 귀 장식 체력 60%, 돌도깨비의 빨간 속옷\n"
            "댓글 제보: 이블윙즈, 크리스탈 플라워링, 한손둔기 공격력 60%",
            "note": "확률은 모릅니다. 다른 몬스터의 장비 · 주문서 드롭은 아직 제보가 없습니다."},
        {"heading": "아직 확인 중", "body":
            "HP · 방어력 · 회피가 원작과 같은지\n도깨비 속성: 파란 도깨비가 불에 약한지 강한지 자료마다 다릅니다\n"
            "레벨별 사냥 퀘스트의 보상\n아란 Lv.70~80의 돌 도깨비 실측\n원작 보스 라바나는 나온다는 공지나 제보가 없습니다"},
    ],
    "links": [
        {"label": "공식 이벤트 안내", "url": EVENT_URL + TEMPLE_ID},
        {"label": "장수단풍잎 · 던전 7곳 경험치 (12/24)", "url": YT + "kzCTmMtp31M?t=137"},
        {"label": "장수단풍잎 · 아란 레벨별 명중과 분당 경험치 (12/25)", "url": YT + "QTur_BRUzM4?t=78"},
        {"label": "난동군 · 입장 방법과 돌 도깨비 퀘스트 (12/24)", "url": YT + "nnEJvNGiHPA?t=119"},
        {"label": "종합게임정보통 · 첫날 직업별 실측 (12/24)", "url": YT + "fmw4aFrACl8?t=44"},
        {"label": "종합게임정보통 · 추가 실측과 경험치 정정 (12/25)", "url": YT + "XmZwEZrK9tw?t=37"},
        {"label": "구원의 메이플노트 · 원숭이 사원4 한 판 (12/26)", "url": YT + "RxYyYNCW_oc?t=1189"},
        {"label": "멍딩이 · 돌 도깨비 드롭 (12/25)", "url": YT + "eqzksGLPi5c"},
        {"label": "황금사원 맵", "url": "/maps/950100000"},
        {"label": "레벨별 사냥터 추천", "url": "/leveling"},
        {"label": "아란 성장 지원 이벤트", "url": "/events/aran-growth-2026"},
    ],
    "deadlines": [
        {"label": "이벤트 종료", "at": END, "note": CAUTION},
        {"label": "골든 티켓", "note": "받은 때부터 12시간"},
    ],
}


def payload(slug, title, post_id, content):
    return {"slug": slug, "title": title, "world": "메이플랜드", "status": "active", "period_start": "2026-12-24", "period_end": END,
            "source_post_id": post_id, "content_json": json.dumps(content, ensure_ascii=False)}


PAYLOADS = [
    payload("aran-growth-2026", "아란 성장 지원 이벤트", GROW_ID, GROW),
    payload("golden-temple-2026", "황금사원으로의 초대", TEMPLE_ID, TEMPLE),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    if not parser.parse_args().apply:
        for p in PAYLOADS:
            print(json.dumps({**p, "content_json": json.loads(p["content_json"])}, ensure_ascii=False, indent=1))
        print(f"\n[dry-run] --apply 로 {API_BASE} 에 {len(PAYLOADS)}건을 등록합니다.")
        return
    pw, failed = _password(), False
    for p in PAYLOADS:
        path = f"/api/events/{p['slug']}"
        status, current = _request("GET", path)
        if status not in (200, 404):
            print(p["slug"], "조회 실패", status)
            failed = True
            continue
        if status == 200:
            backup = Path(tempfile.gettempdir()) / f"event_backup_{p['slug']}_{datetime.now():%Y%m%d%H%M%S}.json"
            backup.write_text(json.dumps(current, ensure_ascii=False, indent=1), encoding="utf-8")
            print("기존 정리 백업:", backup)
        status, result = _request("PUT", path, p, pw) if status == 200 else _request("POST", "/api/events", p, pw)
        print(p["slug"], status, result)
        failed |= status != 200
    sys.exit(int(failed))


if __name__ == "__main__":
    main()
