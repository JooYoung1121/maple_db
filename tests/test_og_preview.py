"""링크 미리보기(OG) — 페이지 목록과 이미지가 어긋나지 않는지, 실패해도 공통 카드가 나오는지."""
import io
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from PIL import Image

from api.og_cards import Card, _font, fit, render, wrap
from api.routes import og

ROOT = Path(__file__).resolve().parent.parent
PAGES = json.loads((ROOT / "web/data/ogPages.json").read_text(encoding="utf-8"))
IMAGES = json.loads((ROOT / "web/data/ogImages.json").read_text(encoding="utf-8"))
# 내용을 드러내지 않으려고 공통 이미지·상위 페이지 이미지만 쓰는 화면
GENERIC = {"/admin", "/admin-data", "/edits/admin", "/mcp/approve", "/guild/contests/admin", "/guild/tree-contest/admin", "/guild/tree-contest/team",
           "/guild/contests/[slug]", "/guild/info/[id]", "/weekly/[issueNo]"}
DETAIL = {"/items/[id]", "/mobs/[id]", "/maps/[id]", "/npcs/[id]", "/quests/[id]", "/skills/[id]", "/events/[slug]"}


def _png(sprite=(20, 20)):
    buf = io.BytesIO()
    Image.new("RGBA", sprite, (200, 40, 40, 255)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(og, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(og, "_failed", {})
    app = FastAPI()
    app.include_router(og.router, prefix="/api")
    return TestClient(app)


def _size(res):
    assert res.status_code == 200 and res.headers["content-type"] == "image/png"
    return Image.open(io.BytesIO(res.content)).size


def test_every_page_has_preview():
    app = ROOT / "web/app"
    routes = {"/" + str(p.parent.relative_to(app)).replace(".", "", 1) for p in app.rglob("page.tsx")}
    assert routes == set(PAGES) | GENERIC | DETAIL
    assert set(IMAGES) == set(PAGES)
    for path, url in IMAGES.items():
        assert Image.open(ROOT / "web/public" / url.split("?")[0].lstrip("/")).size == (1200, 630), path


def test_text_is_never_silently_dropped():
    assert wrap("가나다라마바사", _font(48), 200, 9)[0] and "".join(wrap("가나다라마바사", _font(48), 200, 9)[0]) == "가나다라마바사"
    lines, cut = wrap("아주 긴 이름 " * 30, _font(48), 400, 2)
    assert cut and len(lines) == 2 and lines[-1].endswith("...")
    assert Image.open(io.BytesIO(render(Card(title="가" * 200, subtitle="나" * 400)))).size == (1200, 630)


def test_small_sprites_scale_by_whole_pixels():
    out = fit(Image.new("RGBA", (33, 30)), 330, 330)
    assert (out.width / 33, out.height / 30) == (10 - 1, 10 - 1)


def test_detail_card_and_cache(client, monkeypatch):
    calls = []
    monkeypatch.setattr(og, "_describe", lambda kind, key: dict(title="주황버섯", subtitle="Lv.8", description="d", art=["mob:1"]))
    monkeypatch.setattr(og, "load_icon", lambda *a, **k: calls.append(a) or _png())
    meta = client.get("/api/og/meta/mob/1").json()
    assert meta["title"] == "주황버섯" and meta["image"].startswith("/api/og/image/mob/1?v=")
    assert _size(client.get(meta["image"])) == (1200, 630)
    assert _size(client.get(meta["image"])) == (1200, 630)
    assert len(calls) == 1  # 두 번째는 파일 캐시


def test_missing_art_falls_back_without_caching(client, monkeypatch, tmp_path):
    monkeypatch.setattr(og, "_describe", lambda kind, key: dict(title="그림 없음", subtitle="", description="d", art=["mob:2"]))
    monkeypatch.setattr(og, "load_icon", lambda *a, **k: None)
    res = client.get("/api/og/image/mob/2")
    assert _size(res) == (1200, 630) and "max-age=300" in res.headers["cache-control"]
    assert not list(tmp_path.glob("og_*"))


@pytest.mark.parametrize("error", [HTTPException(status_code=404), sqlite3.OperationalError("no db")])
def test_image_never_errors(client, monkeypatch, error):
    def boom(kind, key):
        raise error
    monkeypatch.setattr(og, "_describe", boom)
    assert _size(client.get("/api/og/image/item/1")) == (1200, 630)
    assert client.get("/api/og/meta/item/1").status_code in (404, 503)


@pytest.mark.parametrize("path", ["guild/1", "item/abc", "event/..%2Fx", "item/9999999999"])
def test_unknown_targets(client, path):
    assert client.get(f"/api/og/meta/{path}").status_code == 404


def test_web_art_stays_inside_public():
    assert og.load_art("web:../package.json") is None
