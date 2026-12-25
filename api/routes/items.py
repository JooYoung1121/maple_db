"""Item routes"""
from functools import lru_cache
from pathlib import Path
import json
from fastapi import APIRouter, Query, HTTPException
from typing import Optional

from crawler.db import get_connection
from crawler.catalog_data import equipment_notes
from api.routes.mapleland_reference import id_filter_sql, require_mapleland_id
from crawler.item_sources import load_source_records, normalize_override, resolve

router = APIRouter()

EQUIPMENT_CATEGORIES = ("Armor", "Accessory", "One-Handed Weapon", "Two-Handed Weapon", "Weapon")
COMMON_JOB_SQL = "COALESCE(job_req, '') IN ('', '공용', 'All', 'Beginner')"
JOB_NAMES = {"Warrior": "전사", "Magician": "마법사", "Bowman": "궁수", "Thief": "도적", "Pirate": "해적"}



@router.get("/items/filters")
def item_filters():
    try:
        conn = get_connection()
    except Exception:
        return {"categories": [], "subcategories": [], "jobs": []}
    try:
        mapleland_filter = id_filter_sql("id", "items")
        where = "WHERE COALESCE(is_hidden, 0) = 0"
        if mapleland_filter:
            where += f" AND {mapleland_filter}"
        prefix = f"{where} AND" if where else "WHERE"
        cats = conn.execute(
            f"SELECT DISTINCT category FROM items {prefix} category IS NOT NULL AND category != '' ORDER BY category"
        ).fetchall()
        subcats = conn.execute(
            f"SELECT DISTINCT subcategory FROM items {prefix} subcategory IS NOT NULL AND subcategory != '' ORDER BY subcategory"
        ).fetchall()
        jobs = conn.execute(
            f"SELECT DISTINCT job_req FROM items {prefix} job_req IS NOT NULL AND job_req != '' ORDER BY job_req"
        ).fetchall()
        return {
            "categories": [r["category"] for r in cats],
            "subcategories": [r["subcategory"] for r in subcats],
            "jobs": [r["job_req"] for r in jobs],
            "subcategories_by_category": {
                r["category"]: [s["subcategory"] for s in conn.execute(
                    f"SELECT DISTINCT subcategory FROM items {prefix} category = ? AND subcategory IS NOT NULL AND subcategory != '' ORDER BY subcategory",
                    (r["category"],),
                )] for r in cats
            },
        }
    finally:
        conn.close()


@router.get("/items/categories")
def list_item_categories():
    """아이템 카테고리 목록 반환."""
    try:
        conn = get_connection()
    except Exception:
        return {"categories": []}
    try:
        mapleland_filter = id_filter_sql("id", "items")
        conditions = ["category IS NOT NULL", "category != ''", "COALESCE(is_hidden, 0) = 0"]
        if mapleland_filter:
            conditions.insert(0, mapleland_filter)
        rows = conn.execute(
            f"SELECT category, COUNT(*) as count FROM items WHERE {' AND '.join(conditions)} GROUP BY category ORDER BY count DESC"
        ).fetchall()
        return {"categories": [{"name": r["category"], "count": r["count"]} for r in rows]}
    finally:
        conn.close()


INVENTORY_RANGES = {
    "equip": (1_000_000, 2_000_000),
    "use": (2_000_000, 3_000_000),
    "setup": (3_000_000, 4_000_000),
    "etc": (4_000_000, 5_000_000),
    "cash": (5_000_000, 6_000_000),
}


@router.get("/items")
def list_items(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    category: Optional[str] = Query(default=None),
    subcategory: Optional[str] = Query(default=None),
    level_min: Optional[int] = Query(default=None, ge=0),
    level_max: Optional[int] = Query(default=None, ge=0),
    job: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    sort: Optional[str] = Query(default=None),
    mapleland_only: bool = Query(default=True),
    equipment_only: bool = Query(default=False),
    include_common: bool = Query(default=True),
    with_mapleland: bool = Query(default=False, description="각 아이템에 메랜 현행 수치(병합 결과 요약)를 붙인다 — 장비 세팅 시뮬레이터용"),
    inv: Optional[str] = Query(default=None, description="인벤토리 탭: equip · use · setup · etc · cash (아이템 ID 앞자리)"),
):
    offset = (page - 1) * per_page
    conditions = ["COALESCE(is_hidden, 0) = 0"]
    params: list = []

    if mapleland_only:
        mapleland_filter = id_filter_sql("id", "items")
        if mapleland_filter:
            conditions.append(mapleland_filter)

    if level_min is not None and level_max is not None and level_min > level_max:
        raise HTTPException(status_code=422, detail="최소 레벨은 최대 레벨보다 클 수 없습니다")
    if equipment_only:
        conditions.append("category IN (" + ",".join("?" for _ in EQUIPMENT_CATEGORIES) + ")")
        params.extend(EQUIPMENT_CATEGORIES)

    if category:
        if "," in category:
            cats = [c.strip() for c in category.split(",") if c.strip()]
            placeholders = ",".join("?" * len(cats))
            conditions.append(f"category IN ({placeholders})")
            params.extend(cats)
        else:
            conditions.append("category = ?")
            params.append(category)
    if inv:
        # 메이플 아이템 ID 첫 자리가 인벤토리 탭이다: 1 장비 · 2 소비 · 3 설치 · 4 기타 · 5 캐시
        if inv not in INVENTORY_RANGES:
            raise HTTPException(status_code=422, detail="inv는 equip · use · setup · etc · cash 중 하나입니다")
        lo, hi = INVENTORY_RANGES[inv]
        conditions.append("id >= ? AND id < ?")
        params.extend([lo, hi])
    if subcategory:
        conditions.append("subcategory = ?")
        params.append(subcategory)
    if level_min is not None:
        conditions.append("level_req >= ?")
        params.append(level_min)
    if level_max is not None:
        conditions.append("level_req <= ?")
        params.append(level_max)
    if job:
        if job in ("공용", "common"):
            conditions.append(COMMON_JOB_SQL)
        else:
            job_name = JOB_NAMES.get(job, job)
            job_condition = "('/' || COALESCE(job_req, '') || '/') LIKE ?"
            conditions.append(f"({job_condition} OR {COMMON_JOB_SQL})" if include_common else job_condition)
            params.append(f"%/{job_name}/%")
    if q:
        # 공백 차이를 무시하고 토큰별 AND 매칭 ("자쿰 투구" → "자쿰의 투구")
        for token in q.split() or [q]:
            needle = f"%{token.replace(' ', '')}%"
            conditions.append(
                "(REPLACE(name, ' ', '') LIKE ?"
                " OR id IN (SELECT entity_id FROM entity_names_en"
                " WHERE entity_type='item' AND REPLACE(name_en, ' ', '') LIKE ?))"
            )
            params.append(needle)
            params.append(needle)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    try:
        conn = get_connection()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")

    try:
        total = conn.execute(f"SELECT COUNT(*) FROM items {where}", params).fetchone()[0]
        valid_sorts = {
            "level_asc": "level_req ASC, id ASC",
            "level_desc": "level_req DESC, id ASC",
            "name_asc": "COALESCE((SELECT name_en FROM entity_names_en WHERE entity_type='item' AND entity_id=items.id ORDER BY CASE source WHEN 'mapleland-current' THEN 0 WHEN 'kms' THEN 1 ELSE 2 END LIMIT 1), name) ASC, id ASC",
            "name_desc": "name DESC",
        }
        order = valid_sorts.get(sort or "", "id")
        # 원작 아이템까지 볼 때는 메랜 도감에 있는 아이템을 먼저 보여 준다
        catalog_filter = None if mapleland_only else id_filter_sql("id", "items")
        if catalog_filter:
            order = f"({catalog_filter}) DESC, {order}"
        rows = conn.execute(
            f"SELECT * FROM items {where} ORDER BY {order} LIMIT ? OFFSET ?",
            params + [per_page, offset],
        ).fetchall()
        # Fetch drop sources once for the current page, respecting the live mob scope.
        drops_by_item = {}
        if rows:
            mob_scope = id_filter_sql("m.id", "mobs")
            scope = f" AND {mob_scope}" if mob_scope else ""
            ids = [row["id"] for row in rows]
            drop_rows = conn.execute(
                f"""SELECT md.item_id, m.id AS mob_id, m.name AS mob_name, m.level,
                    (SELECT name_en FROM entity_names_en WHERE entity_type='mob' AND entity_id=m.id
                     ORDER BY CASE source WHEN 'mapleland-current' THEN 0 WHEN 'kms' THEN 1 ELSE 2 END LIMIT 1) AS mob_name_kr
                    FROM mob_drops md JOIN mobs m ON m.id=md.mob_id
                    WHERE md.item_id IN ({','.join('?' for _ in ids)}) AND COALESCE(m.is_hidden,0)=0{scope}
                    ORDER BY m.level, m.id""", ids,
            ).fetchall()
            for drop in drop_rows:
                drops_by_item.setdefault(drop["item_id"], []).append(dict(drop))
        results = []
        for row in rows:
            item = dict(row)
            kr = conn.execute(
                """SELECT name_en FROM entity_names_en
                   WHERE entity_type='item' AND entity_id=?
                   ORDER BY CASE source WHEN 'mapleland-current' THEN 0 WHEN 'kms' THEN 1 ELSE 2 END
                   LIMIT 1""",
                (item["id"],),
            ).fetchone()
            item["name_kr"] = kr["name_en"] if kr else None
            item["in_mapleland"] = require_mapleland_id(item["id"], "items")
            drops = drops_by_item.get(item["id"], [])
            item["drop_count"] = len(drops)
            item["drop_sources"] = drops[:3]
            item["catalog_notes"] = equipment_notes().get(str(item["id"]))
            if with_mapleland:
                item["mapleland_stats"] = _mapleland_flat(conn, item)
            results.append(item)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Search unavailable") from exc
    finally:
        conn.close()

    return {"items": results, "total": total, "page": page, "per_page": per_page}


# ── 메이플랜드 현행 수치 — 다중 출처 병합 (item_source_stats: 메팁 · 로그지지 · mapledb 스냅샷 + 운영자 오버라이드) ──
_OVERRIDES_PATH = Path(__file__).resolve().parents[2] / "data" / "mapleland_overrides.json"


@lru_cache(maxsize=1)
def _override_items() -> dict[str, dict]:
    try:
        payload = json.loads(_OVERRIDES_PATH.read_text(encoding="utf-8"))
        return {k: v for k, v in (payload.get("items") or {}).items() if isinstance(v, dict)}
    except Exception:
        return {}


def _mapleland_block(conn, item: dict) -> dict | None:
    """상세 응답의 item.mapleland — crawler/item_sources.resolve 결과(+ 출처 메타). 출처가 하나도 없으면 None."""
    records = load_source_records(conn, item["id"])
    entry = _override_items().get(str(item["id"]))
    note = str(entry.get("source_note") or "") if entry else ""
    if entry:
        ov = normalize_override(item["id"], entry)
        if ov:
            records["override"] = ov
    if not records:
        return {"resolved": None, "override_note": note or None} if note else None
    try:
        original = json.loads(item.get("stats") or "{}") if item.get("stats") else {}
    except Exception:
        original = {}
    resolved = resolve(records, original)
    if resolved is None:
        return None
    # 수치(stats) 없이 공격속도만 공식 공지로 확정된 항목
    if entry and entry.get("attack_speed"):
        resolved["attack_speed"] = str(entry["attack_speed"])
    resolved["override_note"] = note or None
    resolved["fetched_at"] = {s: records[s].get("fetched_at") for s in resolved["sources_used"] if records[s].get("fetched_at")}
    return resolved


def _mapleland_flat(conn, item: dict) -> dict | None:
    """목록용 요약: 병합된 옵션 + 요구 스탯을 items.stats 와 같은 키(incSTR · reqSTR …)로. 출처가 없으면 None."""
    block = _mapleland_block(conn, item)
    if not block or block.get("resolved", True) is None:
        return None
    try:
        original = json.loads(item.get("stats") or "{}")
    except Exception:
        original = {}
    req = block.get("req") or {}
    stats = {line["key"]: line["value"] for line in block["stats"]}
    # 요구 스탯은 출처가 주면 그 값, 아니면 원작 값
    for key in ("STR", "DEX", "INT", "LUK", "POP"):
        value = req.get(key) if req else original.get(f"req{key}")
        if value:
            stats[f"req{key}"] = value
    return {"stats": stats, "level": block.get("level"), "tuc": block.get("tuc")}


@router.get("/items/{item_id}")
def get_item(item_id: int, original: bool = False):
    """original=true 면 메랜 도감에 없는 원작 아이템도 돌려준다(in_mapleland=false). 숨긴 아이템은 제외."""
    in_mapleland = require_mapleland_id(item_id, "items")
    if not in_mapleland and not original:
        raise HTTPException(status_code=404, detail="Item not found")

    try:
        conn = get_connection()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")

    try:
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        if row is None or (not in_mapleland and row["is_hidden"]):
            raise HTTPException(status_code=404, detail="Item not found")

        item = dict(row)
        item["in_mapleland"] = in_mapleland
        item["catalog_notes"] = equipment_notes().get(str(item_id))
        item["mapleland"] = _mapleland_block(conn, item)

        # 영문명
        en_rows = conn.execute(
            "SELECT name_en, source FROM entity_names_en WHERE entity_type = 'item' AND entity_id = ?",
            (item_id,),
        ).fetchall()
        item["names_en"] = [dict(r) for r in en_rows]

        # Mobs that drop this item
        mob_filter = id_filter_sql("m.id", "mobs")
        # 숨긴 복제 개체(카니발 9500xxx 등)는 드롭 몬스터에서 제외 — 드롭은 정본으로 합쳐져 있다
        drop_conditions = ["md.item_id = ?", "COALESCE(m.is_hidden, 0) = 0"]
        if mob_filter:
            drop_conditions.append(mob_filter)
        drop_rows = conn.execute(
            f"""
            SELECT m.id as mob_id, m.name as mob_name, m.level, m.is_boss, m.icon_url, md.drop_rate,
                   COALESCE(md.drop_rate_source, md.list_source) AS drop_rate_source,
                   (SELECT name_en FROM entity_names_en
                    WHERE entity_type='mob' AND entity_id=m.id AND source='kms') as mob_name_kr,
                   (SELECT s.rate FROM mob_drop_sources s WHERE s.mob_id = md.mob_id AND s.item_id = md.item_id AND s.source = 'matip'
                      AND s.rate > 0 AND s.rate <= 1) AS matip_rate,
                   (SELECT s.rate FROM mob_drop_sources s WHERE s.mob_id = md.mob_id AND s.item_id = md.item_id AND s.source = 'maplekibun'
                      AND s.rate > 0 AND s.rate <= 1) AS kibun_rate,
                   (md.list_source = 'matip') AS unverified
            FROM mob_drops md
            JOIN mobs m ON m.id = md.mob_id
            WHERE {' AND '.join(drop_conditions)}
            ORDER BY (md.list_source = 'matip'), m.level
            """,
            (item_id,),
        ).fetchall()
        dropped_by = [dict(r) for r in drop_rows]
        mob_ids = [mob["mob_id"] for mob in dropped_by]
        spawn_map: dict[int, list[dict]] = {mob_id: [] for mob_id in mob_ids}
        if mob_ids:
            placeholders = ",".join("?" for _ in mob_ids)
            map_filter = id_filter_sql("mp.id", "maps")
            map_condition = f"AND {map_filter}" if map_filter else ""
            spawn_rows = conn.execute(
                f"""
                SELECT
                    ms.mob_id,
                    mp.id AS map_id,
                    mp.name AS map_name,
                    ms.map_name AS spawn_name,
                    (SELECT name_en FROM entity_names_en
                     WHERE entity_type='map' AND entity_id=mp.id AND source='kms') AS map_name_kr
                FROM mob_spawns ms
                JOIN maps mp ON mp.id = ms.map_id
                WHERE ms.mob_id IN ({placeholders})
                  {map_condition}
                ORDER BY ms.mob_id, mp.id
                """,
                mob_ids,
            ).fetchall()
            for spawn in spawn_rows:
                spawn_map.setdefault(spawn["mob_id"], []).append(dict(spawn))
        for mob in dropped_by:
            mob["spawn_maps"] = spawn_map.get(mob["mob_id"], [])
    finally:
        conn.close()

    return {"item": item, "dropped_by": dropped_by}
