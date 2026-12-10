"""2026 크리스마스 이벤트 「행복한 마을의 크리스마스」 이벤트 정리(event_guides) 등록.

출처
- 이벤트 공지: https://maple.land/board/events/o2n8rme35zch7jvkc26dv3qn (2026-12-10)
- 패치노트:   https://maple.land/board/notices/s44tubzjubo9a9hycv98hk5y (2026-12-10)

퀘스트별 NPC 요구 아이템·몬스터는 공지에 없어서 '확인 중'으로 둔다(지어내지 않음).
실측이 나오면 이 파일의 표를 고치고 다시 --apply 한다(같은 slug는 PUT으로 덮어씀).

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
SLUG = "happy-village-christmas-2026"
COUPON = "경험치 2배 쿠폰(15분)"
CHECKING = "확인 중"

# (퀘스트, 레벨, 반복, 진행 조건(공지), 보상)
WINTER_QUESTS = [
    ("산타 피아의 반짝이는 별", "27+", "1회", "NPC가 요구하는 아이템", f"경험치 · {COUPON} 3개"),
    ("산타 피아의 하늘 구경", "33+", "1회", "NPC가 요구하는 아이템", f"경험치 · {COUPON} 3개"),
    ("행복한 마을의 비밀 특제 소다 원액", "33+", "1회", "NPC가 요구하는 아이템", f"경험치 · {COUPON} 3개"),
    ("산타 카밀라의 시원한 특제 소다", "33+", "1회", "NPC가 요구하는 아이템", f"??? (공지에 미공개) · {COUPON} 3개"),
    ("친구를 걱정하는 푸치", "67+", "1회", "NPC가 요구하는 몬스터 처치", f"경험치 · {COUPON} 3개"),
    ("산타 카밀라의 특제 소다 나눔", "68+", "1회", "NPC가 요구하는 아이템", f"파란 하트 귀고리 1개 · {COUPON} 3개"),
    ("산타 카밀라의 화해 선물", "68+", "1회", "NPC가 요구하는 아이템", f"빨간 하트 귀고리 1개 · {COUPON} 3개"),
    ("산타 카밀라의 썰매 만들기", "75+", "1회", "NPC가 요구하는 아이템", f"경험치 · {COUPON} 3개"),
    ("산타 피아의 하늘로 가는 사다리 1", "75+", "1회", "NPC가 요구하는 아이템", f"경험치 · {COUPON} 3개"),
    ("산타 피아의 하늘로 가는 사다리 2", "75+", "1회", "NPC가 요구하는 아이템", f"경험치 · {COUPON} 3개"),
    ("푸치와 산타 카밀라의 겨울 쉼터", "82+", "1회", "NPC가 요구하는 아이템", f"경험치 · {COUPON} 3개"),
    ("산타 카밀라의 작은 휴식", "89+", "1회", "NPC가 요구하는 아이템", f"경험치 · {COUPON} 3개"),
    ("산타 카밀라의 특제 소다 만들기", "30+", "매일 1회", "NPC가 요구하는 아이템",
     f"특제 소다 알약 · {COUPON} · 농축 특제 제로 소다 알약 (알약은 2/1까지)"),
]

ONE_TIME_COUPONS = 5 + 3 * sum(1 for q in WINTER_QUESTS if q[2] == "1회")  # 토르의 뿔 5 + 1회 퀘스트 12개 × 3

EVENT_MONSTERS = [
    ("아이스 달팽이", 32), ("메-리 슬라임", 35), ("메-리 버섯", 38), ("메-리 돼지", 38),
    ("아이스 스파커", 68), ("아이스 프리져", 72), ("아이스 페페", 73), ("아이스 엄티", 75),
    ("아이스 다크페페", 78), ("아이스 골렘", 82), ("아이스 다크골렘", 87), ("아이스 예티와 페페", 94),
]

CONTENT = {
    "tldr": [
        "기간: 12월 10일(목) 점검 후 ~ 2027년 1월 7일 0시 · Lv.13 이상(일부 퀘스트는 레벨 조건 별도) · 캐릭터 단위 참여",
        f"경쿠: 1회성 퀘스트로 {COUPON} 총 {ONE_TIME_COUPONS}장(토르의 뿔 5 + 겨울 준비 퀘스트 12개×3) + 매일 '특제 소다 만들기'. 받은 뒤 7일 안에 써야 하니 한 번에 다 받지 마세요",
        "견장: 2시간마다 '클리프의 부탁'(레벨 범위 몬스터 200마리) → 크리스마스 견장(STR·DEX·INT·LUK·공격력·마력 중 선택), 30분마다 '토르는 어디에?' → 견장 전용 혼돈의 주문서 60%",
        "매일: 카산드라의 슬러쉬(접속 60분 유지) → 크리스마스의 축복(60분) · 특제 소다 만들기(Lv.30+)",
        "주말 21:00 정각 초대장: 눈덩이굴리기 / 크리스마스 시즌 — 견장(선택) · 견장 혼줌 · 이벤트 트로피 · 악마의 문서",
        "스노우보드(공용 폴암) 7종이 특정 몬스터에서 드롭 — 영구·교환 가능. 슈퍼 스노우보드는 북극곰 푸치 퀘스트(교환 불가)",
    ],
    "deadlines": [
        {"label": "이벤트 종료 · 견장 전용 혼돈의 주문서 60%", "at": "2027-01-07T00:00:00+09:00"},
        {"label": "크리스마스 견장 (퀘스트·주말 이벤트 보상)", "at": "2027-02-01T00:00:00+09:00"},
        {"label": f"{COUPON}", "note": "수령 후 7일간 사용 가능 · 교환·판매 불가"},
        {"label": "특제 소다 알약 · 농축 특제 제로 소다 알약", "note": "공지 표기 '2/1까지 사용 가능'"},
        {"label": "카산드라의 슬러쉬 완료 아이템", "note": "60분 접속 후 생기는 완료용 아이템은 1시간 뒤 사라집니다. 사라지기 전에 완료해야 보상을 받습니다"},
    ],
    "sections": [
        {
            "heading": "언제 뭘 하나 — 반복 루틴",
            "table": {
                "headers": ["주기", "퀘스트 (NPC)", "할 일", "보상"],
                "rows": [
                    ["매일 1회", "카산드라의 슬러쉬 (화면 왼쪽 이벤트 알리미) · Lv.13~200",
                     "퀘스트 아이템을 받고 60분간 접속 유지", "크리스마스의 축복(60분, 즉시 시전)"],
                    ["매일 1회", "산타 카밀라의 특제 소다 만들기 (산타 카밀라) · Lv.30+",
                     "NPC가 요구하는 아이템 구하기 (품목 확인 중)",
                     f"특제 소다 알약 · {COUPON} · 농축 특제 제로 소다 알약"],
                    ["2시간마다", "클리프의 부탁 (이벤트 알리미) · Lv.13~200",
                     "레벨 범위 몬스터 200마리 처치", "크리스마스 견장 1개 (선택형, 2/1 0시까지)"],
                    ["30분마다", "토르는 어디에? (이벤트 알리미) · Lv.13~200",
                     "마법의 가루로 산타를 촬영한 사진 인화하기", "크리스마스 견장 전용 혼돈의 주문서 60% 1개 (1/7 0시까지)"],
                    ["토·일 21:00", "추억의 이벤트 (초대장)",
                     "21시 정각 초대장 → 잠시 대기 후 요일별로 눈덩이굴리기 / 크리스마스 시즌",
                     "크리스마스 견장(선택) · 견장 전용 혼줌 60% · 이벤트 트로피 · 악마의 문서(기간제)"],
                ],
            },
            "note": "'레벨 범위 몬스터'는 캐릭터 레벨 ±10 몬스터이고, Lv.80 이상이면 Lv.70 이상 몬스터 전부입니다(공지). 토·일 중 어느 날이 어떤 게임인지는 공지에 없습니다.",
        },
        {
            "heading": f"경험치 2배 쿠폰 — 1회성 {ONE_TIME_COUPONS}장",
            "table": {
                "headers": ["퀘스트", "레벨", "반복", "진행 조건 (공지)", "보상"],
                "rows": [["토르의 뿔 (행복한 마을 토르)", "13~200", "1회", "'토르의 뿔' 찾아오기", f"{COUPON} 5개"]]
                + [list(q) for q in WINTER_QUESTS],
            },
            "note": (
                f"쿠폰은 받은 뒤 7일 안에 써야 합니다. {ONE_TIME_COUPONS}장이면 15분×{ONE_TIME_COUPONS} = "
                f"{ONE_TIME_COUPONS * 15 // 60}시간 {ONE_TIME_COUPONS * 15 % 60}분이라, 일주일에 쓸 수 있는 만큼만 완료하고 "
                "나머지 퀘스트는 아이템을 모아 둔 채 나중에 완료하는 편이 낫습니다. "
                "겨울 준비 퀘스트는 행복한 마을의 산타 카밀라·산타 피아·북극곰 푸치에게서 받습니다. "
                "NPC가 요구하는 아이템·몬스터의 종류와 개수는 공지에 없어 확인 중입니다. "
                "크리스마스의 축복(슬러쉬)과 경쿠를 함께 쓸 수 있는지도 아직 확인되지 않았습니다."
            ),
        },
        {
            "heading": "크리스마스 견장 · 전용 혼돈의 주문서",
            "table": {
                "headers": ["아이템", "얻는 곳", "기한"],
                "rows": [
                    ["크리스마스 견장 (STR / DEX / INT / LUK / 공격력 / 마력 중 선택)",
                     "클리프의 부탁(2시간마다) · 주말 이벤트", "2027-02-01 0시"],
                    ["크리스마스 견장 전용 혼돈의 주문서 60%",
                     "토르는 어디에?(30분마다) · 주말 이벤트", "2027-01-07 0시"],
                ],
            },
            "note": "견장은 기간제라 2월 1일 0시에 사라지고, 전용 혼줌은 이벤트 종료(1/7 0시)에 사라집니다. 혼줌은 견장에만 쓸 수 있으니 1월 7일 전에 다 바르세요. 종류별 기본 수치와 혼줌 결과 분포는 실측이 모이면 추가합니다.",
        },
        {
            "heading": "스노우보드 (공용 폴암)",
            "table": {
                "headers": ["아이템", "요구 레벨", "획득", "메모"],
                "rows": [
                    ["스카이 스노우보드", "-", "특정 몬스터 드롭", "영구 · 교환 가능"],
                    ["아쿠아 스노우보드", "12", "특정 몬스터 드롭", "영구 · 교환 가능"],
                    ["실버 스노우보드", "24", "특정 몬스터 드롭", "영구 · 교환 가능"],
                    ["골든 스노우보드", "36", "특정 몬스터 드롭", "영구 · 교환 가능"],
                    ["다크 스노우보드", "48", "특정 몬스터 드롭", "영구 · 교환 가능"],
                    ["블러드 스노우보드", "60", "특정 몬스터 드롭", "영구 · 교환 가능"],
                    ["메이플 스노우보드", "70", "특정 몬스터 드롭", "영구 · 교환 가능"],
                    ["슈퍼 스노우보드 (+치장)", "50", "북극곰 푸치의 슈퍼 스노우보드 (Lv.13~200, 1회)", "영구 · 교환 불가 · 푸치가 요구하는 아이템 모으기"],
                ],
            },
            "note": "드롭하는 몬스터와 확률, 푸치가 요구하는 아이템은 공지에 없어 확인 중입니다. 드롭은 이벤트 기간에만 나옵니다.",
        },
        {
            "heading": "행복한 마을 가는 법 · 이벤트 사냥터",
            "body": (
                "일부 마을의 루피에게 말을 걸면 행복한 마을로 이동합니다(패치노트에는 '루니'로 적혀 있습니다). "
                "마을의 양동이·나뭇가지·밀짚모자 눈사람은 크리스마스의 언덕(트리 꾸미기)으로 보내 줍니다. "
                "트리는 루디가 파는 장식이나 내 아이템을 드롭해서 꾸밉니다. 드롭한 아이템은 다른 사람이 줍지 못하고, 맵을 나가면 자동으로 회수됩니다. 캐시·교환 불가 아이템은 드롭할 수 없습니다. "
                "행복한 마을에서 퀘스트를 진행하면 이벤트 필드 '눈 덮인 숲'(눈 덮인 언덕 입구 ~ 눈덮인 숲)으로 가는 길이 열립니다."
            ),
            "table": {
                "headers": ["이벤트 몬스터", "레벨"],
                "rows": [[name, str(level)] for name, level in EVENT_MONSTERS],
            },
            "note": "몬스터 HP·경험치·드롭은 공지에 없습니다.",
        },
        {
            "heading": "아직 확인 중인 것",
            "body": (
                "· 겨울 준비 퀘스트 13개와 푸치 스노우보드 퀘스트에서 NPC가 요구하는 아이템·몬스터\n"
                "· '산타 카밀라의 시원한 특제 소다' 보상의 ??? 항목\n"
                "· 특제 소다 만들기 보상 3종이 모두 주어지는지, 그중 하나인지\n"
                "· 스노우보드를 드롭하는 몬스터\n"
                "· 크리스마스의 축복과 경험치 2배 쿠폰의 중복 적용\n"
                "· 견장 종류별 기본 수치와 전용 혼줌 결과"
            ),
            "note": "공식 공지에 없는 내용은 커뮤니티 실측이 확인되면 이 정리에 추가합니다.",
        },
    ],
    "links": [
        {"label": "공식 이벤트 공지", "url": EVENT_URL},
        {"label": "12/10 패치노트", "url": PATCH_URL},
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
