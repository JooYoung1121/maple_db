import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import analytics as routes
from crawler.db import SCHEMA

ADMIN = {"X-Admin-Password": "pw"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("GAME_ADMIN_PASSWORD", "pw")
    routes._rate_hits.clear()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "test.db"

        def connect():
            conn = sqlite3.connect(path)
            conn.row_factory = sqlite3.Row
            return conn

        conn = connect()
        conn.executescript(SCHEMA)
        conn.commit()
        conn.close()
        app = FastAPI()
        app.include_router(routes.router, prefix="/api")
        with patch.object(routes, "get_connection", connect), patch.object(routes, "kst_today", lambda: "2026-12-04"):
            with TestClient(app) as c:
                c.connect = connect
                yield c


def rows(c):
    conn = c.connect()
    try:
        return {r["path"]: (r["views"], r["visitors"]) for r in conn.execute("SELECT * FROM page_views_daily")}
    finally:
        conn.close()


def test_catalog_loaded_from_site_features():
    assert "/hp-exp" in routes.ALLOWED_PATHS
    assert "/boss-timer?boss=hunt" in routes.ALLOWED_PATHS


def test_counts_views_and_first_visits(client):
    client.post("/api/analytics/pageview", json={"path": "/hp-exp", "unique": True})
    client.post("/api/analytics/pageview", json={"path": "/hp-exp", "unique": False})
    client.post("/api/analytics/pageview", json={"path": "/", "unique": True})
    assert rows(client) == {"/hp-exp": (2, 1), "/": (1, 1)}


def test_unknown_paths_bucketed_and_admin_ignored(client):
    client.post("/api/analytics/pageview", json={"path": "/nope/<script>", "unique": True})
    client.post("/api/analytics/pageview", json={"path": "/random-1"})
    r = client.post("/api/analytics/pageview", json={"path": "/admin"})
    assert r.json() == {"ok": False}
    r = client.post("/api/analytics/pageview", json={"path": "no-slash"})
    assert r.json() == {"ok": False}
    assert rows(client) == {"/_other": (2, 1)}


def test_rate_limit_per_ip(client):
    for _ in range(routes.RATE_LIMIT + 5):
        client.post("/api/analytics/pageview", json={"path": "/exp"})
    assert rows(client)["/exp"][0] == routes.RATE_LIMIT


def test_admin_report_requires_password(client):
    assert client.get("/api/admin/analytics").status_code == 403
    assert client.get("/api/admin/analytics", headers={"X-Admin-Password": "x"}).status_code == 403


def test_admin_report_totals_trend_and_unused(client):
    conn = client.connect()
    conn.executemany(
        "INSERT INTO page_views_daily(day, path, views, visitors) VALUES (?,?,?,?)",
        [
            ("2026-12-04", "/hp-exp", 10, 4),
            ("2026-12-01", "/hp-exp", 5, 2),
            ("2026-11-25", "/hp-exp", 3, 1),  # 직전 7일 구간(11-21~11-27)
            ("2026-12-02", "/exp", 2, 2),
            ("2026-10-01", "/lotto", 9, 9),  # 기간 밖
        ],
    )
    conn.commit()
    conn.close()
    with patch.object(routes, "kst_now", lambda: routes.datetime(2026, 12, 4, 12, tzinfo=routes.KST)):
        data = client.get("/api/admin/analytics?days=7", headers=ADMIN).json()
    assert data["start"] == "2026-11-28"
    assert data["total_views"] == 17
    assert data["total_visitors"] == 8
    assert data["collecting_since"] == "2026-10-01"
    pages = {p["path"]: p for p in data["pages"]}
    assert pages["/hp-exp"]["views"] == 15 and pages["/hp-exp"]["prev_views"] == 3
    assert pages["/lotto"]["views"] == 0  # 카탈로그 메뉴는 0회여도 나온다
    assert data["pages"][0]["path"] == "/hp-exp"
    assert [d["day"] for d in data["daily"]] == ["2026-12-01", "2026-12-02", "2026-12-04"]
