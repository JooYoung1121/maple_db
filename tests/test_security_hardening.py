"""관리자 비밀번호 확인 · 로그인 이동 주소 · 길드원 재확인 · 업로드 한도 · 유저 데이터 백업."""
import sqlite3
import time

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

from api import admin_auth
from api import guild_contests as gc
from api import tree_contest as tc
from api.routes import auth
from api.routes import guild_contests as gc_routes
from api.routes import tree_contest as tree_routes
from crawler import user_backup

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100


def req(pw=None, ip="1.1.1.1"):
    headers = [(b"x-real-ip", ip.encode())]
    if pw is not None:
        headers.append((b"x-admin-password", pw.encode()))
    return Request({"type": "http", "headers": headers, "client": ("127.0.0.1", 1)})


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.setenv("GAME_ADMIN_PASSWORD", "pw")
    monkeypatch.delenv("DISCORD_BOT_TOKEN", raising=False)
    admin_auth.reset_attempts()
    auth._recheck_tried.clear()
    yield
    admin_auth.reset_attempts()


def status(fn, *a):
    with pytest.raises(HTTPException) as e:
        fn(*a)
    return e.value.status_code


def test_admin_password_and_lockout(monkeypatch):
    assert admin_auth.is_admin(req("pw")) and not admin_auth.is_admin(req()) and not admin_auth.is_admin(req("비번"))
    for _ in range(50):  # 저장된 예전 비밀번호를 되풀이해 보내는 화면은 막지 않는다
        assert not admin_auth.is_admin(req("old", "2.2.2.2"))
    assert admin_auth.is_admin(req("pw", "2.2.2.2"))
    for i in range(admin_auth.MAX_WRONG_PER_IP):
        assert not admin_auth.is_admin(req(f"g{i}", "3.3.3.3"))
    assert status(admin_auth.is_admin, req("pw", "3.3.3.3")) == 429  # 막힌 동안에는 맞는 값도 알려 주지 않는다
    assert admin_auth.is_admin(req("pw", "4.4.4.4"))
    monkeypatch.setenv("GAME_ADMIN_PASSWORD", "")
    assert not admin_auth.is_admin(req("")) and status(admin_auth.require_admin, req("x", "5.5.5.5")) == 403


def test_short_password_has_site_wide_limit(monkeypatch):
    assert admin_auth.is_admin(req("pw", "9.9.9.9"))
    for i in range(admin_auth.MAX_WRONG_TOTAL):
        admin_auth.is_admin(req(f"g{i}", f"10.0.0.{i}"))
    assert status(admin_auth.is_admin, req("pw", "8.8.8.8")) == 429
    assert admin_auth.is_admin(req("pw", "9.9.9.9"))  # 이미 맞힌 운영진은 계속 쓸 수 있다
    monkeypatch.setenv("GAME_ADMIN_PASSWORD", "long-enough-password")
    assert admin_auth.is_admin(req("long-enough-password", "8.8.8.8"))


@pytest.mark.parametrize("bad", ["/\\evil.example", "//evil.example", "/\t/evil.example", "https://evil.example", "/a\r\nX: y", None])
def test_safe_next_blocks_outside(bad):
    assert auth._safe_next(bad) == "/"


def test_safe_next_keeps_inside():
    assert auth._safe_next("/guild/tree-contest?a=1#b") == "/guild/tree-contest?a=1#b"


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "t.db"

    def connect():
        c = sqlite3.connect(path)
        c.row_factory = sqlite3.Row
        return c
    c = connect()
    c.execute("CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, discord_id TEXT UNIQUE, username TEXT, global_name TEXT,"
              " guild_member INTEGER, guild_nick TEXT, guild_checked_at INTEGER)")
    for i in range(1, 6):
        c.execute("INSERT INTO users VALUES (?, ?, ?, NULL, 1, NULL, NULL)", (i, str(i), f"u{i}"))
    c.execute("INSERT INTO users VALUES (9, '9', 'out', NULL, 0, NULL, NULL)")
    c.commit()
    gc.ensure_tables(c)
    c.close()
    for mod in (auth, tree_routes, gc_routes):
        monkeypatch.setattr(mod, "get_connection", connect)
    return connect


class FakeReply:
    def __init__(self, code, body=None):
        self.status_code, self._body = code, body or {}

    def json(self):
        return self._body


def member(db, uid):
    c = db()
    try:
        return c.execute("SELECT guild_member FROM users WHERE id=?", (uid,)).fetchone()[0]
    finally:
        c.close()


def test_membership_is_rechecked(db, monkeypatch):
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "t")
    monkeypatch.setenv("DISCORD_GUILD_ID", "g")
    calls, reply = [], {}

    def fake_get(url, **k):
        calls.append(url)
        if isinstance(reply["r"], Exception):
            raise reply["r"]
        return reply["r"]
    monkeypatch.setattr(auth.httpx, "get", fake_get)

    reply["r"] = RuntimeError("down")
    auth.refresh_guild_member(1)
    assert member(db, 1) == 1            # 조회 실패는 기존 값을 바꾸지 않는다
    auth.refresh_guild_member(1)
    assert len(calls) == 1               # 실패 직후 되풀이해 묻지 않는다
    reply["r"] = FakeReply(404, {"code": 10004})  # 서버 설정 오류(Unknown Guild)는 탈퇴로 보지 않는다
    auth.refresh_guild_member(2)
    assert member(db, 2) == 1
    reply["r"] = FakeReply(404, {"code": 10007})
    auth.refresh_guild_member(3)
    assert member(db, 3) == 0            # 탈퇴
    reply["r"] = FakeReply(200, {"nick": "새별명"})
    auth.refresh_guild_member(9)
    assert member(db, 9) == 1            # 로그인 뒤에 서버에 들어온 사람
    n = len(calls)
    auth.refresh_guild_member(9)
    assert len(calls) == n               # 방금 확인했으면 다시 묻지 않는다


@pytest.fixture
def client(db):
    app = FastAPI()
    app.include_router(tree_routes.router, prefix="/api")
    app.include_router(gc_routes.router, prefix="/api")
    c = TestClient(app, base_url="https://testserver")
    c.login = lambda uid: c.cookies.set(auth.COOKIE_NAME, auth._make_token(uid))
    return c


def open_schedule(db):
    c = db()
    tc.set_settings(c, {"team_deadline": "2099-01-01T00:00:00", "submit_deadline": "2099-01-02T00:00:00",
                        "vote_open": "2099-01-03T00:00:00", "vote_close": "2099-01-04T00:00:00", "team_min": 1})
    c.close()


def test_uploads_check_rights_then_size(db, client, monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "s")
    monkeypatch.setattr(auth, "_secret_cache", None)
    open_schedule(db)
    read = []

    def big():
        for _ in range(50):
            read.append(1)
            yield b"\xff\xd8\xff" + b"0" * 1024 * 1024
    for path in ("/api/tree-contest/photos", "/api/tree-contest/teams/image"):
        assert client.post(path, content=JPEG).status_code == 401
        client.login(9)
        assert client.post(path, content=JPEG).status_code == 403
        client.cookies.clear()
    client.login(1)
    client.post("/api/tree-contest/nickname", json={"nickname": "닉네임1"})
    assert client.post("/api/tree-contest/teams", json={"name": "팀"}).status_code == 200
    assert client.post("/api/tree-contest/photos", content=big()).status_code == 413  # Content-Length 없음
    assert client.post("/api/tree-contest/teams/image", content=big()).status_code == 413
    pid = client.post("/api/tree-contest/photos?scope=board", content=JPEG).json()["id"]
    assert client.post("/api/tree-contest/posts", json={"body": "광고", "photo_ids": [pid]}).status_code == 200
    client.post("/api/tree-contest/team-posts", json={"body": "우리끼리 비밀"})
    assert client.post("/api/tree-contest/teams/image", content=JPEG).json()["team"]["has_image"]

    # 운영진: 참가자 게시판만 보고 지운다
    adm = {"X-Admin-Password": "pw"}
    view = client.get("/api/tree-contest/admin", headers=adm)
    assert "비밀" not in view.text
    post = view.json()["posts"][0]
    assert post["body"] == "광고" and post["photos"] == [pid]
    assert client.get(f"/api/tree-contest/admin/board-photos/{pid}").status_code == 403
    assert client.get(f"/api/tree-contest/admin/board-photos/{pid}", headers=adm).content == JPEG
    assert client.delete(f"/api/tree-contest/admin/posts/{post['id']}").status_code == 403
    assert client.delete(f"/api/guild-contests/admin/{tc.CONTEST}/posts/{post['id']}", headers=adm).json() == {"posts": []}
    assert client.get(f"/api/tree-contest/photos/{pid}").status_code == 404  # 붙은 사진도 지워진다


def test_backup_and_restore(tmp_path):
    src, folder = tmp_path / "live.db", tmp_path / "backups"
    c = sqlite3.connect(src)
    c.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT);
        CREATE TABLE "tree_contest_votes" (contest TEXT, voter INTEGER, img BLOB, PRIMARY KEY (contest, voter));
        CREATE TABLE brand_new_user_table (a TEXT);
        CREATE TABLE items (id INTEGER PRIMARY KEY);
        CREATE VIRTUAL TABLE search_index USING fts5(name);
        INSERT INTO users (name) VALUES ('가'), ('나'), ('다');
        INSERT INTO tree_contest_votes VALUES ('x', 1, x'FFD8'), ('x', 2, NULL);
        INSERT INTO brand_new_user_table VALUES ('새 표');
        INSERT INTO items VALUES (1);
    """)
    c.commit()
    made = user_backup.make_backup("deploy", src, folder)
    assert user_backup.list_backups(folder) == [made] and not list(folder.glob("tmp-*"))

    c.execute("DELETE FROM users WHERE id=2")
    c.execute("UPDATE users SET name='바뀜' WHERE id=1")
    c.execute("DELETE FROM tree_contest_votes")
    c.commit()
    assert user_backup.restore(made, ["users", "tree_contest_votes"], False, src) == {"users": 1, "tree_contest_votes": 2}
    assert c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2  # 미리 보기는 저장하지 않는다
    user_backup.restore(made, ["users", "tree_contest_votes"], True, src)
    assert c.execute("SELECT id, name FROM users ORDER BY id").fetchall() == [(1, "바뀜"), (2, "나"), (3, "다")]
    assert c.execute("SELECT img FROM tree_contest_votes ORDER BY voter").fetchall() == [(b"\xff\xd8",), (None,)]
    c.execute("DROP TABLE brand_new_user_table")
    c.commit()
    assert user_backup.restore(made, ["brand_new_user_table"], True, src) == {"brand_new_user_table": 1}
    with pytest.raises(ValueError):
        user_backup.restore(made, ["items"], False, src)  # 레퍼런스는 백업하지 않는다
    c.close()


def test_backup_keeps_recent_and_daily(tmp_path):
    from datetime import datetime, timedelta
    now = datetime.now(user_backup.KST)
    for h in range(0, 24 * 20, 6):
        (tmp_path / f"user-{(now - timedelta(hours=h)).strftime('%Y%m%d-%H%M%S')}-scheduled.db.gz").write_bytes(b"x")
    other = tmp_path / "keep-me.txt"
    other.write_text("백업이 아닌 파일은 건드리지 않는다")
    user_backup._prune(tmp_path)
    left = user_backup.list_backups(tmp_path)
    assert 14 <= len(left) <= 19 and other.exists()
    assert len({p.name[5:13] for p in left}) >= 14
