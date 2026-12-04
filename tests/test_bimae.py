import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import bimae as routes
from crawler.db import SCHEMA, migrate_db


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("GAME_ADMIN_PASSWORD", "pw")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "test.db"

        def connect():
            conn = sqlite3.connect(path)
            conn.row_factory = sqlite3.Row
            return conn

        conn = connect()
        conn.executescript(SCHEMA)
        migrate_db(conn)
        conn.execute("INSERT INTO users(id, discord_id, username, site_nickname) VALUES (1, '1', 'u1', '추억러')")
        conn.execute("INSERT INTO users(id, discord_id, username) VALUES (2, '2', 'u2')")
        # 로그인 필수 전환 이전의 익명 글 (user_id NULL)
        conn.execute("INSERT INTO bimae_posts(nickname, author) VALUES ('옛글', '익명')")
        conn.commit()
        conn.close()
        app = FastAPI()
        app.include_router(routes.router, prefix="/api")
        uid = lambda req: int(req.headers["X-Test-User"]) if req.headers.get("X-Test-User") else None
        with patch.object(routes, "get_connection", connect), patch.object(routes, "current_user_id", uid):
            with TestClient(app) as c:
                yield c


def as_user(n):
    return {"X-Test-User": str(n)}


def test_anonymous_cannot_post(client):
    r = client.post("/api/bimae", json={"nickname": "누군가"})
    assert r.status_code == 401


def test_author_comes_from_account_not_body(client):
    r = client.post("/api/bimae", json={"nickname": "누군가", "author": "가짜이름"}, headers=as_user(1))
    assert r.status_code == 200
    post = r.json()["post"]
    assert post["author"] == "추억러" and post["mine"] is True
    assert "user_id" not in post


def test_list_marks_only_own_posts_and_hides_user_id(client):
    client.post("/api/bimae", json={"nickname": "A"}, headers=as_user(1))
    posts = client.get("/api/bimae", headers=as_user(1)).json()["posts"]
    assert {p["nickname"]: p["mine"] for p in posts} == {"A": True, "옛글": False}
    assert all("user_id" not in p for p in posts)
    assert all(not p["mine"] for p in client.get("/api/bimae").json()["posts"])


def test_validation_and_daily_limit(client):
    assert client.post("/api/bimae", json={"nickname": "x" * 21}, headers=as_user(2)).status_code == 422
    assert client.post("/api/bimae", json={"nickname": "a", "image_url": "javascript:alert(1)"}, headers=as_user(2)).status_code == 400
    for i in range(routes.DAILY_POST_LIMIT):
        assert client.post("/api/bimae", json={"nickname": f"n{i}"}, headers=as_user(2)).status_code == 200
    assert client.post("/api/bimae", json={"nickname": "over"}, headers=as_user(2)).status_code == 429


def test_delete_only_owner_or_admin(client):
    pid = client.post("/api/bimae", json={"nickname": "A"}, headers=as_user(1)).json()["post"]["id"]
    assert client.delete(f"/api/bimae/{pid}").status_code == 403
    assert client.delete(f"/api/bimae/{pid}", headers=as_user(2)).status_code == 403
    assert client.delete(f"/api/bimae/{pid}", headers=as_user(1)).status_code == 200
    old = client.get("/api/bimae").json()["posts"][0]["id"]
    assert client.delete(f"/api/bimae/{old}", headers=as_user(1)).status_code == 403
    assert client.delete(f"/api/bimae/{old}", headers={"X-Admin-Password": "pw"}).status_code == 200
