"""상세 페이지 링크 미리보기(OG) — 항목 이름·그림으로 1200x630 카드를 만든다.

- GET /api/og/meta/{kind}/{key}  → {title, description, image}  (web/lib/og.ts 가 메타 태그에 쓴다)
- GET /api/og/image/{kind}/{key} → PNG. 항목이 없거나 그림을 못 받아도 공통 카드를 200으로 돌려준다.

공개 상세 API와 같은 함수를 불러 같은 노출 규칙을 따른다. 길드 게시글 · 팀 공간 · 출품작은 여기서 다루지 않는다.
카드는 내용 해시로 data/icon_cache 에 저장하므로 이름이 바뀌면 새 주소가 되고, 외부 그림은 한 번만 받는다.
"""
import hashlib
import io
import json
import re
import time
import urllib.request
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from api.og_cards import ASSETS, RENDER_VERSION, Card, open_art, render
from api.routes import events, items, maps, mobs, npcs, quests, skills
from api.routes.icon_proxy import CACHE_DIR, _looks_like_image, load_icon
from api.routes.mapleland_reference import mapleland_name_kr_map

router = APIRouter()

ROOT = Path(__file__).resolve().parent.parent.parent
# 컨테이너는 web-standalone/public, 로컬 저장소는 web/public
PUBLIC_DIRS = (ROOT / "web-standalone" / "public", ROOT / "web" / "public")
ART_DIR = ASSETS / "og_art"

KINDS = {
    "item": "아이템 도감", "mob": "몬스터 도감", "map": "맵 정보", "npc": "NPC 도감",
    "quest": "퀘스트", "skill": "스킬 정보", "event": "이벤트 정리",
}
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,99}$")
FETCH_TIMEOUT = 4  # 카톡·디스코드 수집기가 기다려 주는 시간이 짧다
RETRY_AFTER = 600
_failed: dict[str, float] = {}  # 방금 실패한 외부 그림 → 다시 시도할 시각


def _kr(entity: dict) -> str:
    names = {n.get("source"): n.get("name_en") for n in entity.get("names_en") or []}
    return names.get("mapleland-current") or names.get("kms") or entity.get("name") or ""


def _join(*parts) -> str:
    return " · ".join(str(p) for p in parts if p)


def _describe(kind: str, key: str) -> dict:
    """제목 · 부제(카드) · 설명(메타) · 그림 후보. 없는 항목이면 HTTPException 이 난다."""
    if kind == "event":
        e = events.get_event(key)["event"]
        period = " ~ ".join(str(d)[:10] for d in (e.get("period_start"), e.get("period_end")) if d)
        tldr = [t for t in (e.get("content") or {}).get("tldr") or [] if isinstance(t, str)]
        return dict(title=e["title"], subtitle=_join(e.get("world"), period),
                    description=_join(period, *tldr[:2]) or "메이플랜드 이벤트 정리", art=["npc:9010000"], theme="snow")

    eid = int(key)
    if kind == "item":
        d = items.get_item(eid)
        it, ml = d["item"], d["item"].get("mapleland") or {}
        level = ml.get("level") if ml.get("level") is not None else it.get("level_req")
        sub = _join(ml.get("subcategory") or ml.get("category"), f"Lv.{level}" if level else None)
        drops = len(d.get("dropped_by") or [])
        return dict(title=ml.get("name_kr") or _kr(it), subtitle=_join(sub, f"드롭 몬스터 {drops}종" if drops else None),
                    description=_join(sub, f"드롭 몬스터 {drops}종" if drops else None, "옵션과 획득처 정보"),
                    art=[f"item:{eid}"], slot=True)
    if kind == "mob":
        d = mobs.get_mob(eid)
        m = d["mob"]
        stats = _join(f"Lv.{m['level']}" if m.get("level") else None, f"HP {m['hp']:,}" if m.get("hp") else None,
                      f"EXP {m['exp']:,}" if m.get("exp") else None)
        return dict(title=_kr(m), subtitle=stats or "메이플랜드 몬스터", description=_join(stats, "드롭 아이템과 출현 맵 정보"),
                    art=[f"mob:{eid}"], theme="boss" if m.get("is_boss") else "field", label="보스" if m.get("is_boss") else None)
    if kind == "map":
        d = maps.get_map(eid)
        m, found = d["map"], d.get("monsters") or []
        names = list(dict.fromkeys(x.get("mob_name_kr") or x.get("mob_name") for x in found))
        title = m.get("name_kr") or m.get("name")
        region = m.get("region_kr") if m.get("region_kr") != title else None
        shown = " · ".join(n for n in names[:3] if n)
        # 원작과 같은 번호가 다른 맵이면 원작 미니맵을 쓰지 않는다
        art = [] if m.get("original_data_conflict") else [f"map:{eid}"]
        return dict(title=title, subtitle=_join(region, shown) or "메이플랜드 맵 정보",
                    description=_join(region, f"출현 몬스터 {shown}" + (f" 외 {len(names) - 3}종" if len(names) > 3 else "") if shown else None,
                                      "포털 · NPC · 드롭 정보"),
                    art=art, fallback=[f"mob:{x['mob_id']}" for x in found[:2]], slot=True)
    if kind == "npc":
        n = npcs.get_npc(eid)["npc"]
        where = [x["name"].split(":", 1)[-1].strip() for x in n.get("locations") or []] or [n.get("map_name")]
        count = len(n.get("related_quests_detail") or [])
        return dict(title=_kr(n), subtitle=_join(*where[:2]) or "메이플랜드 NPC",
                    description=_join(*where[:2], f"관련 퀘스트 {count}개" if count else None, "NPC 위치와 정보"), art=[f"npc:{eid}"])
    if kind == "quest":
        q = quests.get_quest(eid)["quest"]
        sub = _join(f"Lv.{q['level_req']}" if q.get("level_req") else None, q.get("area"), q.get("quest_type"))
        return dict(title=q["name"], subtitle=sub, description=_join(sub, "수행 조건과 보상, 이어지는 퀘스트"),
                    art=_quest_npc(q.get("start_location")), fallback=["item:4220023"])
    s = skills.get_skill(eid)["skill"]
    sub = _join(s.get("job_class"), s.get("job_branch"), f"마스터 레벨 {s['master_level']}" if s.get("master_level") else None)
    return dict(title=s["skill_name"], subtitle=sub, description=_join(sub, "스킬 설명과 레벨별 효과"),
                art=[f"web:{(s.get('icon_path') or '').lstrip('/')}"], fallback=["item:2290084"], slot=True)


def _quest_npc(location: str | None) -> list[str]:
    """'헤네시스 · 리나' 처럼 적힌 시작 위치에서 NPC를 찾는다. 같은 이름이 여럿이면 쓰지 않는다."""
    if not location:
        return []
    parts = {p.strip() for p in re.split(r"[·,/()]", location) if p.strip()}
    hits = [i for i, name in mapleland_name_kr_map("npcs").items() if name in parts]
    return [f"npc:{hits[0]}"] if len(hits) == 1 else []


def _minimap(map_id: int) -> bytes | None:
    path = CACHE_DIR / f"minimap_{map_id}.png"
    if path.exists():
        return path.read_bytes()
    req = urllib.request.Request(f"https://maplestory.io/api/gms/92/map/{map_id}/minimap",
                                 headers={"User-Agent": "mapledb-icon-proxy/1.0"})
    with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT) as r:
        body = r.read(1_000_001)
    img = open_art(body) if len(body) <= 1_000_000 and _looks_like_image(body) else None
    if img is None:
        return None
    # 가로로 긴 마을 미니맵은 실처럼 가늘어지므로 가운데만 잘라 쓴다
    width = min(img.width, int(img.height * 1.4))
    left = (img.width - width) // 2
    buf = io.BytesIO()
    img.crop((left, 0, left + width, img.height)).save(buf, "PNG")
    path.write_bytes(buf.getvalue())
    return buf.getvalue()


def load_art(ref: str) -> bytes | None:
    """'mob:100100' · 'web:skill-icons/1.png' 같은 참조를 그림 바이트로. 실패하면 None."""
    kind, _, key = ref.partition(":")
    try:
        if kind == "web":
            for base in PUBLIC_DIRS:
                path = (base / key).resolve()
                if key and path.is_relative_to(base.resolve()) and path.is_file():
                    return path.read_bytes()
            return None
        local = ART_DIR / (f"{key}.png" if kind == "asset" else f"{kind}_{key}.png")
        if local.exists():
            return local.read_bytes()
        if kind == "asset" or _failed.get(ref, 0) > time.time():
            return None
        data = _minimap(int(key)) if kind == "map" else load_icon(kind, int(key), timeout=FETCH_TIMEOUT, tries=1)
    except Exception:
        data = None
    if data is None or open_art(data) is None:
        if len(_failed) > 5000:
            _failed.clear()
        _failed[ref] = time.time() + RETRY_AFTER
        return None
    return data


def _info(kind: str, key: str) -> dict:
    if kind not in KINDS or not (_SLUG_RE.match(key) if kind == "event" else re.fullmatch(r"\d{1,9}", key)):
        raise HTTPException(status_code=404, detail="Not found")
    try:
        info = _describe(kind, key)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Preview unavailable") from exc
    if not info.get("title"):
        raise HTTPException(status_code=404, detail="Not found")
    return info


def _digest(info: dict) -> str:
    return hashlib.sha1(json.dumps([RENDER_VERSION, info], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


@router.get("/og/meta/{kind}/{key}")
def og_meta(kind: str, key: str):
    info = _info(kind, key)
    return {"title": info["title"], "description": info["description"],
            "image": f"/api/og/image/{kind}/{key}?v={_digest(info)}"}


@router.get("/og/image/{kind}/{key}")
def og_image(kind: str, key: str):
    try:
        info = _info(kind, key)
    except HTTPException:
        info = None
    cache = CACHE_DIR / f"og_{_digest(info)}.png" if info else None
    if cache and cache.exists():
        return Response(cache.read_bytes(), media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})

    complete = False
    if info:
        slot = bool(info.get("slot"))
        art = [b for b in map(load_art, info["art"]) if b]
        complete = bool(art) or not info["art"]
        if not art:
            refs = info.get("fallback") or []
            art = [b for b in map(load_art, refs) if b]
            slot = bool(art) and refs[0].startswith("item:")
        if not art:
            art, slot = [load_art("asset:default")], False
        card = Card(title=info["title"], subtitle=info["subtitle"], label=info.get("label") or KINDS[kind],
                    theme=info.get("theme", "field"), art=art, slot=slot)
    else:
        card = Card(title=KINDS.get(kind, "추억길드 메랜DB"), subtitle="메이플랜드 정보를 한곳에서",
                    label="메이플랜드", theme="guild", art=[load_art("asset:default")])
    png = render(card)
    if cache and complete:
        try:
            cache.write_bytes(png)
        except OSError:
            pass
    # 그림을 못 받은 임시 카드는 오래 붙잡지 않게 한다
    return Response(png, media_type="image/png", headers={"Cache-Control": f"public, max-age={604800 if complete else 300}"})
