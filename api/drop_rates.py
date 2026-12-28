"""드롭 확률 표시 규칙 — 몬스터·아이템·맵 화면과 챗봇·비서가 같이 쓴다.

메이플랜드는 드롭 확률을 공개하지 않는다. 그래서 숫자마다 출처를 붙이고,
출처끼리 2배 넘게 다르면 범위로, 공식 패치로 바뀐 항목은 '패치 변경'으로 알린다.
"""
from __future__ import annotations

from typing import Any

SOURCE_LABELS = {
    "official": "공식", "community": "실측", "event": "이벤트", "mapledb": "메랜DB",
    "matip": "메팁DB", "itshim": "메랜닷컴", "maplekibun": "참고",
}

# mob_drops 별칭이 md 일 때 쓰는 공통 열
RATE_COLUMNS = """md.drop_rate, COALESCE(md.drop_rate_source, md.list_source) AS drop_rate_source,
                   (SELECT s.rate FROM mob_drop_sources s WHERE s.mob_id = md.mob_id AND s.item_id = md.item_id
                      AND s.source = 'matip' AND s.rate > 0 AND s.rate <= 1) AS matip_rate"""

_NOTICE = "https://maple.land/board/notices/"
_SNOWBOARDS = {1442012, 1442013, 1442014, 1442015, 1442016, 1442017, 1442030}


def _note(date: str, text: str, slug: str) -> dict[str, str]:
    return {"date": date, "text": text, "url": _NOTICE + slug}


# (조건, 안내) — 공지에 변경만 있고 새 수치는 없는 항목. 먼저 맞는 규칙 하나만 쓴다.
_PATCH_RULES = (
    (lambda m, i: i // 10000 == 238,
     _note("2026-07-31", "몬스터 카드 드롭률 전면 재조정", "pc10lgwlv6rbwmx2766kj7cx")),
    (lambda m, i: i in _SNOWBOARDS,
     _note("2026-12-10", "스노우보드 드롭률 하향", "xyff7eropzz5p8zi0wnx5pat")),
    (lambda m, i: m in (7130104, 6130208, 5120506) and i // 1000000 == 1,
     _note("2025-08-01", "캡틴 · 크루 · 비급의 장비 드롭률 하향", "jf748v1odwiomcbzszlbwfau")),
    (lambda m, i: m in (8190003, 8190004) and i // 10000 == 229,
     _note("2025-06-20", "스켈레곤 · 스켈로스의 마스터리북 드롭률 상향", "zf2nd9oclvwpm5hwjmclpkzb")),
    (lambda m, i: m in (8180000, 8180001) and i // 10000 in (148, 149),
     _note("2026-07-24", "그리프 · 마뇽의 해적 장비가 너무 자주 나오던 문제 수정", "s2hj2iam2upl57lbjayyxtt4")),
    (lambda m, i: 8200001 <= m <= 8200012 and i // 1000 in (4004, 4010, 4020),
     _note("2026-07-31", "시간의 신전 특정 원석류가 너무 적게 나오던 문제 수정 (대상 품목 미공개)", "pc10lgwlv6rbwmx2766kj7cx")),
    (lambda m, i: m == 9420540,
     _note("2026-12-10", "갤러페라 일부 아이템 드롭률 하향 (대상 품목 미공개)", "s44tubzjubo9a9hycv98hk5y")),
)


def patch_note(mob_id: int, item_id: int) -> dict[str, str] | None:
    return next((note for match, note in _PATCH_RULES if match(mob_id, item_id)), None)


def rate_range(rate: float | None, matip_rate: float | None) -> tuple[float, float] | None:
    """두 출처가 2배 넘게 다를 때만 (낮은 값, 높은 값)."""
    if not rate or not matip_rate:
        return None
    low, high = sorted((rate, matip_rate))
    return (low, high) if high > low * 2 * (1 + 1e-9) else None


def annotate(row: dict[str, Any], mob_id: int, item_id: int) -> dict[str, Any]:
    span = rate_range(row.get("drop_rate"), row.get("matip_rate")) if row.get("drop_rate_source") == "mapledb" else None
    row["rate_min"], row["rate_max"] = span or (None, None)
    row["patch_note"] = patch_note(mob_id, item_id)
    return row


def format_percent(rate: float) -> str:
    """0.0002% 같은 값이 0.00% 로 보이지 않게 유효숫자로 적는다."""
    percent = rate * 100
    text = f"{percent:.2f}" if percent >= 1 else f"{float(f'{percent:.3g}'):.8f}"
    return (text.rstrip("0").rstrip(".") if "." in text else text) + "%"


def rate_text(row: dict[str, Any], mob_id: int, item_id: int) -> str:
    """글로만 보여주는 곳(챗봇·비서)용: 확률 (출처) · 패치로 변경됨"""
    info = annotate(dict(row), mob_id, item_id)
    source = info.get("drop_rate_source")
    if info["rate_min"] is not None:
        text = f"{format_percent(info['rate_min'])}~{format_percent(info['rate_max'])} (메랜DB·메팁DB)"
    else:
        rate = info.get("drop_rate")
        text = format_percent(rate) if rate is not None else "확률 미상"
        if source in SOURCE_LABELS and not (rate is None and source == "community"):   # 세어 본 확률이 없는데 "실측"이라 쓰지 않는다
            text += f" ({SOURCE_LABELS[source]})"
    return text + (" · 패치로 변경됨" if info["patch_note"] else "")
