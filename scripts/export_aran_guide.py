#!/usr/bin/env python3
"""DB → web/data/aranGuide.json (/aran 페이지의 스킬 · 마스터리북 · 퀘스트 · 몬스터 표).

표를 손으로 베끼지 않고 DB에서 뽑는다. 출시 후 수치를 고치면 다시 실행한다.
사용: .venv/bin/python scripts/export_aran_guide.py   (tests/test_aran_data.py 가 동기화를 검사)
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.patch_20261223_aran import BOOK_DROPS, GEAR, MAPS, MOBS, OFFICIAL, SKILL_BOOKS, SKILLS  # noqa: E402

OUT = ROOT / "web" / "data" / "aranGuide.json"
FIELD_MOBS = (100130, 100131, 100132, 100133, 100134)
EQUIP = [i for i in GEAR if i // 10000 in (104, 106, 111, 144)]


def build(conn) -> dict:
    ref = json.loads((ROOT / "data" / "mapleland_reference.json").read_text(encoding="utf-8"))["entities"]
    mob_names = {r["id"]: r["name_kr"] for r in ref["mobs"]["records"]}
    skill_ids = {r[0]: r[1] for r in conn.execute("SELECT skill_name, id FROM skills WHERE job_class='아란'")}
    skills = []
    for sid, (name, kind, desc, *_rest) in SKILLS.items():
        branch, master, levels = conn.execute(
            "SELECT job_branch, master_level, level_data FROM skills WHERE id=?", (skill_ids[name],)).fetchone()
        skills.append({"id": skill_ids[name], "icon": sid, "branch": branch, "name": name, "kind": kind, "master": master,
                       "description": desc, "effect": json.loads(levels)[-1]["effect"],
                       "adjusted": OFFICIAL[sid][1] if sid in OFFICIAL else None})
    item_name = lambda i: conn.execute(  # noqa: E731
        "SELECT name_en FROM entity_names_en WHERE entity_type='item' AND entity_id=? AND source='kms'", (i,)).fetchone()[0]
    books = []
    for iid in [*sorted(SKILL_BOOKS), *sorted(set(BOOK_DROPS) - set(SKILL_BOOKS))]:
        drops = [{"id": m, "name": mob_names.get(m) or str(m), "confirmed": m in BOOK_DROPS[iid]}
                 for (m,) in conn.execute("SELECT DISTINCT mob_id FROM mob_drops WHERE item_id=? ORDER BY mob_id", (iid,))
                 if m in BOOK_DROPS[iid] or m in mob_names]
        books.append({"id": iid, "name": item_name(iid), "drops": sorted(drops, key=lambda d: not d["confirmed"])})
    quests = [dict(zip(("id", "name", "level", "npc", "conditions", "exp", "reward", "chain"), (
        r[0], r[1], r[2], r[3], json.loads(r[4]), r[5], " · ".join(filter(None, r[6:8])), r[8] or r[1])))
        for r in conn.execute("""SELECT id, name, level_req, start_location, quest_conditions, exp_reward, item_reward, extra_reward,
                                 chain_parent FROM quests WHERE category='아란' ORDER BY id""")]
    mobs = [{"id": i, "name": mob_names[i], "level": lv, "hp": hp, "exp": exp} for i, lv, hp, exp in conn.execute(
        f"SELECT id, level, hp, exp FROM mobs WHERE id IN ({','.join('?' * (len(MOBS) + len(FIELD_MOBS)))}) ORDER BY level, id",
        [*FIELD_MOBS, *MOBS])]
    gear = [{"id": i, "name": GEAR[i], "level": lv, "stats": json.loads(st or "{}")} for i, lv, st in conn.execute(
        f"SELECT id, level_req, stats FROM items WHERE id IN ({','.join('?' * len(EQUIP))}) ORDER BY id DESC", EQUIP)]
    maps = [{"id": i, "region": region, "name": name} for i, (region, name) in MAPS.items()]
    return {"skills": skills, "books": books, "quests": quests, "mobs": mobs, "gear": gear, "maps": maps}


def main():
    conn = sqlite3.connect(f"file:{ROOT / 'data' / 'maple.db'}?mode=ro", uri=True)
    data = build(conn)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({k: len(v) for k, v in data.items()})


if __name__ == "__main__":
    main()
