"""데이터 수정 제안 — 검사 · 승인 · 되돌리기 · 배포 뒤 다시 입히기. 실제 DB 사본을 메모리에 올려 쓴다."""
import json
import sqlite3
from pathlib import Path

import pytest

from api import data_edits as de

ROOT = Path(__file__).resolve().parents[1]
MOB, ITEM = 100100, 1002001          # 달팽이 · 메탈 기어
WHY = {"evidence_type": "ingame", "evidence": "2026-12-28 1채널에서 몬스터북 화면으로 확인"}


@pytest.fixture
def conn():
    source = sqlite3.connect(f"file:{ROOT / 'data' / 'maple.db'}?mode=ro", uri=True)
    c = sqlite3.connect(":memory:")
    for table in ("mobs", "items", "mob_drops", "mob_drop_sources", "item_source_stats", "entity_names_en"):
        c.execute(source.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()[0])
        where = "" if table in ("mobs", "mob_drops") else {
            "items": " WHERE id < 1003000 OR id IN (4000019, 4000000)", "entity_names_en": " WHERE entity_id IN (100100, 1002001, 4000019)",
            "item_source_stats": " WHERE item_id = 1002001", "mob_drop_sources": " WHERE mob_id = 100100"}[table]
        rows = source.execute(f"SELECT * FROM {table}{where}").fetchall()
        c.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})", rows)
    source.close()
    c.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, guild_member INTEGER, guild_nick TEXT, global_name TEXT, username TEXT)")
    c.executemany("INSERT INTO users VALUES (?,?,?,NULL,'u')", [(1, 1, "길드원"), (2, 1, "둘째"), (9, 0, "외부인")])
    c.commit()
    c.row_factory = sqlite3.Row
    de.ensure_tables(c)
    yield c
    c.close()


def err(fn, *a, **k):
    with pytest.raises(de.EditError) as e:
        fn(*a, **k)
    return e.value.status


def hp(conn):
    return conn.execute("SELECT hp FROM mobs WHERE id=?", (MOB,)).fetchone()[0]


def mob(conn, uid=1, **changes):
    return de.submit(conn, uid, {"kind": "mob_stats", "id": MOB, "changes": changes, **WHY})["id"]


def drop_row(conn, item_id=4000019):
    return de._read(conn, "drop", f"{MOB}:{item_id}", "row")


def test_only_guild_members_and_only_owner(conn):
    data = {"kind": "mob_stats", "id": MOB, "changes": {"hp": 9}, **WHY}
    assert err(de.submit, conn, None, data) == 401
    assert err(de.submit, conn, 9, data) == 403
    pid = mob(conn, hp=9)
    assert err(de.withdraw, conn, 2, pid) == 404
    assert err(de.attach_image, conn, 2, pid, b"\xff\xd8\xff") == 404
    assert err(de.image, conn, pid, 2) == 404


def test_bad_values_are_refused(conn):
    before = hp(conn)
    for changes in ({}, {"hp": before}, {"hp": 0}, {"hp": 1.5}, {"hp": True}, {"hp": "많음"}, {"name": 3}, {"is_hidden": 1}, {"hp; DROP TABLE mobs": 1}):
        assert err(mob, conn, **changes) in (400, 409)
    assert err(de.submit, conn, 1, {"kind": "mob_stats", "id": 1, "changes": {"hp": 9}, **WHY}) == 404
    ok = {"kind": "mob_stats", "id": MOB, "changes": {"hp": 9}}
    assert err(de.submit, conn, 1, {**ok, "evidence_type": "ingame", "evidence": "그냥"}) == 400
    assert err(de.submit, conn, 1, {**ok, "evidence_type": "notice", "evidence": WHY["evidence"]}) == 400
    for url in ("javascript:alert(1)", "https://", "http://[", "ftp://a.b/c"):
        assert err(de.submit, conn, 1, {**ok, **WHY, "evidence_url": url}) == 400
    assert conn.execute("SELECT COUNT(*) FROM data_proposals").fetchone()[0] == 0


def test_nothing_changes_until_approved_and_revert_restores(conn):
    before = hp(conn)
    pid = mob(conn, hp=before + 1)
    assert hp(conn) == before
    assert err(mob, conn, 2, hp=before + 1) == 409          # 같은 제안
    de.decide(conn, pid, "approve")
    assert hp(conn) == before + 1
    assert err(de.decide, conn, pid, "approve") == 409      # 두 번 누름
    assert de.decide(conn, pid, "revert")["status"] == "reverted"
    assert hp(conn) == before


def test_reject_and_withdraw_never_write(conn):
    before = hp(conn)
    a, b = mob(conn, hp=before + 1), mob(conn, 2, hp=before + 2)
    assert de.decide(conn, a, "reject", "근거 부족")["note"] == "근거 부족"
    assert de.withdraw(conn, 2, b)["status"] == "withdrawn"
    assert err(de.decide, conn, b, "approve") == 409
    assert hp(conn) == before


def test_stale_proposal_is_not_applied_halfway(conn):
    before = dict(conn.execute("SELECT hp, exp FROM mobs WHERE id=?", (MOB,)).fetchone())
    a = mob(conn, exp=before["exp"] + 1, hp=before["hp"] + 1)
    b = mob(conn, 2, hp=before["hp"] + 5)
    de.decide(conn, b, "approve")
    assert de.admin_list(conn)["proposals"][0]["stale"] is True
    assert err(de.decide, conn, a, "approve") == 409
    assert conn.execute("SELECT exp FROM mobs WHERE id=?", (MOB,)).fetchone()[0] == before["exp"]


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_reverting_stacked_edits_in_any_order_restores_base(conn, order):
    before = hp(conn)
    ids = []
    for add in (1, 2):
        ids.append(mob(conn, hp=before + add))
        de.decide(conn, ids[-1], "approve")
    de.decide(conn, ids[order[0]], "revert")
    assert hp(conn) == before + (2 if order[0] == 0 else 1)
    de.decide(conn, ids[order[1]], "revert")
    assert hp(conn) == before


def test_deploy_resets_then_reapplies(conn):
    before = hp(conn)
    pid = mob(conn, hp=before + 7)
    de.decide(conn, pid, "approve")
    drop = de.submit(conn, 1, {"kind": "drop_remove", "mob_id": MOB, "item_id": 4000019, **WHY})
    seed_row = drop_row(conn)
    de.decide(conn, drop["id"], "approve")
    assert drop_row(conn) is None
    assert de.apply_all(conn) == {"applied": 0, "kept": 2, "conflict": 0}
    # 배포: 시드 값으로 돌아감
    conn.execute("UPDATE mobs SET hp=? WHERE id=?", (before, MOB))
    de._write(conn, "drop", f"{MOB}:4000019", "row", seed_row)
    conn.commit()
    assert de.apply_all(conn) == {"applied": 2, "kept": 0, "conflict": 0}
    assert hp(conn) == before + 7 and drop_row(conn) is None
    de.decide(conn, drop["id"], "revert")
    assert drop_row(conn) == seed_row


def test_newer_seed_wins_until_admin_decides(conn):
    before = hp(conn)
    pid = mob(conn, hp=before + 7)
    de.decide(conn, pid, "approve")
    conn.execute("UPDATE mobs SET hp=? WHERE id=?", (before + 100, MOB))     # 패치로 원본이 바뀐 배포
    conn.commit()
    assert de.apply_all(conn)["conflict"] == 1
    assert hp(conn) == before + 100
    shown = de.admin_list(conn, "conflict")["proposals"][0]
    assert shown["conflict_lines"][0]["old"] == f"{before + 100:,}"
    de.decide(conn, pid, "reapply")
    assert hp(conn) == before + 7
    de.decide(conn, pid, "revert")
    assert hp(conn) == before + 100


def test_reverting_a_conflict_keeps_new_seed(conn):
    before = hp(conn)
    pid = mob(conn, hp=before + 7)
    de.decide(conn, pid, "approve")
    conn.execute("UPDATE mobs SET hp=? WHERE id=?", (before + 100, MOB))
    conn.commit()
    de.apply_all(conn)
    de.decide(conn, pid, "revert")
    assert hp(conn) == before + 100
    assert de.apply_all(conn) == {"applied": 0, "kept": 0, "conflict": 0}


def test_drop_add_and_measured_rate(conn):
    base = {"mob_id": MOB, "item_id": 4000000, **WHY}
    conn.execute("DELETE FROM mob_drops WHERE mob_id=? AND item_id=4000000", (MOB,))
    conn.commit()
    assert err(de.submit, conn, 1, {"kind": "drop_rate", "kills": 500, "drops": 5, **base}) == 404
    add = de.submit(conn, 1, {"kind": "drop_add", **base})
    de.decide(conn, add["id"], "approve")
    assert drop_row(conn, 4000000)["drop_rate"] is None
    for kills, drops in ((None, None), (50, 5), (500, 0), (500, 501)):
        assert err(de.submit, conn, 1, {"kind": "drop_rate", "kills": kills, "drops": drops, **base}) == 400
    rate = de.submit(conn, 1, {"kind": "drop_rate", "kills": 1000, "drops": 20, **base})
    de.decide(conn, rate["id"], "approve")
    assert drop_row(conn, 4000000)["drop_rate"] == 0.02
    # 표본이 더 작은 기록으로는 바꾸지 않는다
    assert err(de.submit, conn, 2, {"kind": "drop_rate", "kills": 900, "drops": 40, **base}) == 409


def test_community_rows_from_seed_are_protected(conn):
    conn.execute("UPDATE mob_drops SET drop_rate=0.5, drop_rate_source='community' WHERE mob_id=? AND item_id=4000019", (MOB,))
    conn.commit()
    base = {"mob_id": MOB, "item_id": 4000019, **WHY}
    assert err(de.submit, conn, 1, {"kind": "drop_rate", "kills": 99999, "drops": 5, **base}) == 409
    assert err(de.submit, conn, 1, {"kind": "drop_remove", **base}) == 409


def test_item_overlay_shows_and_reverts(conn):
    before = de._item_values(de._item_block(conn, ITEM, True))
    p = de.submit(conn, 1, {"kind": "item_stats", "id": ITEM, "changes": {"incSTR": 3, "incPDD": 0, "level": 16, "reqDEX": 5}, **WHY})
    de.decide(conn, p["id"], "approve")
    block = de._item_block(conn, ITEM, True)
    after = de._item_values(block)
    assert (after["incSTR"], after["incPDD"], after["level"], after["reqDEX"]) == (3, 0, 16, 5)
    assert next(line for line in block["stats"] if line["key"] == "incSTR")["source"] == "guild"
    assert de.apply_all(conn)["conflict"] == 0
    assert de._item_values(de._item_block(conn, ITEM, True)) == after
    de.decide(conn, p["id"], "revert")
    assert de._item_values(de._item_block(conn, ITEM, True)) == before


def test_pending_limit(conn, monkeypatch):
    monkeypatch.setattr(de, "MAX_PENDING", 1)
    mob(conn, hp=hp(conn) + 1)
    assert err(mob, conn, hp=hp(conn) + 2) == 429


def test_image_only_while_pending(conn):
    pid = mob(conn, hp=hp(conn) + 1)
    assert err(de.attach_image, conn, 1, pid, b"<svg/>") == 400
    assert de.attach_image(conn, 1, pid, b"\xff\xd8\xff123")["has_image"] is True
    assert de.image(conn, pid, 1) == (b"\xff\xd8\xff123", "image/jpeg") == de.image(conn, pid, admin=True)
    de.decide(conn, pid, "reject")
    assert err(de.attach_image, conn, 1, pid, b"\xff\xd8\xff123") == 409


def test_admin_list_has_no_account_ids(conn):
    mob(conn, hp=hp(conn) + 1)
    shown = de.admin_list(conn)
    assert shown["proposals"][0]["author"] == "길드원" and "user_id" not in json.dumps(shown)


def test_user_tables_are_not_seed_tables():
    start = (ROOT / "start.sh").read_text(encoding="utf-8")
    assert not any(t in start for t in ("data_proposals", "data_edits", "mcp_grants"))
