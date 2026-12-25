"""NPC routes"""
from fastapi import APIRouter, Query, HTTPException
from typing import Optional
import json

from crawler.db import get_connection
from api.routes.mapleland_reference import id_filter_sql, npc_records, require_mapleland_id, mapleland_name_kr_map

router = APIRouter()


@router.get("/npcs/filters")
def npc_filters():
    try:
        conn = get_connection()
    except Exception:
        return {"shop_count": 0}
    try:
        mapleland_filter = id_filter_sql("id", "npcs")
        conditions = ["is_shop=1"]
        if mapleland_filter:
            conditions.append(mapleland_filter)
        shop_count = conn.execute(f"SELECT COUNT(*) FROM npcs WHERE {' AND '.join(conditions)}").fetchone()[0]
        return {"shop_count": shop_count}
    finally:
        conn.close()


@router.get("/npcs")
def list_npcs(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=1000),
    is_shop: Optional[bool] = Query(default=None),
    q: Optional[str] = Query(default=None),
    mapleland_only: bool = Query(default=True),
):
    offset = (page - 1) * per_page
    conditions = []
    params: list = []

    if mapleland_only:
        mapleland_filter = id_filter_sql("id", "npcs")
        if mapleland_filter:
            conditions.append(mapleland_filter)

    if is_shop is not None:
        conditions.append("is_shop = ?")
        params.append(1 if is_shop else 0)
    if q:
        for token in q.split():
            conditions.append(
                "(REPLACE(name, ' ', '') LIKE ? OR id IN (SELECT entity_id FROM entity_names_en WHERE entity_type='npc' AND REPLACE(name_en, ' ', '') LIKE ?))"
            )
            params.extend([f"%{token}%", f"%{token}%"])

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    try:
        conn = get_connection()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")

    try:
        total = conn.execute(f"SELECT COUNT(*) FROM npcs {where}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM npcs {where} ORDER BY id LIMIT ? OFFSET ?",
            params + [per_page, offset],
        ).fetchall()
        results = []
        live_names = mapleland_name_kr_map("npcs")
        for row in rows:
            n = dict(row)
            kr = conn.execute(
                "SELECT name_en FROM entity_names_en WHERE entity_type='npc' AND entity_id=? AND source='kms'",
                (n["id"],),
            ).fetchone()
            n["name_kr"] = live_names.get(n["id"]) or (kr["name_en"] if kr else None)
            results.append(n)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Search unavailable") from exc
    finally:
        conn.close()

    return {"npcs": results, "total": total, "page": page, "per_page": per_page}


def quests_by_game_id(conn, game_ids: list) -> list[dict]:
    """게임 퀘스트 번호 → /quests/{id}로 열 수 있는 퀘스트.

    npcs.related_quests · mapledb_quests.quest_id 는 게임 번호이고 quests.id 는 이 DB의 순번이라 숫자로 바로 이을 수 없다.
    두 표에서 모두 하나뿐인 이름(띄어쓰기 무시)일 때만 잇고, 짝이 없거나 여럿이면 뺀다(잘못된 연결 방지).
    """
    def by_name(sql):
        out: dict[str, list] = {}
        for row in conn.execute(sql):
            out.setdefault("".join(row["name"].split()), []).append(row)
        return out

    site = by_name("SELECT id, name, level_req FROM quests")
    game_names = by_name("SELECT quest_id, name FROM mapledb_quests")
    linked = {rows[0]["quest_id"]: dict(site[name][0]) for name, rows in game_names.items()
              if len(rows) == 1 and len(site.get(name, ())) == 1}
    return [{**linked[q], "name": linked[q]["name"].strip()} for q in dict.fromkeys(game_ids) if q in linked]


@router.get("/npcs/{npc_id}")
def get_npc(npc_id: int):
    if not require_mapleland_id(npc_id, "npcs"):
        raise HTTPException(status_code=404, detail="NPC not found")

    try:
        conn = get_connection()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")

    try:
        row = conn.execute("SELECT * FROM npcs WHERE id = ?", (npc_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="NPC not found")
        npc = dict(row)

        # 영문명
        en_rows = conn.execute(
            "SELECT name_en, source FROM entity_names_en WHERE entity_type = 'npc' AND entity_id = ?",
            (npc_id,),
        ).fetchall()
        npc["names_en"] = [dict(r) for r in en_rows]
        live_name_kr = mapleland_name_kr_map("npcs").get(npc_id)
        if live_name_kr:
            npc["names_en"] = [
                *[row for row in npc["names_en"] if row.get("source") != "mapleland-current"],
                {"name_en": live_name_kr, "source": "mapleland-current"},
            ]

        record = npc_records().get(npc_id, {})
        map_names = mapleland_name_kr_map("maps")
        npc["locations"] = [{"map_id": m, "name": map_names[m]} for m in record.get("map_ids", ()) if m in map_names]
        npc["description"] = npc.get("description") or record.get("note")

        # Related quests
        related_quests_raw = npc.get("related_quests")
        if related_quests_raw:
            try:
                quest_ids = json.loads(related_quests_raw)
                if isinstance(quest_ids, list):
                    npc["related_quests_detail"] = quests_by_game_id(conn, quest_ids)[:20]
            except Exception:
                npc["related_quests_detail"] = []
        else:
            npc["related_quests_detail"] = []
    finally:
        conn.close()

    return {"npc": npc}
