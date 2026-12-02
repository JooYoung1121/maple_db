import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import hunt_records as routes
from crawler.db import SCHEMA


def sample(**changes):
    return {"client_key": "a68f1ce1-d456-40bc-aea0-a12345678901", "map_name": "망각의 길 5",
            "job": "히어로", "duration_seconds": 1200, "start_level": 50, "end_level": 51,
            "start_exp": routes.EXP[50] - 100, "end_exp": 200,
            "meso": 10000, "other_cost": 500,
            "potions": [{"item_id": 2000006, "start": 100, "added": 20, "end": 90, "unit_cost": 100}],
            "loot": [{"item_id": 4000000, "quantity": 10, "sold": 4, "npc_price": 10, "sale_total": 1000, "fee": 50}],
            **changes}


@pytest.fixture
def client():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "test.db"
        def connect():
            conn = sqlite3.connect(path)
            conn.row_factory = sqlite3.Row
            return conn
        conn = connect()
        conn.executescript(SCHEMA)
        conn.execute("CREATE TABLE IF NOT EXISTS entity_names_en (entity_type TEXT, entity_id INTEGER, name_en TEXT, source TEXT)")
        for uid in (1, 2):
            conn.execute("INSERT INTO users(id,discord_id,username) VALUES (?,?,?)", (uid,str(uid),f"tester{uid}"))
        conn.executemany("INSERT INTO items(id,name) VALUES (?,?)", [(2000006,"마나 엘릭서"),(4000000,"전리품")])
        columns = {r[1] for r in conn.execute("PRAGMA table_info(items)")}
        if "is_hidden" not in columns:
            conn.execute("ALTER TABLE items ADD COLUMN is_hidden INTEGER DEFAULT 0")
        conn.commit(); conn.close()
        app = FastAPI(); app.include_router(routes.router, prefix="/api")
        with patch.object(routes, "get_connection", connect), patch.object(routes, "current_user_id", lambda req: int(req.headers["X-Test-User"]) if req.headers.get("X-Test-User") else None):
            with TestClient(app) as c:
                yield c


def test_actual_time_exp_and_partial_sale():
    s = routes.calculate(routes.HuntInput(**sample()))
    assert s["exp"] == 300
    assert s["exp_per_hour"] == 900  # 20 minutes, not selected 60 minutes
    assert s["potion_cost"] == 3000
    assert s["net"] == 7450
    assert s["net_per_hour"] == 22350
    assert s["remaining_npc"] == 60
    assert s["total_with_npc"] == 7510
    assert s["npc_baseline"] == 6600


def test_private_owner_public_and_idempotency(client):
    assert client.post("/api/hunt-records",json=sample()).status_code == 401
    r = client.post("/api/hunt-records",json=sample(),headers={"X-Test-User":"1"})
    assert r.status_code == 200, r.text
    record = r.json(); rid = record["id"]
    assert record["data"]["potions"][0]["name"] == "마나 엘릭서"
    assert client.post("/api/hunt-records",json=sample(),headers={"X-Test-User":"1"}).json()["id"] == rid
    assert client.get("/api/hunt-records").json()["total"] == 0
    assert client.get(f"/api/hunt-records/{rid}").status_code == 404
    assert client.get(f"/api/hunt-records/{rid}",headers={"X-Test-User":"2"}).status_code == 404
    assert client.get("/api/hunt-records?mine=true",headers={"X-Test-User":"1"}).json()["total"] == 1
    assert client.put(f"/api/hunt-records/{rid}",json=sample(visibility="public"),headers={"X-Test-User":"2"}).status_code == 404
    assert client.put(f"/api/hunt-records/{rid}",json=sample(visibility="public"),headers={"X-Test-User":"1"}).status_code == 200
    assert client.get(f"/api/hunt-records/{rid}").json()["owned"] is False
    assert client.get("/api/hunt-records?q=망각&job=히어로&level_min=50&level_max=50").json()["total"] == 1
    assert client.get("/api/hunt-records?level_min=51").json()["total"] == 0
    assert client.put(f"/api/hunt-records/{rid}",json=sample(),headers={"X-Test-User":"1"}).status_code == 409
    assert client.delete(f"/api/hunt-records/{rid}",headers={"X-Test-User":"2"}).status_code == 404
    assert client.delete(f"/api/hunt-records/{rid}",headers={"X-Test-User":"1"}).status_code == 200


@pytest.mark.parametrize("changes", [
    {"duration_seconds": 0}, {"duration_seconds": 86401}, {"meso": -1},
    {"start_level": 201}, {"start_exp": routes.EXP[50]}, {"end_level":200,"end_exp":1},
    {"potions": [{"item_id":2000006,"start":1,"end":2}]},
    {"loot": [{"item_id":4000000,"quantity":1,"sold":2}]},
    {"loot": [{"item_id":4000000,"quantity":1,"sale_total":100}]},
    {"loot": [{"item_id":4000000,"quantity":1,"sold":1,"sale_total":100,"fee":101}]},
    {"potions": [{"item_id":2000006},{"item_id":2000006}]},
    {"potions": [{"item_id":99999999}]}, {"map_name":"   "}, {"net":999999},
])
def test_invalid_payload(client, changes):
    assert client.post("/api/hunt-records",json=sample(**changes),headers={"X-Test-User":"1"}).status_code == 422


def test_late_sale_and_privacy_change(client):
    record = client.post("/api/hunt-records",json=sample(visibility="public"),headers={"X-Test-User":"1"}).json()
    payload = record["data"]
    payload["loot"][0].update(sold=10,sale_total=2500,fee=100)
    payload["visibility"] = "private"
    result = client.put(f"/api/hunt-records/{record['id']}",json=payload,headers={"X-Test-User":"1"}).json()
    assert result["version"] == 2
    assert result["summary"]["remaining_npc"] == 0
    assert result["summary"]["net"] == 8900
    assert client.get("/api/hunt-records").json()["total"] == 0
    assert client.get(f"/api/hunt-records/{record['id']}").status_code == 404


def test_loss_and_unknown_npc():
    payload = sample(start_level=50,end_level=50,start_exp=200,end_exp=100,meso=0,
        loot=[{"item_id":4000000,"quantity":3}],potions=[])
    s = routes.calculate(routes.HuntInput(**payload))
    assert s["exp"] == -100 and s["net"] == -500
    assert s["unknown_npc"] == 3 and s["remaining_npc"] == 0


def test_half_hourly_rounding_matches_browser():
    s = routes.calculate(routes.HuntInput(**sample(duration_seconds=7200, start_level=1,
        end_level=1, start_exp=0, end_exp=1, meso=0, other_cost=1, potions=[], loot=[])))
    assert s["exp_per_hour"] == 1
    assert s["net_per_hour"] == 0


def test_inventory_meso_mode():
    # 보유 메소 50,000 → 58,000, 사냥 중 물약 보충 2,000 지출, 상점 판매 1,000 수입 → 주운 메소 9,000
    body = routes.HuntInput(**sample(meso=0, meso_mode="inventory", meso_start=50000, meso_end=58000,
                                     meso_shop_spent=2000, meso_shop_income=1000))
    assert body.meso == 9000
    s = routes.calculate(body)
    assert s["meso"] == 9000
    assert s["net"] == 9000 + 1000 - 50 - 3000 - 500


def test_inventory_meso_ignores_client_meso_and_rejects_negative(client):
    r = client.post("/api/hunt-records", json=sample(meso=999, meso_mode="inventory", meso_start=100, meso_end=300),
                    headers={"X-Test-User": "1"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["meso"] == 200 and r.json()["summary"]["meso"] == 200
    bad = sample(client_key="b68f1ce1-d456-40bc-aea0-a12345678901", meso_mode="inventory", meso_start=500, meso_end=100)
    assert client.post("/api/hunt-records", json=bad, headers={"X-Test-User": "1"}).status_code == 422


def test_legacy_record_defaults_to_direct():
    body = routes.HuntInput(**sample())
    assert body.meso_mode == "direct" and body.meso == 10000
