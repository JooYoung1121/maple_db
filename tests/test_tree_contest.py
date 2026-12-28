"""크리스마스 트리 콘테스트 규칙 테스트 — FastAPI 없이 api.tree_contest 로직만 검증."""
import sqlite3
from pathlib import Path
from datetime import datetime

import pytest

from api import tree_contest as tc

KST = tc.KST
DURING = datetime(2026, 12, 22, 12, 0, tzinfo=KST)
AFTER_SUBMIT = datetime(2026, 12, 24, 23, 30, tzinfo=KST)
LAST_SECOND = datetime(2026, 12, 25, 23, 59, 59, tzinfo=KST)
AFTER_VOTE = datetime(2026, 12, 26, 0, 0, tzinfo=KST)
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, discord_id TEXT, username TEXT, global_name TEXT, guild_member INTEGER, guild_nick TEXT)")
    for i in range(1, 11):
        c.execute("INSERT INTO users VALUES (?, ?, ?, NULL, 1, ?)", (i, str(i), f"u{i}", f"길드{i}"))
    c.execute("INSERT INTO users VALUES (99, '99', 'outsider', NULL, 0, NULL)")
    tc.ensure_tables(c)
    yield c
    c.close()


def team_with(conn, leader, others, name="루돌프"):
    tc.register_nickname(conn, leader, f"닉{leader}")
    code = tc.create_team(conn, leader, name, DURING)["team"]["invite_code"]
    for o in others:
        tc.register_nickname(conn, o, f"닉{o}")
        tc.join_team(conn, o, code, DURING)
    return code


def err(fn, *a, **k):
    with pytest.raises(tc.ContestError) as e:
        fn(*a, **k)
    return e.value.status


def test_only_logged_in_guild_members(conn):
    assert err(tc.register_nickname, conn, None, "아무개") == 401
    assert err(tc.register_nickname, conn, 99, "외부인") == 403
    assert tc.overview(conn, None, DURING)["me"] == {"logged_in": False}
    assert err(tc.team_image, conn, 99, 1) == 403


def test_nickname_bound_one_to_one(conn):
    tc.register_nickname(conn, 1, "눈사람")
    assert err(tc.register_nickname, conn, 2, "눈사람") == 409
    assert err(tc.register_nickname, conn, 2, "눈사람".upper()) == 409
    tc.register_nickname(conn, 1, "눈사람2")  # 팀 전에는 변경 가능
    team_with(conn, 3, [], "팀A")
    assert err(tc.register_nickname, conn, 3, "바꿀래") == 409  # 팀 후 잠금


def test_organizers_cannot_participate(conn):
    tc.set_settings(conn, {"organizers": ["안산1"]})
    assert err(tc.register_nickname, conn, 1, "안산1") == 403


def test_team_rules_and_image_lock(conn):
    code = team_with(conn, 1, [2])
    assert err(tc.submit_image, conn, 1, JPEG, DURING) == 409  # 3명 미만
    tc.register_nickname(conn, 3, "닉3")
    tc.join_team(conn, 3, code, DURING)
    assert err(tc.submit_image, conn, 2, JPEG, DURING) == 403  # 팀장만
    assert err(tc.submit_image, conn, 1, b"not image", DURING) == 400
    tc.submit_image(conn, 1, JPEG, DURING)
    assert err(tc.submit_image, conn, 1, JPEG, DURING) == 409  # 1장만
    tc.register_nickname(conn, 4, "닉4")
    assert err(tc.join_team, conn, 4, code, DURING) == 409  # 제출 후 구성 잠금
    assert err(tc.leave_team, conn, 2, DURING) == 409
    assert tc.team_image(conn, 5, 1) == (JPEG, "image/jpeg")


def test_submit_deadline(conn):
    tc.register_nickname(conn, 1, "닉1")
    assert err(tc.create_team, conn, 1, "늦은팀", AFTER_SUBMIT) == 409


def test_leader_leaving_transfers_or_deletes(conn):
    team_with(conn, 1, [2])
    st = tc.leave_team(conn, 1, DURING)
    assert st["team"] is None
    assert tc.my_status(conn, 2)["team"]["is_leader"] is True
    tc.leave_team(conn, 2, DURING)
    assert tc.admin_view(conn, DURING)["teams"] == []


def test_vote_rules_and_secrecy(conn):
    team_with(conn, 1, [2, 3], "A")
    tc.submit_image(conn, 1, JPEG, DURING)
    team_with(conn, 4, [5, 6], "B")
    tc.submit_image(conn, 4, JPEG, DURING)
    team_with(conn, 7, [8], "C")  # 이미지 없음 → 투표 대상 아님
    assert [t["name"] for t in tc.overview(conn, 9, DURING)["teams"]] == ["A", "B"]
    assert err(tc.cast_vote, conn, 2, 1, DURING) == 403  # 자기 팀
    assert err(tc.cast_vote, conn, 9, 3, DURING) == 404
    assert err(tc.cast_vote, conn, 99, 1, DURING) == 403
    tc.cast_vote(conn, 2, 2, DURING)
    tc.cast_vote(conn, 9, 2, DURING)
    tc.cast_vote(conn, 10, 1, LAST_SECOND)  # 23:59:59까지 허용
    assert err(tc.cast_vote, conn, 9, 1, DURING) == 409  # 1인 1회
    assert err(tc.cast_vote, conn, 5, 1, AFTER_VOTE) == 409
    ov = tc.overview(conn, 9, DURING)
    assert ov["results"] is None and ov["total_votes"] == 3
    assert ov["me"]["voted_team_id"] == 2
    # 투표 중 득표수는 관리자 화면의 tally에만 있다
    admin = tc.admin_view(conn, DURING)
    assert admin["results"] is None
    assert [(r["name"], r["votes"]) for r in admin["tally"]] == [("B", 2), ("A", 1)]
    assert "tally" not in ov and "tally" not in tc.participant_space(conn, 1, DURING)
    assert "votes" not in repr(ov["teams"])
    assert tc.admin_view(conn, AFTER_VOTE)["tally"] is None
    text = repr(tc.overview(conn, 9, AFTER_VOTE)) + repr(tc.admin_view(conn, AFTER_VOTE)) + repr(admin)
    assert "voter" not in text
    res = tc.overview(conn, 9, AFTER_VOTE)["results"]
    assert [(r["rank"], r["name"], r["votes"]) for r in res] == [(1, "B", 2), (2, "A", 1)]


def test_vote_window_not_open_yet(conn):
    team_with(conn, 1, [2, 3])
    tc.submit_image(conn, 1, JPEG, DURING)
    assert err(tc.cast_vote, conn, 9, 1, datetime(2026, 12, 20, 23, 0, tzinfo=KST)) == 409


def test_ties_share_rank(conn):
    team_with(conn, 1, [2, 3], "A"); tc.submit_image(conn, 1, JPEG, DURING)
    team_with(conn, 4, [5, 6], "B"); tc.submit_image(conn, 4, JPEG, DURING)
    tc.cast_vote(conn, 9, 1, DURING); tc.cast_vote(conn, 10, 2, DURING)
    assert [r["rank"] for r in tc.results(conn)] == [1, 1]


def test_participant_space_gate_and_prize(conn):
    team_with(conn, 1, [2, 3], "A")
    team_with(conn, 4, [5, 6], "B")
    team_with(conn, 7, [8, 9], "C")
    assert err(tc.participant_space, conn, 10, DURING) == 403  # 팀 없는 길드원
    assert err(tc.participant_space, conn, None, DURING) == 401
    for tid in (1, 2, 3):
        tc.admin_team_action(conn, tid, "fee_paid", True)
    prize = tc.participant_space(conn, 1, DURING)["prize"]
    assert (prize["pool"], prize["second"], prize["third"]) == (3, 2, 1)
    assert prize["second_exact"] == 1.8 and prize["third_exact"] == 1.2
    assert prize["first_prize"] == "시조 21개"


def test_posts_only_participants(conn):
    team_with(conn, 1, [2, 3])
    assert err(tc.add_post, conn, 10, "안녕") == 403
    tc.add_post(conn, 1, "트리 다 꾸몄어요")
    posts = tc.participant_space(conn, 2, DURING)["posts"]
    assert posts[0]["nickname"] == "닉1" and posts[0]["mine"] is False
    assert err(tc.delete_post, conn, 2, posts[0]["id"]) == 404
    tc.delete_post(conn, 1, posts[0]["id"])


def test_admin_reset_image_clears_votes(conn):
    team_with(conn, 1, [2, 3]); tc.submit_image(conn, 1, JPEG, DURING)
    tc.cast_vote(conn, 9, 1, DURING)
    tc.admin_team_action(conn, 1, "reset_image")
    assert tc.my_status(conn, 9)["voted_team_id"] is None
    tc.submit_image(conn, 1, JPEG, DURING)


def test_settings_validation(conn):
    assert err(tc.set_settings, conn, {"vote_close": "내일"}) == 400
    assert err(tc.set_settings, conn, {"unknown": 1}) == 400
    s = tc.set_settings(conn, {"team_min": "4", "organizers": [" 안산1 ", ""]})
    assert s["team_min"] == 4 and s["organizers"] == ["안산1"]


def test_team_layout_shared_within_team_only(conn):
    team_with(conn, 1, [2, 3])
    team_with(conn, 4, [5, 6], name="눈사람")
    assert tc.get_layout(conn, 2)["layout"] is None
    saved = tc.save_layout(conn, 2, {"bg": "weird", "items": [
        {"id": 4001141, "name": "나뭇가지", "x": 150, "y": -5, "s": 9},
    ]})
    assert saved["updated_by"] == "닉2"
    assert saved["layout"] == {"bg": "tree", "items": [{"id": 4001141, "name": "나뭇가지", "x": 100.0, "y": 0.0, "s": 4.0}]}
    assert tc.get_layout(conn, 1)["layout"]["items"][0]["id"] == 4001141  # 같은 팀은 보임
    assert tc.get_layout(conn, 4)["layout"] is None                       # 다른 팀은 안 보임
    tc.register_nickname(conn, 7, "닉7")
    assert err(tc.get_layout, conn, 7) == 403                             # 팀 없는 사람
    assert err(tc.save_layout, conn, 99, {"items": []}) == 403            # 길드원 아님
    assert err(tc.save_layout, conn, 1, {"items": "x"}) == 400
    assert err(tc.save_layout, conn, 1, {"items": [{"id": 1, "x": 1, "y": 1}] * (tc.LAYOUT_MAX_ITEMS + 1)}) == 400
    assert err(tc.save_layout, conn, 1, {"items": [{"id": "a", "x": 1, "y": 1}]}) == 400


def test_layout_removed_with_team(conn):
    team_with(conn, 1, [2, 3])
    tc.save_layout(conn, 1, {"items": [{"id": 4001141, "x": 10, "y": 10}]})
    team_id = tc.my_status(conn, 1)["team"]["id"]
    tc.admin_team_action(conn, team_id, "delete")
    assert conn.execute("SELECT COUNT(*) FROM tree_contest_layouts").fetchone()[0] == 0


def test_layout_backgrounds(conn):
    team_with(conn, 1, [2, 3])
    assert tc.save_layout(conn, 1, {"bg": "bulb", "items": []})["layout"]["bg"] == "bulb"
    assert tc.save_layout(conn, 1, {"bg": "plain", "items": []})["layout"]["bg"] == "plain"
    assert tc.save_layout(conn, 1, {"bg": "map", "items": []})["layout"]["bg"] == "map"
    root = Path(__file__).resolve().parents[1]
    page = (root / "web/app/guild/tree-contest/preview/page.tsx").read_text()
    for n in range(1, 16):  # 방 15개: 서버가 받는 값 · 화면 목록 · 그림 파일이 함께 있어야 한다
        assert (root / f"web/public/tree-contest/rooms/{n}-s.webp").exists()
        if n != 11:
            assert tc.save_layout(conn, 1, {"bg": f"room{n}", "items": []})["layout"]["bg"] == f"room{n}"
            assert (root / f"web/public/tree-contest/rooms/{n}.webp").exists()
            assert f"\n  [{n}, " in page
    for bad in ("room0", "room11", "room16"):
        assert tc.save_layout(conn, 1, {"bg": bad, "items": []})["layout"]["bg"] == "tree"
    assert tc.save_layout(conn, 1, {"bg": "svg", "items": []})["layout"]["bg"] == "tree"


def test_team_signup_closes_after_dec_22(conn):
    """12/21 공지: 팀 신청은 12/22 23:59까지. 그 뒤엔 팀 만들기·들어가기 불가, 이미지 제출은 12/24 23:00까지."""
    code = team_with(conn, 1, [2])
    tc.register_nickname(conn, 3, "닉3")
    tc.register_nickname(conn, 4, "닉4")
    after = datetime(2026, 12, 23, 0, 0, tzinfo=KST)
    assert err(tc.join_team, conn, 3, code, after) == 409
    assert err(tc.create_team, conn, 4, "늦은팀", after) == 409
    tc.join_team(conn, 3, code, datetime(2026, 12, 22, 23, 59, 59, tzinfo=KST))  # 마지막 초까지 허용
    ph = tc.phase(tc.get_settings(conn), after)
    assert ph["team_open"] is False and ph["submit_open"] is True
    s = tc.overview(conn, None, DURING)["settings"]
    assert s["team_deadline"] == "2026-12-22T23:59:59" and s["vote_close"] == "2026-12-25T23:59:59"


def test_admin_editable_texts(conn):
    """공지 본문 · 참가비 안내 · 운영진 이름은 관리자 설정으로 바꾸고 공개 설정에 바로 반영된다."""
    s = tc.overview(conn, None, DURING)["settings"]
    assert s["host_label"] == "안산 삼총사" and "슈쇼슈" in s["fee_note"] and s["notice"] == ""
    tc.set_settings(conn, {"notice": "메리크리스마스 추억길드~\n팀 신청은 22일까지", "host_label": "운영진",
                           "fee_note": "팀장이 택배로 보내 주세요."})
    s = tc.overview(conn, None, DURING)["settings"]
    assert s["notice"].startswith("메리크리스마스") and s["host_label"] == "운영진"
    with pytest.raises(tc.ContestError):
        tc.set_settings(conn, {"notice": "가" * 3001})
    with pytest.raises(tc.ContestError):
        tc.set_settings(conn, {"team_deadline": "12월 22일"})


def test_team_board_is_team_only(conn):
    team_with(conn, 1, [2], "팀A")
    team_with(conn, 3, [4], "팀B")
    tc.add_team_post(conn, 1, "왼쪽 위에 별 놓자")
    tc.add_team_post(conn, 2, "좋아요")
    a = tc.team_posts(conn, 2)
    assert a["team"] == "팀A" and [p["body"] for p in a["posts"]] == ["좋아요", "왼쪽 위에 별 놓자"]
    assert [p["mine"] for p in a["posts"]] == [True, False]
    assert tc.team_posts(conn, 3)["posts"] == []  # 다른 팀 글은 안 보인다
    assert err(tc.team_posts, conn, 5) == 403  # 팀 없는 길드원
    assert err(tc.team_posts, conn, 99) == 403  # 길드 밖
    assert err(tc.add_team_post, conn, 1, "") == 400
    post_id = a["posts"][1]["id"]
    assert err(tc.delete_team_post, conn, 3, post_id) == 404  # 다른 팀 사람은 못 지움
    assert err(tc.delete_team_post, conn, 2, post_id) == 404  # 남의 글은 못 지움
    assert len(tc.delete_team_post(conn, 1, post_id)["posts"]) == 1
    # 팀을 나가면 더 볼 수 없고, 팀이 없어지면 글도 지운다
    tc.leave_team(conn, 3, DURING)
    tc.leave_team(conn, 4, DURING)
    assert conn.execute("SELECT COUNT(*) FROM tree_contest_team_posts").fetchone()[0] == 1


def test_board_photos_follow_board_visibility(conn):
    team_with(conn, 1, [2], "팀A")
    team_with(conn, 3, [4], "팀B")
    tc.register_nickname(conn, 5, "닉5")  # 팀 없는 길드원
    # 팀 게시판 사진: 그 팀만
    t = tc.upload_photo(conn, 1, "team", JPEG)["id"]
    assert tc.get_photo(conn, 1, t)[1] == "image/jpeg"
    assert err(tc.get_photo, conn, 2, t) == 404  # 아직 글에 안 붙은 사진은 올린 사람만
    assert err(tc.add_team_post, conn, 2, "", [t]) == 400  # 남의 사진은 못 붙임
    board = tc.add_team_post(conn, 1, "", [t])  # 사진만 올려도 된다
    assert board["posts"][0]["photos"] == [t] and board["posts"][0]["body"] == ""
    assert tc.get_photo(conn, 2, t)[0] == JPEG
    assert err(tc.get_photo, conn, 3, t) == 404  # 다른 팀
    assert err(tc.get_photo, conn, 5, t) == 404  # 팀 없는 길드원
    assert err(tc.get_photo, conn, None, t) == 401
    assert err(tc.add_team_post, conn, 1, "또", [t]) == 400  # 이미 붙은 사진
    # 참가자 게시판 사진: 참가 팀 사람 모두
    b = tc.upload_photo(conn, 3, "board", JPEG)["id"]
    assert err(tc.add_team_post, conn, 3, "x", [b]) == 400  # 붙일 곳이 다르면 안 됨
    tc.add_post(conn, 3, "우리 진행 상황", [b])
    space = tc.participant_space(conn, 1, DURING)
    assert space["posts"][0]["photos"] == [b]
    assert tc.get_photo(conn, 1, b)[0] == JPEG
    assert err(tc.get_photo, conn, 5, b) == 404
    # 검사
    assert err(tc.upload_photo, conn, 5, "board", JPEG) == 403
    assert err(tc.upload_photo, conn, 1, "board", b"not image") == 400
    assert err(tc.upload_photo, conn, 1, "notice", JPEG) == 400
    many = [tc.upload_photo(conn, 1, "board", JPEG)["id"] for _ in range(4)]
    assert err(tc.add_post, conn, 1, "x", many) == 400
    # 글을 지우면 사진도 지운다, 팀이 없어지면 팀 사진도 지운다
    tc.delete_post(conn, 3, space["posts"][0]["id"])
    assert err(tc.get_photo, conn, 3, b) == 404
    tc.leave_team(conn, 1, DURING)
    tc.leave_team(conn, 2, DURING)
    assert conn.execute("SELECT COUNT(*) FROM tree_contest_photos WHERE scope='team'").fetchone()[0] == 0


def test_notice_photos_admin_only_and_public(conn):
    photos = tc.admin_add_notice_photo(conn, JPEG, "  포스터  ")
    assert photos == [{"id": photos[0]["id"], "caption": "포스터"}]
    pid = photos[0]["id"]
    assert tc.get_photo(conn, None, pid)[0] == JPEG  # 공지 사진은 로그인 없이도
    assert tc.overview(conn, None, DURING)["notice_photos"] == photos
    assert tc.admin_view(conn, DURING)["notice_photos"] == photos
    assert tc.admin_update_notice_photo(conn, pid, "1일차 진행")[0]["caption"] == "1일차 진행"
    with tc.use_contest("other-event"):
        assert tc.overview(conn, None, DURING)["notice_photos"] == []  # 이벤트마다 따로
        assert err(tc.get_photo, conn, None, pid) == 404
    assert tc.admin_delete_notice_photo(conn, pid) == []
    assert err(tc.admin_delete_notice_photo, conn, pid) == 404


def test_other_teams_images_hidden_until_vote_opens(conn):
    tc.set_settings(conn, {"vote_open": "2026-12-25T00:00:00"})
    team_with(conn, 1, [2, 3])
    tc.submit_image(conn, 1, JPEG, DURING)
    team_with(conn, 4, [], "다른팀")
    assert tc.overview(conn, 4, DURING)["phase"]["images_open"] is False
    assert tc.team_image(conn, 2, 1, DURING) == (JPEG, "image/jpeg")  # 우리 팀
    assert err(tc.team_image, conn, 4, 1, DURING) == 403              # 다른 팀
    assert err(tc.team_image, conn, 5, 1, DURING) == 403              # 팀 없는 길드원
    assert tc.admin_team_image(conn, 1) == (JPEG, "image/jpeg")
    assert tc.team_image(conn, 5, 1, datetime(2026, 12, 25, 0, 0, tzinfo=KST)) == (JPEG, "image/jpeg")
    tc.set_settings(conn, {"features": {"teams": True, "image": True, "vote": False, "fee": False}})
    assert tc.team_image(conn, 5, 1, DURING) == (JPEG, "image/jpeg")  # 투표가 없으면 바로 공개


def test_long_team_name_and_posts_are_allowed(conn):
    for uid, nick in ((1, "닉1"), (2, "닉2")):
        tc.register_nickname(conn, uid, nick)
    long_name = "눈 내리는 행복한 마을에서 밤새 트리를 꾸미는 안산 삼총사와 친구들 🎄"
    assert len(long_name) > 20
    assert tc.create_team(conn, 1, long_name, DURING)["team"]["name"] == long_name
    assert err(tc.create_team, conn, 2, "  ", DURING) == 400
    assert err(tc.create_team, conn, 2, "가" * (tc.TEAM_NAME_MAX + 1), DURING) == 400
    tc.add_post(conn, 1, "가" * tc.POST_MAX)
    assert err(tc.add_post, conn, 1, "가" * (tc.POST_MAX + 1)) == 400
    tc.add_team_post(conn, 1, "가" * tc.TEAM_POST_MAX)
    items = [{"id": 3010000, "x": 1, "y": 1}] * tc.LAYOUT_MAX_ITEMS
    assert len(tc.save_layout(conn, 1, {"bg": "tree", "items": items})["layout"]["items"]) == tc.LAYOUT_MAX_ITEMS
    assert err(tc.save_layout, conn, 1, {"bg": "tree", "items": items + items[:1]}) == 400


def test_title_rules_and_visibility(conn):
    tc.set_settings(conn, {"vote_open": "2026-12-25T00:00:00"})
    team_with(conn, 1, [2, 3], "A")
    tc.submit_image(conn, 1, JPEG, DURING)
    team_with(conn, 4, [5, 6], "B")
    tc.submit_image(conn, 4, JPEG, DURING)

    def titles(uid, now):
        return [t["title"] for t in tc.overview(conn, uid, now)["teams"]]

    # 이미지를 낸 뒤에도 팀장은 마감 전까지 고친다
    assert tc.set_title(conn, 1, "  눈 오는\n 밤  ", DURING)["team"]["title"] == "눈 오는 밤"
    assert tc.set_title(conn, 2, "팀원이 고침", DURING)["team"]["title"] == "팀원이 고침"  # 팀장이 아니어도
    assert tc.my_status(conn, 1)["team"]["title"] == "팀원이 고침"
    tc.set_title(conn, 1, "눈 오는 밤", DURING)
    assert err(tc.set_title, conn, 7, "팀 없음", DURING) in (400, 404)
    assert err(tc.set_title, conn, 99, "외부인", DURING) == 403
    assert err(tc.set_title, conn, 1, "가" * (tc.TITLE_MAX + 1), DURING) == 400
    assert err(tc.set_title, conn, 1, "늦음", AFTER_SUBMIT) == 409
    assert tc.team_image(conn, 1, 1, DURING) == (JPEG, "image/jpeg")  # 이미지는 그대로

    # 투표 전에는 우리 팀만, 그 뒤에는 길드원만
    assert titles(2, DURING) == ["눈 오는 밤", ""]
    assert titles(4, DURING) == ["", ""] and titles(7, DURING) == ["", ""] and titles(None, DURING) == ["", ""]
    assert "눈 오는 밤" not in repr(tc.participant_space(conn, 4, DURING))
    opened = datetime(2026, 12, 25, 0, 0, tzinfo=KST)
    assert titles(4, opened) == ["눈 오는 밤", ""]
    assert titles(99, opened) == ["", ""] and titles(None, opened) == ["", ""]

    # 운영진은 마감 뒤에도 고치거나 비운다
    tc.admin_team_action(conn, 2, "title", "산타 마을")
    assert [t["title"] for t in tc.admin_view(conn, AFTER_SUBMIT)["teams"]] == ["눈 오는 밤", "산타 마을"]
    tc.admin_team_action(conn, 2, "title", "")
    assert tc.admin_view(conn, AFTER_SUBMIT)["teams"][1]["title"] == ""


def test_title_column_is_added_without_touching_teams(conn):
    team_with(conn, 1, [2, 3], "A")
    tc.submit_image(conn, 1, JPEG, DURING)
    conn.execute("ALTER TABLE tree_contest_teams DROP COLUMN title")  # 예전 DB
    before = [tuple(r) for r in conn.execute("SELECT * FROM tree_contest_teams")]
    tc.ensure_tables(conn)
    tc.ensure_tables(conn)
    after = [tuple(r) for r in conn.execute("SELECT * FROM tree_contest_teams")]
    assert after == [r + ("",) for r in before]
