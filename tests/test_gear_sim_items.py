"""장비 세팅 시뮬레이터용 아이템 목록 — 빠졌던 장신구와 메랜 수치 요약."""
import shutil

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import crawler.db as db


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "maple.db"
    shutil.copy(db.DB_PATH, path)  # 원본 DB 에 WAL 을 남기지 않게 사본으로
    old, db.DB_PATH = db.DB_PATH, path
    from api.routes import items
    app = FastAPI()
    app.include_router(items.router, prefix="/api")
    yield TestClient(app)
    db.DB_PATH = old


def listing(client, sub, **params):
    r = client.get("/api/items", params={"subcategory": sub, "per_page": 100, "with_mapleland": True, **params})
    assert r.status_code == 200
    return {i["id"]: i for i in r.json()["items"]}


def test_reported_accessories_are_listed(client):
    face = listing(client, "Face Accessory")[1019901]
    assert face["name_kr"] == "얼음결정 페이스페인팅" and face["level_req"] == 90
    assert face["mapleland_stats"]["stats"] == {"incSTR": 3, "incDEX": 3, "incINT": 3, "incLUK": 3, "incMHP": 30, "incMMP": 30}
    assert {1132000, 1132001, 1132002, 1132003, 1132004} <= set(listing(client, "Belt"))
    assert len(listing(client, "Shoulder Accessory")) == 6
    assert {1142002, 1142157, 1142386, 1142111} <= set(listing(client, "Medal"))


def test_official_and_user_values_beat_original(client):
    rings = listing(client, "Ring")
    assert rings[1112585]["mapleland_stats"]["stats"] == {"incPAD": 5, "incMAD": 10}
    assert listing(client, "Medal")[1142386]["mapleland_stats"]["stats"]["incSTR"] == 3


def test_empty_original_stats_are_filled_and_req_kept(client):
    knuckle = listing(client, "Knuckle")[1482023]["mapleland_stats"]
    assert knuckle["stats"]["incPAD"] == 84 and knuckle["level"] == 120
    sword = listing(client, "One-Handed Sword", q="타임리스")[1302081]["mapleland_stats"]
    assert sword["stats"]["reqSTR"] > 0


def test_summary_is_opt_in(client):
    r = client.get("/api/items", params={"subcategory": "Belt"}).json()["items"][0]
    assert "mapleland_stats" not in r


def test_original_items_come_last_and_are_marked(client):
    """원작 아이템까지 볼 때는 메랜 도감 아이템이 먼저, 원작은 in_mapleland=false."""
    flags = []
    for page in (1, 2):
        rows = client.get("/api/items", params={"inv": "setup", "mapleland_only": False, "per_page": 100, "page": page}).json()["items"]
        flags += [r["in_mapleland"] for r in rows]
    assert flags[0] is True and flags[-1] is False
    assert flags == sorted(flags, reverse=True)
    assert all(r["in_mapleland"] for r in client.get("/api/items", params={"per_page": 50}).json()["items"])


def test_original_item_detail_needs_opt_in(client):
    assert client.get("/api/items/3010124").status_code == 404
    body = client.get("/api/items/3010124", params={"original": True}).json()
    assert body["item"]["in_mapleland"] is False
    assert client.get("/api/items/3010001").json()["item"]["in_mapleland"] is True
