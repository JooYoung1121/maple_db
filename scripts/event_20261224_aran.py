"""12/24 이벤트 2종 — 아란 성장 지원 이벤트 · 황금사원으로의 초대 이벤트 정리(event_guides) 등록.

출처
- 아란 성장 지원 이벤트: https://maple.land/board/events/h0yilmafqk7vvi0yiqo4t8m2 (본문 + 첨부 대화창 · 툴팁 이미지)
- 황금사원으로의 초대:   https://maple.land/board/events/agphah8s33r2bfm0aqdsnk9w (본문 + 첨부 대화창 · 툴팁 이미지)
- 패치노트:              https://maple.land/board/notices/eprczvb2pqzqttbcvsujojpa
- 원작 콤보 수(50 · 200 · 500): 2009년 유저 글 https://archive.maplestory.nexon.com/MapleArt/Story/22687038?c=3
- 황금사원 몬스터 HP · 경험치: 빅뱅 전 KMS https://maplekibun.tistory.com/655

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

TEMPLE = {
    "tldr": [
        "기간: 12/24 점검 후 ~ 2027년 2월 1일 0시 (1/31까지)",
        "Lv.15 이상, 골든 티켓 1장으로 원숭이 사원이나 도깨비 동굴에 혼자 1번 입장",
        "티켓은 하루 1장 무료, 골든 티켓의 조각 10개로 하루 1장 더",
        "티켓은 받은 때부터 12시간만 쓸 수 있고 교환할 수 없음",
    ],
    "sections": [
        {"heading": "티켓 얻는 법", "table": {
            "headers": ["퀘스트", "NPC", "조건", "횟수"],
            "rows": [
                ["황금사원의 관광객 유치", "각 마을 · 카산드라 → 황금사원 · 유스", "Lv.15 이상", "하루 1번"],
                ["재활용 골든 티켓", "황금사원 · 유스", "Lv.15 이상 · 골든 티켓의 조각 10개", "하루 1번"],
            ]}, "note": "조각은 아무 몬스터나 사냥하면 나온다고 유스가 안내합니다. 드롭 확률은 공개되지 않았습니다."},
        {"heading": "던전 고르기", "table": {
            "headers": ["던전", "몬스터", "레벨", "HP", "경험치"],
            "rows": [
                ["원숭이 사원1", "사나운 원숭이", "15", "250", "52"],
                ["원숭이 사원2", "어미 원숭이", "21", "350", "70"],
                ["원숭이 사원3", "흰털 아기 원숭이", "27", "650", "120"],
                ["원숭이 사원4", "흰털 어미 원숭이", "34", "1,040", "200"],
                ["도깨비 동굴1", "파란 도깨비", "43", "2,200", "170"],
                ["도깨비 동굴2", "빨간 도깨비", "54", "4,150", "336"],
                ["도깨비 동굴3", "힘센 돌 도깨비", "66", "9,300", "501"],
            ]}, "note": "던전 이름과 레벨은 공지 이미지, HP와 경험치는 빅뱅 전 원작 값이라 실제와 다를 수 있습니다."},
        {"heading": "입장", "body":
            "원숭이 사원은 다오, 도깨비 동굴은 찬에게 말을 겁니다.\n혼자만 들어갈 수 있고, 들어가는 순간 티켓이 사라집니다.",
            "note": "던전 제한 시간과 원작 보스 라바나의 등장 여부는 공지에 없습니다."},
    ],
    "links": [
        {"label": "공식 이벤트 안내", "url": EVENT_URL + TEMPLE_ID},
        {"label": "12/24 패치노트", "url": PATCH_URL},
        {"label": "황금사원 맵", "url": "/maps/950100000"},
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
