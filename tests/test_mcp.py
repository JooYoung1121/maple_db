"""MCP 연결 — 로그인(OAuth) 흐름과 두 규격의 요청 처리. API 를 임시 DB 로 띄워 본다."""
import base64
import hashlib
import json
import sqlite3
import time
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import data_edits as de
from api import mcp_auth as auth
from api.routes import mcp as route

BASE = "https://site.test"
CALLBACK = "https://claude.ai/api/mcp/auth_callback"
VERIFIER = "v" * 50
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip("=")
MODERN_META = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "t.db"

    def connect():
        c = sqlite3.connect(path)
        c.row_factory = sqlite3.Row
        return c

    c = connect()
    c.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, guild_member INTEGER, guild_nick TEXT, global_name TEXT, username TEXT)")
    c.executemany("INSERT INTO users VALUES (?,?,'닉',NULL,'u')", [(1, 1), (9, 0)])
    auth.ensure_tables(c)
    de.ensure_tables(c)
    c.close()
    who = {"uid": 1}
    monkeypatch.setattr(route, "get_connection", connect)
    monkeypatch.setattr(route, "_site_base", lambda: BASE)
    monkeypatch.setattr(route, "current_user_id", lambda request: who["uid"])
    monkeypatch.setattr(route, "refresh_guild_member", lambda uid: None)
    route._hits.clear()
    app = FastAPI()
    app.include_router(route.router, prefix="/api")
    app.include_router(route.well_known)
    test = TestClient(app, follow_redirects=False)
    test.who, test.connect = who, connect
    return test


def register(client, uris=(CALLBACK,)):
    return client.post("/api/oauth/register", json={"client_name": "Claude", "redirect_uris": list(uris)})


def authorize(client, client_id, **over):
    params = {"response_type": "code", "client_id": client_id, "redirect_uri": CALLBACK, "state": "s1",
              "code_challenge": CHALLENGE, "code_challenge_method": "S256", "resource": BASE + "/api/mcp"} | over
    return client.get("/api/oauth/authorize", params=params)


def get_code(client, client_id, **over):
    request_id = authorize(client, client_id, **over).headers["location"].split("request=")[1]
    url = client.post(f"/api/oauth/requests/{request_id}", json={"allow": True}).json()["redirect"]
    return parse_qs(urlsplit(url).query)["code"][0]


def exchange(client, client_id, code, **over):
    return client.post("/api/oauth/token", data={"grant_type": "authorization_code", "client_id": client_id, "code": code,
                                                 "redirect_uri": CALLBACK, "code_verifier": VERIFIER} | over)


def login(client):
    cid = register(client).json()["client_id"]
    return cid, exchange(client, cid, get_code(client, cid)).json()


def rpc(client, token, method, params=None, headers=None, rid=1):
    return client.post("/api/mcp", json={"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}},
                       headers={"Authorization": f"Bearer {token}", **(headers or {})})


def modern(client, token, method, params=None, **over):
    headers = {"MCP-Protocol-Version": "2026-07-28", "Mcp-Method": method} | ({"Mcp-Name": params["name"]} if params and "name" in params else {})
    return rpc(client, token, method, {**(params or {}), "_meta": MODERN_META}, headers | over)


def test_discovery_points_to_login(client):
    r = client.post("/api/mcp", json={})
    assert r.status_code == 401
    pointer = r.headers["www-authenticate"].split('resource_metadata="')[1].split('"')[0]
    meta = client.get(urlsplit(pointer).path).json()
    assert meta["resource"] == BASE + "/api/mcp" and meta["authorization_servers"] == [BASE]
    server = client.get("/.well-known/oauth-authorization-server").json()
    assert server["issuer"] == BASE and server["code_challenge_methods_supported"] == ["S256"]


@pytest.mark.parametrize("uri", [
    "https://evil.example/cb", "https://claude.ai.evil.example/cb", "https://claude.ai@evil.example/cb", "http://claude.ai/cb",
    "https://claude.ai:8443/cb", "javascript:alert(1)", "https://localhost/cb", "https://claude.ai/cb#x", "https://claude.ai\\@evil.example/", "http://localhost:99999/", ""])
def test_unknown_redirects_are_refused(client, uri):
    assert register(client, [uri]).status_code == 400


def test_full_login_and_code_is_single_use(client):
    cid = register(client).json()["client_id"]
    location = authorize(client, cid).headers["location"]
    assert location.startswith(BASE + "/mcp/approve?request=")
    request_id = location.split("request=")[1]
    assert client.get(f"/api/oauth/requests/{request_id}").json() == {"client_name": "Claude", "redirect_host": "claude.ai", "loopback": False}
    url = client.post(f"/api/oauth/requests/{request_id}", json={"allow": True}).json()["redirect"]
    query = parse_qs(urlsplit(url).query)
    assert url.startswith(CALLBACK) and query["state"] == ["s1"] and query["iss"] == [BASE]
    assert client.post(f"/api/oauth/requests/{request_id}", json={"allow": True}).status_code == 404
    code = query["code"][0]
    first = exchange(client, cid, code)
    assert first.status_code == 200 and first.headers["cache-control"] == "no-store"
    assert exchange(client, cid, code).json()["error"] == "invalid_grant"
    stored = json.dumps([tuple(r) for r in client.connect().execute("SELECT * FROM mcp_grants")])
    assert first.json()["access_token"] not in stored and first.json()["refresh_token"] not in stored


def test_wrong_verifier_burns_the_code(client):
    cid = register(client).json()["client_id"]
    code = get_code(client, cid)
    assert exchange(client, cid, code, code_verifier="x" * 50).status_code == 400
    assert exchange(client, cid, code).status_code == 400


def test_authorize_checks(client):
    cid = register(client).json()["client_id"]
    assert authorize(client, "nope").status_code == 400
    assert authorize(client, cid, redirect_uri="https://claude.ai/other").status_code == 400
    for over in ({"code_challenge_method": "plain"}, {"code_challenge": ""}, {"response_type": "token"}, {"resource": "https://other.example/mcp"}):
        location = authorize(client, cid, **over).headers["location"]
        assert location.startswith(CALLBACK) and "error=" in location and "code=" not in location


def test_only_guild_members_can_approve(client):
    cid = register(client).json()["client_id"]
    request_id = authorize(client, cid).headers["location"].split("request=")[1]
    client.who["uid"] = None
    assert client.post(f"/api/oauth/requests/{request_id}", json={"allow": True}).status_code == 401
    client.who["uid"] = 9
    assert client.post(f"/api/oauth/requests/{request_id}", json={"allow": True}).status_code == 403
    client.who["uid"] = 1
    denied = client.post(f"/api/oauth/requests/{request_id}", json={"allow": False}).json()["redirect"]
    assert "error=access_denied" in denied


def test_loopback_port_may_change(client):
    cid = register(client, ["http://localhost/callback"]).json()["client_id"]
    assert "request=" in authorize(client, cid, redirect_uri="http://localhost:3118/callback").headers["location"]
    assert authorize(client, cid, redirect_uri="http://localhost:3118/other").status_code == 400


def test_refresh_rotates_and_reuse_disconnects(client):
    cid, tokens = login(client)

    def refresh(value):
        return client.post("/api/oauth/token", data={"grant_type": "refresh_token", "client_id": cid, "refresh_token": value})
    new = refresh(tokens["refresh_token"]).json()
    assert rpc(client, tokens["access_token"], "ping").status_code == 401
    assert rpc(client, new["access_token"], "ping").status_code == 200
    db = client.connect()
    db.execute("UPDATE mcp_grants SET rotated_at=?", (int(time.time()) - 3600,))
    db.commit()
    assert refresh(tokens["refresh_token"]).json()["error"] == "invalid_grant"
    assert rpc(client, new["access_token"], "ping").status_code == 401


def test_expired_and_disconnected_tokens(client):
    _, tokens = login(client)
    connection = client.get("/api/mcp-connections").json()["connections"][0]
    client.who["uid"] = 9
    client.delete(f"/api/mcp-connections/{connection['id']}")            # 남의 연결은 못 끊는다
    assert rpc(client, tokens["access_token"], "ping").status_code == 200
    client.who["uid"] = 1
    client.delete(f"/api/mcp-connections/{connection['id']}")
    assert rpc(client, tokens["access_token"], "ping").status_code == 401


def test_legacy_handshake(client):
    token = login(client)[1]["access_token"]
    r = rpc(client, token, "initialize", {"protocolVersion": "2025-06-18"}).json()["result"]
    assert r["protocolVersion"] == "2025-06-18" and "resultType" not in r
    assert client.post("/api/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                       headers={"Authorization": f"Bearer {token}"}).status_code == 202
    assert len(rpc(client, token, "tools/list").json()["result"]["tools"]) == 6
    assert client.get("/api/mcp").status_code == 405


def test_modern_requests(client):
    token = login(client)[1]["access_token"]
    r = modern(client, token, "server/discover").json()["result"]
    assert r["resultType"] == "complete" and "2026-07-28" in r["supportedVersions"]
    assert modern(client, token, "tools/list").json()["result"]["cacheScope"] == "private"
    assert modern(client, token, "nope").status_code == 404
    mismatch = modern(client, token, "tools/list", **{"Mcp-Method": "ping"})
    assert mismatch.status_code == 400 and mismatch.json()["error"]["code"] == -32020
    old = rpc(client, token, "tools/list", {"_meta": {**MODERN_META, "io.modelcontextprotocol/protocolVersion": "1900-01-01"}},
              {"MCP-Protocol-Version": "1900-01-01", "Mcp-Method": "tools/list"})
    assert old.status_code == 400 and old.json()["error"]["code"] == -32022


def test_tools_never_approve_and_mark_writes(client):
    names = {t["name"]: t["annotations"]["readOnlyHint"] for t in route.TOOLS}
    assert names == {"search": True, "get_info": True, "propose_drop": False, "propose_stats": False, "my_proposals": True, "withdraw_proposal": False}


def test_member_who_left_cannot_use_tools(client):
    token = login(client)[1]["access_token"]
    db = client.connect()
    db.execute("UPDATE users SET guild_member=0 WHERE id=1")
    db.commit()
    assert rpc(client, token, "tools/call", {"name": "my_proposals", "arguments": {}}).json()["result"]["isError"] is True


def test_bad_arguments_and_origin(client):
    token = login(client)[1]["access_token"]
    for args in ({}, {"type": "mob"}, {"type": "guild", "id": 1}, {"type": "mob", "id": "1"}, {"type": "mob", "id": True}, {"type": "mob", "id": 1, "x": 1}):
        assert rpc(client, token, "tools/call", {"name": "get_info", "arguments": args}).json()["result"]["isError"] is True
    assert rpc(client, token, "tools/call", {"name": "approve"}).json()["error"]["code"] == -32602
    assert rpc(client, token, "ping", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/mcp", content=b"x" * 70000, headers={"Authorization": f"Bearer {token}"}).status_code == 413
