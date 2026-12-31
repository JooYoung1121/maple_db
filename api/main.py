"""FastAPI application entry point"""
import asyncio
import os
import secrets
import sys
from pathlib import Path

# 배포 환경에 관리자 비밀번호가 없더라도 공개 서비스는 기동하되,
# 관리자 기능은 추측할 수 없는 프로세스 전용 값으로 잠근다.
if not os.environ.get("GAME_ADMIN_PASSWORD", "").strip():
    os.environ["GAME_ADMIN_PASSWORD"] = secrets.token_urlsafe(48)
    print("[startup] GAME_ADMIN_PASSWORD missing; admin actions are locked")

# Ensure project root is on sys.path so crawler package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from crawler.db import init_db, get_connection
from api.routes import search, items, mobs, maps, npcs, quests, export, skills, admin, bimae, scroll_rankings, community
from api.routes import efficiency
from api.routes import maple_land
from api.routes import neo_tokyo
from api.routes import worldcup
from api.routes import codi
from api.routes import versus
from api.routes import hunt_market, itemchart
from api.routes import game_results
from api.routes import hunt_records
from api.routes import guild
from api.routes import guild_members
from api.routes import guild_boss
from api.routes import fee_records
from api.routes import discord_admin
from api.routes import free_board
from api.routes import info_board
from api.routes import fortune
from api.routes import maker
from api.routes import quiz
from api.routes import weekly_news
from api.routes import skill_sim
from api.routes import channels
from api.routes import daily_mob
from api.routes import events
from api.routes import kakao_bot
from api.routes import museum
from api.routes import mapletle
from api.routes import boss_timer
from api.routes import enhance_showcase
from api.routes import icon_proxy
from api.routes import og
from api.routes import guild_attendance
from api.routes import chosung
from api.routes import brain
from api.routes import auth
from api.routes import field_boss
from api.routes import guild_events
from api.routes import tree_contest
from api.routes import guild_contests
from api.routes import data_edits
from api.routes import mcp
from api.routes import guild_settlements
from api.routes import playground
from api.routes import liar
from api.routes import notifications
from api.routes import recruit_card
from api.routes import ox_quiz
from api.routes import analytics
from api.routes import route_finder
from api.discord_bot import start_bot, get_bot
from api import notify


def _env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def _crawl_interval_seconds() -> int:
    raw = os.environ.get("MAPLE_LAND_CRAWL_INTERVAL_MINUTES", "30")
    try:
        minutes = int(raw)
    except ValueError:
        minutes = 30
    return max(minutes, 5) * 60


async def _maple_land_crawl_job():
    """Periodically check MapleLand/Tespia notice boards."""
    interval = _crawl_interval_seconds()
    while True:
        conn = None
        try:
            from crawler.parsers.maple_land import crawl_maple_land
            from crawler.client import ThrottledClient
            conn = get_connection()
            # 크롤링 전 기존 post_id 목록 스냅샷
            existing_ids = {
                r[0] for r in conn.execute("SELECT post_id FROM maple_land_posts").fetchall()
            }
            async with ThrottledClient() as client:
                n = await crawl_maple_land(conn, client, force=False, refresh_lists=True)
                if n:
                    print(f"[scheduler] maple-land 신규 {n}건 저장")
                    new_posts = conn.execute(
                        "SELECT post_id, title, url, category, board FROM maple_land_posts WHERE post_id NOT IN ({})".format(
                            ",".join("?" for _ in existing_ids)
                        ) if existing_ids else "SELECT post_id, title, url, category, board FROM maple_land_posts",
                        list(existing_ids) if existing_ids else [],
                    ).fetchall()
                    # 카카오봇 알림 큐 (디스코드와 독립 — 기기가 폴링해서 방에 전송)
                    try:
                        from api.routes.kakao_bot import queue_outbox, _site
                        for post in new_posts:
                            board_label = "이벤트" if post["board"] == "events" else "공지"
                            queue_outbox(
                                conn,
                                f"📢 메랜 공홈 새 {board_label}\n{post['title']}\n"
                                f"공홈 원문: {post['url']}\n"
                                f"추억길드 공홈: {_site()}/news?post={post['post_id']}",
                            )
                    except Exception as ke:
                        print(f"[kakao-bot] 알림 큐 적재 오류: {ke}")
                    # 개인 DM 알림 — 빈 DB 를 처음 채울 때는 보내지 않는다
                    if existing_ids:
                        try:
                            notify.announce_official(new_posts)
                        except Exception as ne:
                            print(f"[notify] 공홈 알림 오류: {ne}")
                    # 디스코드 알림
                    bot = get_bot()
                    if bot and bot.is_ready():
                        for post in new_posts:
                            try:
                                await bot.send_maple_land_embed(
                                    post["title"], post["url"],
                                    post["category"], post["board"],
                                    post_id=post["post_id"],
                                )
                            except Exception as be:
                                print(f"[discord] 알림 오류: {be}")
        except Exception as e:
            print(f"[scheduler] maple-land 크롤링 오류: {e}")
        finally:
            if conn is not None:
                conn.close()
        await asyncio.sleep(interval)


def _community_interval_seconds() -> int:
    raw = os.environ.get("COMMUNITY_CRAWL_INTERVAL_MINUTES", "360")
    try:
        minutes = int(raw)
    except ValueError:
        minutes = 360
    return max(minutes, 30) * 60


def _reminder_hour() -> int:
    raw = os.environ.get("WEEKLY_REMINDER_HOUR", "8")
    try:
        return min(max(int(raw), 0), 23)
    except ValueError:
        return 8


async def _maybe_send_weekly_news_reminder(conn):
    """주간 메랜 발행 리마인더 전송 (주 1회 중복 방지). 시각 판단은 호출부가 담당."""
    from datetime import datetime, timedelta, timezone

    kst = timezone(timedelta(hours=9))
    now = datetime.now(kst)
    monday = now - timedelta(days=now.weekday())
    week_start = (monday - timedelta(days=7)).strftime("%Y-%m-%d")
    week_end = (monday - timedelta(days=1)).strftime("%Y-%m-%d")

    row = conn.execute(
        "SELECT value FROM bot_settings WHERE key='weekly_news_reminder_sent_week'"
    ).fetchone()
    if row and row[0] == week_start:
        return  # 이번 주 이미 전송

    bot = get_bot()
    if not bot or not bot.is_ready():
        return

    official = conn.execute(
        "SELECT COUNT(*) FROM maple_land_posts "
        "WHERE REPLACE(COALESCE(published_at, SUBSTR(created_at, 1, 10)), '.', '-') BETWEEN ? AND ?",
        (week_start, week_end),
    ).fetchone()[0]
    community = conn.execute(
        "SELECT COUNT(*) FROM community_posts "
        "WHERE SUBSTR(COALESCE(published_at, first_seen_at), 1, 10) BETWEEN ? AND ?",
        (week_start, week_end),
    ).fetchone()[0]
    if official == 0 and community == 0:
        print("[scheduler] 주간 메랜 리마인더 스킵 — 발행 대상 주간 원자재 없음")
        return

    top_titles = [
        r[0] for r in conn.execute(
            "SELECT title FROM community_posts "
            "WHERE SUBSTR(COALESCE(published_at, first_seen_at), 1, 10) BETWEEN ? AND ? "
            "ORDER BY recommends DESC, views DESC LIMIT 3",
            (week_start, week_end),
        ).fetchall()
    ]

    await bot.send_weekly_news_reminder(week_start, week_end, official, community, top_titles)
    conn.execute(
        "INSERT INTO bot_settings (key, value) VALUES ('weekly_news_reminder_sent_week', ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (week_start,),
    )
    conn.commit()
    print(f"[scheduler] 주간 메랜 리마인더 전송 (공식 {official}건, 커뮤니티 {community}건)")


async def _community_crawl_job():
    """주간 뉴스 원자료 수집 — 디시 메이플랜드 갤러리 (하루 4회 기본)."""
    interval = _community_interval_seconds()
    while True:
        conn = None
        try:
            from crawler.parsers.dcinside import crawl_dcinside
            from crawler.client import ThrottledClient
            conn = get_connection()
            async with ThrottledClient() as client:
                n = await crawl_dcinside(conn, client)
                if n:
                    print(f"[scheduler] community(dcinside) {n}건 수집")
        except Exception as e:
            print(f"[scheduler] community 크롤링 오류: {e}")
        finally:
            if conn is not None:
                conn.close()
        await asyncio.sleep(interval)


def _channel_video_interval_seconds() -> int:
    raw = os.environ.get("CHANNEL_VIDEO_INTERVAL_MINUTES", "360")
    try:
        minutes = int(raw)
    except ValueError:
        minutes = 360
    return max(minutes, 30) * 60


async def _channel_video_job():
    """커뮤니티 채널 가이드 — 유튜브 최신 영상 수집 (기본 6시간)."""
    interval = _channel_video_interval_seconds()
    while True:
        try:
            from api.routes.channels import refresh_channel_videos
            n = await refresh_channel_videos()
            if n:
                print(f"[scheduler] 채널 영상 수집 — {n}개 채널 갱신")
        except Exception as e:
            print(f"[scheduler] 채널 영상 수집 오류: {e}")
        await asyncio.sleep(interval)


async def _weekly_reminder_job():
    """매주 월요일 WEEKLY_REMINDER_HOUR시(KST, 기본 8시)에 발행 리마인더 전송.

    재시작으로 정각을 놓친 경우에도 월요일 당일이면 즉시 캐치업한다
    (주간 중복 방지는 _maybe_send_weekly_news_reminder의 sent_week 키가 담당).
    """
    from datetime import datetime, timedelta, timezone

    kst = timezone(timedelta(hours=9))
    hour = _reminder_hour()
    while True:
        now = datetime.now(kst)
        # 캐치업: 월요일이고 발송 시각이 지났으면 바로 시도 (이미 보냈으면 내부에서 스킵)
        if now.weekday() == 0 and now.hour >= hour:
            try:
                conn = get_connection()
                await _maybe_send_weekly_news_reminder(conn)
                conn.close()
            except Exception as e:
                print(f"[scheduler] 주간 메랜 리마인더 오류: {e}")
            now = datetime.now(kst)

        # 다음 월요일 hour시까지 대기
        days_ahead = -now.weekday() % 7
        target = (now + timedelta(days=days_ahead)).replace(
            hour=hour, minute=0, second=0, microsecond=0
        )
        if target <= now:
            target += timedelta(days=7)
        print(f"[scheduler] 주간 메랜 리마인더 다음 발송: {target.strftime('%Y-%m-%d %H:%M')} KST")
        await asyncio.sleep(max((target - now).total_seconds(), 60))


async def _user_backup_job():
    """유저 데이터 백업 — 마지막 백업이 6시간 넘었으면 새로 뜬다(crawler/user_backup.py)."""
    from crawler import user_backup
    while True:
        try:
            age = user_backup.latest_age_hours()
            if user_backup.backup_dir() and (age is None or age >= 6):
                made = await asyncio.to_thread(user_backup.make_backup, "scheduled")
                print(f"[backup] 유저 데이터 백업 완료: {made}")
        except Exception as e:
            print(f"[backup] 유저 데이터 백업 실패: {e}")
        await asyncio.sleep(30 * 60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from api.admin_auth import is_strong
    if not is_strong():
        print("[startup] WARNING: GAME_ADMIN_PASSWORD is shorter than 12 characters; rotate it")
    # Startup: ensure DB and tables exist
    try:
        init_db().close()
        from crawler.audit_repairs import (
            repair_broken_icon_entities,
            repair_empty_reference_tables,
            repair_field_boss_visibility,
            repair_quest_conditions,
            repair_skill_classes,
        )
        repair_conn = get_connection()
        try:
            # 시드 동기화가 빠뜨린 레퍼런스 테이블은 시드 사본(start.sh 가 남김)에서 자가 복구
            repair_empty_reference_tables(repair_conn)
            repair_skill_classes(repair_conn)
            repair_quest_conditions(repair_conn)
            # 아이콘 원본이 404 인 엔티티 숨김 (mobs 는 additive 동기화라 시드로는 전달 안 됨)
            repair_broken_icon_entities(repair_conn)
            # 필드보스 정본 노출·동명 복제본 숨김 (is_hidden/is_boss 는 시드 동기화 대상이 아님)
            repair_field_boss_visibility(repair_conn)
            # 배포로 시드 값이 된 표에 승인된 길드원 수정을 다시 입힌다
            try:
                from api import data_edits as edits
                edits.ensure_tables(repair_conn)
                print(f"[startup] data edits: {edits.apply_all(repair_conn)}")
            except Exception as e:
                print(f"[startup] data edits warning: {e}")
            # 검색 인덱스는 매 기동마다 재구축한다 (0.3초 내외).
            # start.sh 시드 동기화는 mobs/maps/entity_names_en 행만 추가·갱신하고
            # search_index(FTS)는 건드리지 않아, 패치로 추가된 한글명(예: 10/8 말레이시아
            # '캄퐁 마을'·'바이크롤라')이 라이브 전역 검색에 잡히지 않던 문제의 원인이었다.
            # ensure_search_index 는 행 수·ID만 비교해 content 변경은 감지하지 못한다.
            from crawler.db import rebuild_search_index
            rebuild_search_index(repair_conn)
        finally:
            repair_conn.close()
    except Exception as e:
        print(f"[startup] DB init warning: {e}")
    # 날짜 형식 정규화 (구 파서 버그: YYYY.MM.DDN,NNN 형식 수정)
    try:
        conn = get_connection()
        conn.execute("""
            UPDATE maple_land_posts
            SET published_at = SUBSTR(published_at, 1, 10)
            WHERE published_at IS NOT NULL AND LENGTH(published_at) > 10
        """)
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[startup] date normalize warning: {e}")
    crawl_task = None
    if _env_bool("MAPLE_LAND_CRAWLER_ENABLED", True):
        crawl_task = asyncio.create_task(_maple_land_crawl_job())
    else:
        print("[scheduler] maple-land crawler disabled")
    community_task = None
    if _env_bool("COMMUNITY_CRAWLER_ENABLED", True):
        community_task = asyncio.create_task(_community_crawl_job())
    else:
        print("[scheduler] community crawler disabled")
    reminder_task = None
    if _env_bool("WEEKLY_REMINDER_ENABLED", True):
        reminder_task = asyncio.create_task(_weekly_reminder_job())
    else:
        print("[scheduler] weekly reminder disabled")
    channel_video_task = None
    if _env_bool("CHANNEL_VIDEO_CRAWLER_ENABLED", True):
        channel_video_task = asyncio.create_task(_channel_video_job())
    else:
        print("[scheduler] channel video crawler disabled")
    bot_task = asyncio.create_task(start_bot())
    backup_task = asyncio.create_task(_user_backup_job())
    liar_card_task = asyncio.create_task(liar.card_job())
    yield
    backup_task.cancel()
    liar_card_task.cancel()
    if crawl_task:
        crawl_task.cancel()
    if community_task:
        community_task.cancel()
    if reminder_task:
        reminder_task.cancel()
    if channel_video_task:
        channel_video_task.cancel()
    bot_task.cancel()


app = FastAPI(
    title="MapleStory Land API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1024)

app.include_router(search.router, prefix="/api")
app.include_router(items.router, prefix="/api")
app.include_router(mobs.router, prefix="/api")
app.include_router(efficiency.router, prefix="/api")
app.include_router(maps.router, prefix="/api")
app.include_router(npcs.router, prefix="/api")
app.include_router(quests.router, prefix="/api")
app.include_router(export.router, prefix="/api")
app.include_router(skills.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
app.include_router(bimae.router, prefix="/api")
app.include_router(scroll_rankings.router, prefix="/api")
app.include_router(community.router, prefix="/api")
app.include_router(maple_land.router, prefix="/api")
app.include_router(neo_tokyo.router, prefix="/api")
app.include_router(game_results.router, prefix="/api")
app.include_router(hunt_records.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(route_finder.router, prefix="/api")
app.include_router(worldcup.router, prefix="/api")
app.include_router(codi.router, prefix="/api")
app.include_router(versus.router, prefix="/api")
app.include_router(guild.router, prefix="/api")
app.include_router(guild_members.router, prefix="/api")
app.include_router(guild_boss.router, prefix="/api")
app.include_router(fee_records.router, prefix="/api")
app.include_router(discord_admin.router, prefix="/api")
app.include_router(notifications.router, prefix="/api")
app.include_router(free_board.router, prefix="/api")
app.include_router(info_board.router, prefix="/api")
app.include_router(itemchart.router, prefix="/api")
app.include_router(hunt_market.router, prefix="/api")
app.include_router(fortune.router, prefix="/api")
app.include_router(maker.router, prefix="/api")
app.include_router(quiz.router, prefix="/api")
app.include_router(weekly_news.router, prefix="/api")
app.include_router(skill_sim.router, prefix="/api")
app.include_router(channels.router, prefix="/api")
app.include_router(daily_mob.router, prefix="/api")
app.include_router(events.router, prefix="/api")
app.include_router(kakao_bot.router, prefix="/api")
app.include_router(museum.router, prefix="/api")
app.include_router(mapletle.router, prefix="/api")
app.include_router(boss_timer.router, prefix="/api")
app.include_router(enhance_showcase.router, prefix="/api")
app.include_router(icon_proxy.router, prefix="/api")
app.include_router(guild_attendance.router, prefix="/api")
app.include_router(chosung.router, prefix="/api")
app.include_router(brain.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(field_boss.router, prefix="/api")
app.include_router(guild_events.router, prefix="/api")
app.include_router(tree_contest.router, prefix="/api")
app.include_router(guild_contests.router, prefix="/api")
app.include_router(data_edits.router, prefix="/api")
app.include_router(mcp.router, prefix="/api")
app.include_router(mcp.well_known)
app.include_router(guild_settlements.router, prefix="/api")
app.include_router(playground.router, prefix="/api")
app.include_router(liar.router, prefix="/api")
app.include_router(recruit_card.router, prefix="/api")
app.include_router(ox_quiz.router, prefix="/api")
app.include_router(og.router, prefix="/api")


@app.get("/api/health")
def health():
    conn = None
    try:
        conn = get_connection()
        for table in ('mobs', 'skills', 'quests'):
            if not conn.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchone():
                raise RuntimeError('Reference data not ready')
        from crawler.user_backup import latest_age_hours
        age = latest_age_hours()
        return {"status": "ok", "database": "ready",
                "backup_age_hours": None if age is None else round(age, 1)}
    except Exception:
        raise HTTPException(status_code=503, detail='Database not ready')
    finally:
        if conn is not None:
            conn.close()
