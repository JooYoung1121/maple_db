"""길드 이벤트 플랫폼 테스트 — 관리자 생성·발행·종료, 이벤트별 데이터 분리, 기능 스위치."""
import sqlite3
from datetime import datetime

import pytest

from api import guild_contests as gc
from api import tree_contest as tc

KST = tc.KST
DURING = datetime(2027, 1, 5, 12, 0, tzinfo=KST)
VOTING = datetime(2027, 1, 11, 12, 0, tzinfo=KST)
AFTER_VOTE = datetime(2027, 1, 20, 0, 0, tzinfo=KST)
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100
SETTINGS = {
    "team_deadline": "2027-01-08T23:59:59",
    "submit_deadline": "2027-01-10T23:00:00",
    "vote_open": "2027-01-10T23:00:00",
    "vote_close": "2027-01-12T23:59:59",
    "team_min": 2,
    "first_prize": "시조 5개",
    "notice": "새해 이벤트 공지",
    "rules": "규칙 하나\n규칙 둘",
}


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, discord_id TEXT, username TEXT, global_name TEXT, guild_member INTEGER, guild_nick TEXT)")
    for i in range(1, 8):
        c.execute("INSERT INTO users VALUES (?, ?, ?, NULL, 1, ?)", (i, str(i), f"u{i}", f"길드{i}"))
    gc.ensure_tables(c)
    yield c
    c.close()


def err(fn, *a, **k):
    with pytest.raises(tc.ContestError) as e:
        fn(*a, **k)
    return e.value.status


def make(conn, key="newyear-2027", **settings):
    gc.create_event(conn, key, "새해 스샷 콘테스트", "한 줄 소개", "🎍", {**SETTINGS, **settings})
    gc.update_event(conn, key, {"status": "published"})


def test_tree_contest_listed_and_untouched(conn):
    events = gc.list_events(conn)
    assert [e["key"] for e in events] == [tc.CONTEST]
    assert events[0]["href"] == "/guild/tree-contest"
    assert err(gc.delete_event, conn, tc.CONTEST) == 409
    gc.update_event(conn, tc.CONTEST, {"status": "draft"})  # 전용 페이지 이벤트는 상태가 안 바뀐다
    assert gc.list_events(conn)[0]["status"] == "published"


def test_create_validation_and_draft_hidden(conn):
    assert err(gc.create_event, conn, "Bad Key", "제목") == 400
    assert err(gc.create_event, conn, "admin", "제목") == 400
    assert err(gc.create_event, conn, "ok-key", "") == 400
    gc.create_event(conn, "ok-key", "제목", settings={"first_prize": "상품"})
    assert err(gc.create_event, conn, "ok-key", "제목") == 409
    assert "ok-key" not in [e["key"] for e in gc.list_events(conn)]
    assert "ok-key" in [e["key"] for e in gc.list_events(conn, include_drafts=True)]
    assert err(gc.event_overview, conn, "ok-key", None) == 404
    assert err(gc.run_action, conn, "ok-key", tc.register_nickname, 1, "닉") == 404
    # 새 이벤트 기본값: 참가비 기능 꺼짐, 트리 콘테스트 문구가 섞이지 않음
    s = gc.admin_event(conn, "ok-key")["settings"]
    assert s["features"]["fee"] is False and s["host_label"] == "운영진" and s["organizers"] == []
    gc.delete_event(conn, "ok-key")
    assert not gc.list_events(conn, include_drafts=True)[1:]


def test_events_keep_data_apart(conn):
    make(conn)
    ov = gc.event_overview(conn, "newyear-2027", 1, DURING)
    assert ov["settings"]["notice"] == "새해 이벤트 공지"
    assert ov["settings"]["rules"] == "규칙 하나\n규칙 둘"
    assert ov["event"]["title"] == "새해 스샷 콘테스트"

    gc.run_action(conn, "newyear-2027", tc.register_nickname, 1, "닉1")
    me = gc.run_action(conn, "newyear-2027", tc.create_team, 1, "새해팀", DURING)
    gc.run_action(conn, "newyear-2027", tc.register_nickname, 2, "닉2")
    gc.run_action(conn, "newyear-2027", tc.join_team, 2, me["team"]["invite_code"], DURING)
    gc.run_action(conn, "newyear-2027", tc.submit_image, 1, JPEG, DURING)
    gc.run_action(conn, "newyear-2027", tc.cast_vote, 3, me["team"]["id"], VOTING)

    gc.run_action(conn, "newyear-2027", tc.add_team_post, 2, "광장 오른쪽에서 찍자")
    assert gc.run_read(conn, "newyear-2027", tc.team_posts, 1)["posts"][0]["body"] == "광장 오른쪽에서 찍자"

    # 트리 콘테스트 쪽에는 아무것도 없다
    tree = tc.overview(conn, 1, datetime(2026, 12, 22, tzinfo=KST))
    assert tree["teams"] == [] and tree["me"]["nickname"] is None and tree["total_votes"] == 0
    assert tc.get_settings(conn)["first_prize"] == "시조 21개"

    done = gc.event_overview(conn, "newyear-2027", 3, AFTER_VOTE)
    assert done["results"][0]["votes"] == 1 and done["results"][0]["name"] == "새해팀"


def test_feature_switches(conn):
    make(conn, features={"teams": True, "image": False, "vote": False, "fee": False})
    gc.run_action(conn, "newyear-2027", tc.register_nickname, 1, "닉1")
    gc.run_action(conn, "newyear-2027", tc.create_team, 1, "팀", DURING)
    gc.run_action(conn, "newyear-2027", tc.register_nickname, 2, "닉2")
    assert err(gc.run_action, conn, "newyear-2027", tc.submit_image, 1, JPEG, DURING) == 403
    assert err(gc.run_action, conn, "newyear-2027", tc.cast_vote, 2, 1, VOTING) == 403
    assert err(gc.update_event, conn, "newyear-2027", None, {"features": {"bogus": True}}) == 400


def test_ended_event_is_read_only(conn):
    make(conn)
    gc.update_event(conn, "newyear-2027", {"status": "ended"})
    assert gc.list_events(conn)[0]["status"] == "ended"
    assert gc.event_overview(conn, "newyear-2027", None, DURING)["event"]["status"] == "ended"
    assert err(gc.run_action, conn, "newyear-2027", tc.register_nickname, 1, "닉") == 409
    assert err(gc.delete_event, conn, "newyear-2027") == 409
    assert err(gc.update_event, conn, "newyear-2027", {"status": "bogus"}) == 400


def test_team_deadline_message_uses_settings(conn):
    make(conn)
    gc.run_action(conn, "newyear-2027", tc.register_nickname, 1, "닉1")
    with pytest.raises(tc.ContestError) as e:
        gc.run_action(conn, "newyear-2027", tc.create_team, 1, "팀", datetime(2027, 1, 9, tzinfo=KST))
    assert "1/8 23:59" in e.value.message


def test_event_photos(conn):
    gc.create_event(conn, "draft-photo", "임시", "", "🎉", SETTINGS)
    pid = gc.admin_run(conn, "draft-photo", tc.admin_add_notice_photo, JPEG, "포스터")[0]["id"]
    assert gc.admin_event(conn, "draft-photo")["notice_photos"][0]["caption"] == "포스터"
    assert gc.admin_run(conn, "draft-photo", tc.get_photo, None, pid)[0] == JPEG  # 관리자 미리보기용
    gc.delete_event(conn, "draft-photo")
    assert conn.execute("SELECT COUNT(*) FROM tree_contest_photos").fetchone()[0] == 0

    make(conn)
    gc.admin_run(conn, "newyear-2027", tc.admin_add_notice_photo, JPEG, "")
    assert len(gc.event_overview(conn, "newyear-2027", None, DURING)["notice_photos"]) == 1
    gc.run_action(conn, "newyear-2027", tc.register_nickname, 1, "닉1")
    gc.run_action(conn, "newyear-2027", tc.create_team, 1, "팀", DURING)
    t = gc.run_action(conn, "newyear-2027", tc.upload_photo, 1, "team", JPEG)["id"]
    board = gc.run_action(conn, "newyear-2027", tc.add_team_post, 1, "진행 사진", [t])
    assert board["posts"][0]["photos"] == [t]
    assert tc.overview(conn, None, DURING)["notice_photos"] == []  # 트리 콘테스트와 섞이지 않는다


def _team(conn, key, uids, name, submit=True):
    for u in uids:
        gc.run_action(conn, key, tc.register_nickname, u, f"닉네임{u}")
    code = gc.run_action(conn, key, tc.create_team, uids[0], name, now=DURING)["team"]["invite_code"]
    for u in uids[1:]:
        gc.run_action(conn, key, tc.join_team, u, code, now=DURING)
    if submit:
        gc.run_action(conn, key, tc.submit_image, uids[0], JPEG, now=DURING)
    return gc.event_overview(conn, key, uids[0], DURING)["me"]["team"]["id"]


def test_bad_settings_leave_no_half_made_event(conn):
    assert err(gc.create_event, conn, "newyear-2027", "제목", settings={"team_deadline": "내일"}) == 400
    gc.create_event(conn, "newyear-2027", "제목", settings=SETTINGS)  # 고쳐서 다시 만들 수 있다
    assert err(gc.update_event, conn, "newyear-2027", {}, {"team_min": None}) == 400
    assert err(gc.create_event, conn, "list", "제목") == 400  # 관리자 목록 주소와 겹침


def test_features_need_their_base(conn):
    make(conn, features={"teams": False, "image": True, "vote": True, "fee": True})
    f = gc.event_overview(conn, "newyear-2027", None, DURING)["settings"]["features"]
    assert f == {"teams": False, "image": False, "vote": False, "fee": False}


def test_closing_early_publishes_results(conn):
    make(conn)
    key = "newyear-2027"
    a = _team(conn, key, [1, 2], "가팀")
    gc.run_action(conn, key, tc.cast_vote, 3, a, now=VOTING)
    assert gc.event_overview(conn, key, 3, DURING)["results"] is None
    gc.update_event(conn, key, {"status": "ended"})
    ov = gc.event_overview(conn, key, 3, DURING)  # 투표 마감 시각 전이라도
    assert ov["phase"]["vote_ended"] and not ov["phase"]["vote_open"] and not ov["phase"]["submit_open"]
    assert [r["votes"] for r in ov["results"]] == [1]
    assert gc.admin_event(conn, key, DURING)["results"][0]["votes"] == 1
    # 다른 이벤트에는 번지지 않는다
    assert not gc.event_overview(conn, tc.CONTEST, None, datetime(2026, 12, 23, tzinfo=KST))["phase"]["vote_ended"]


def test_removed_team_gives_votes_back(conn):
    make(conn, team_min=1)
    key = "newyear-2027"
    a, b = _team(conn, key, [1], "가팀"), _team(conn, key, [2], "나팀")
    gc.run_action(conn, key, tc.cast_vote, 3, a, now=VOTING)
    gc.admin_run(conn, key, tc.admin_remove_person, 1)
    ov = gc.event_overview(conn, key, 3, DURING)
    assert ov["total_votes"] == 0 and ov["me"]["voted_team_id"] is None
    gc.run_action(conn, key, tc.cast_vote, 3, b, now=VOTING)


def test_kick_closes_with_team_period(conn):
    make(conn)
    key = "newyear-2027"
    _team(conn, key, [1, 2], "가팀", submit=False)
    assert err(gc.run_action, conn, key, tc.kick_member, 1, "닉네임2", now=AFTER_VOTE) == 409


def test_schedule_order_is_checked(conn):
    make(conn)
    key = "newyear-2027"
    assert err(gc.update_event, conn, key, None, {"vote_open": "2027-01-09T00:00:00"}) == 400   # 제출 마감 전에 투표 시작
    assert err(gc.update_event, conn, key, None, {"vote_close": "2027-01-10T23:00:00"}) == 400  # 투표 시작과 마감이 같음
    assert err(gc.update_event, conn, key, None, {"team_deadline": "2027-01-11T00:00:00"}) == 400
    gc.update_event(conn, key, None, {"notice": "일정은 그대로"})
    # 투표를 안 하는 이벤트는 투표 날짜를 따지지 않는다
    gc.update_event(conn, key, None, {"features": {"teams": True, "image": True}, "vote_open": "2020-01-01T00:00:00"})


def test_old_bad_schedule_still_lets_other_texts_change(conn):
    make(conn)
    key = "newyear-2027"
    conn.execute("UPDATE tree_contest_settings SET value='\"2027-01-01T00:00:00\"' WHERE contest=? AND key='vote_open'", (key,))
    gc.update_event(conn, key, None, {"notice": "공지만 수정", "vote_open": "2027-01-01T00:00:00"})
    assert gc.admin_event(conn, key)["settings"]["notice"] == "공지만 수정"


def test_voting_cannot_reopen_after_results(conn):
    make(conn)
    key = "newyear-2027"
    a = _team(conn, key, [1, 2], "가팀")
    gc.update_event(conn, key, {"status": "ended"}, now=VOTING)
    gc.update_event(conn, key, {"status": "published"}, now=VOTING)  # 표가 없으면 잘못 누른 종료를 되돌릴 수 있다
    gc.run_action(conn, key, tc.cast_vote, 3, a, now=VOTING)
    gc.update_event(conn, key, {"status": "ended"}, now=VOTING)
    assert err(gc.update_event, conn, key, {"status": "published"}, now=VOTING) == 409
    assert err(gc.update_event, conn, key, {"status": "draft"}, now=VOTING) == 409  # 임시 저장을 거쳐 여는 것도 막는다
    assert err(gc.update_event, conn, key, {"status": "published"}, {"vote_close": "2027-02-01T00:00:00"}, now=AFTER_VOTE) == 409
    gc.update_event(conn, key, {"status": "published"}, now=AFTER_VOTE)  # 투표 기간이 이미 지났으면 열려도 투표는 못 한다
    assert err(gc.update_event, conn, key, None, {"vote_close": "2027-02-01T00:00:00"}, now=AFTER_VOTE) == 409
