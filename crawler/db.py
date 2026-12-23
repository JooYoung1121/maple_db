"""SQLite 스키마 + FTS5 설정"""
import json
import sqlite3
from pathlib import Path
from .config import DB_PATH, DATA_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT,
    subcategory TEXT,
    level_req INTEGER DEFAULT 0,
    job_req TEXT,
    stats TEXT,
    description TEXT,
    icon_url TEXT,
    source_url TEXT,
    last_crawled_at TEXT
);

CREATE TABLE IF NOT EXISTS mobs (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    level INTEGER DEFAULT 0,
    hp INTEGER DEFAULT 0,
    mp INTEGER DEFAULT 0,
    exp INTEGER DEFAULT 0,
    defense INTEGER DEFAULT 0,
    accuracy INTEGER DEFAULT 0,
    evasion INTEGER DEFAULT 0,
    is_boss INTEGER DEFAULT 0,
    icon_url TEXT,
    source_url TEXT,
    last_crawled_at TEXT
);

CREATE TABLE IF NOT EXISTS mob_drops (
    mob_id INTEGER NOT NULL,
    item_id INTEGER NOT NULL,
    item_name TEXT,
    drop_rate REAL,
    -- 확률 수치의 출처: 'mapledb'(메랜DB 동기화) | 'community'(실측) | 'maplekibun'(옛메 블로그 참고값)
    drop_rate_source TEXT,
    -- 드랍 '목록'의 검증 출처 (예: 'community' = 몬스터북·툴팁 스크린샷 목록 검증) — 확률 실측과 별개
    list_source TEXT,
    PRIMARY KEY (mob_id, item_id),
    FOREIGN KEY (mob_id) REFERENCES mobs(id),
    FOREIGN KEY (item_id) REFERENCES items(id)
);

CREATE TABLE IF NOT EXISTS mob_spawns (
    mob_id INTEGER NOT NULL,
    map_id INTEGER NOT NULL,
    map_name TEXT,
    PRIMARY KEY (mob_id, map_id),
    FOREIGN KEY (mob_id) REFERENCES mobs(id),
    FOREIGN KEY (map_id) REFERENCES maps(id)
);

CREATE TABLE IF NOT EXISTS maps (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    street_name TEXT,
    area TEXT,
    return_map_id INTEGER,
    source_url TEXT,
    last_crawled_at TEXT
);

CREATE TABLE IF NOT EXISTS npcs (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    map_id INTEGER,
    map_name TEXT,
    description TEXT,
    icon_url TEXT,
    source_url TEXT,
    last_crawled_at TEXT
);

CREATE TABLE IF NOT EXISTS quests (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    level_req INTEGER DEFAULT 0,
    npc_start TEXT,
    npc_end TEXT,
    rewards TEXT,
    description TEXT,
    source_url TEXT,
    last_crawled_at TEXT
);

CREATE TABLE IF NOT EXISTS blog_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    url TEXT UNIQUE,
    category TEXT,
    content TEXT,
    published_at TEXT,
    last_crawled_at TEXT
);

-- 엔티티별 영문명 (멀티소스 지원)
CREATE TABLE IF NOT EXISTS entity_names_en (
    entity_type TEXT NOT NULL,
    entity_id   INTEGER NOT NULL,
    name_en     TEXT NOT NULL,
    source      TEXT NOT NULL,
    source_url  TEXT,
    last_crawled_at TEXT,
    PRIMARY KEY (entity_type, entity_id, source)
);

-- maplestory.io API 응답 캐시
CREATE TABLE IF NOT EXISTS maplestory_io_cache (
    entity_type TEXT NOT NULL,
    entity_id   INTEGER NOT NULL,
    name_en     TEXT,
    data_json   TEXT,
    last_crawled_at TEXT,
    PRIMARY KEY (entity_type, entity_id)
);

-- 티스토리 인덱스 링크 (빅뱅 이전/이후 분류)
CREATE TABLE IF NOT EXISTS tistory_index_links (
    url     TEXT PRIMARY KEY,
    section TEXT NOT NULL,
    title   TEXT,
    crawled INTEGER DEFAULT 0
);

-- Hidden Street 엔티티
CREATE TABLE IF NOT EXISTS hidden_street_entities (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    slug        TEXT NOT NULL,
    name_en     TEXT NOT NULL,
    maple_id    INTEGER,
    data_json   TEXT,
    source_url  TEXT,
    last_crawled_at TEXT,
    UNIQUE(entity_type, slug)
);

CREATE TABLE IF NOT EXISTS skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_class TEXT NOT NULL,
    job_branch TEXT,
    skill_name TEXT NOT NULL,
    master_level INTEGER,
    skill_type TEXT,
    description TEXT,
    level_data TEXT,
    source_post_url TEXT,
    UNIQUE(job_class, skill_name)
);

CREATE TABLE IF NOT EXISTS bimae_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT NOT NULL,
    job_class TEXT,
    level INTEGER,
    reason TEXT,
    image_url TEXT,
    author TEXT DEFAULT '익명',
    created_at TEXT DEFAULT (datetime('now')),
    upvotes INTEGER DEFAULT 0,
    downvotes INTEGER DEFAULT 0
);

-- bimae_posts 정렬 성능 인덱스
CREATE INDEX IF NOT EXISTS idx_bimae_created_at ON bimae_posts(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_bimae_upvotes ON bimae_posts(upvotes DESC);
CREATE INDEX IF NOT EXISTS idx_bimae_downvotes ON bimae_posts(downvotes DESC);

CREATE TABLE IF NOT EXISTS scroll_rankings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT NOT NULL,
    equipment_type TEXT NOT NULL,
    scroll_type TEXT NOT NULL,
    slot_count INTEGER NOT NULL,
    success_count INTEGER NOT NULL,
    total_stat_gain TEXT,
    scroll_detail TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS community_polls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    options_json TEXT NOT NULL,
    vote_counts_json TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS community_poll_votes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    poll_id INTEGER NOT NULL,
    option_index INTEGER NOT NULL,
    voter_ip TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now')),
    UNIQUE(poll_id, voter_ip)
);

CREATE TABLE IF NOT EXISTS maple_land_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id TEXT UNIQUE,
    source TEXT DEFAULT 'main',
    board TEXT NOT NULL,
    category TEXT,
    title TEXT NOT NULL,
    content TEXT,
    content_html TEXT,
    url TEXT UNIQUE,
    published_at TEXT,
    last_crawled_at TEXT,
    content_hash TEXT,
    updated_at TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- 커뮤니티 원자료 (주간 뉴스 소스 — 발췌+링크+지표만 저장, 전문 미러 금지)
CREATE TABLE IF NOT EXISTS community_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_post_id TEXT NOT NULL,
    board TEXT,
    title TEXT NOT NULL,
    excerpt TEXT,
    url TEXT NOT NULL,
    author TEXT,
    views INTEGER DEFAULT 0,
    recommends INTEGER DEFAULT 0,
    comment_count INTEGER DEFAULT 0,
    is_recommended INTEGER DEFAULT 0,
    has_image INTEGER DEFAULT 0,
    published_at TEXT,
    first_seen_at TEXT DEFAULT (datetime('now')),
    last_seen_at TEXT DEFAULT (datetime('now')),
    UNIQUE(source, source_post_id)
);

CREATE INDEX IF NOT EXISTS idx_community_posts_week
    ON community_posts(source, published_at, recommends DESC);

-- 주간 메랜 발행본 (주간 뉴스 페이지)
CREATE TABLE IF NOT EXISTS weekly_news_issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_no INTEGER NOT NULL UNIQUE,
    title TEXT NOT NULL,
    week_start TEXT NOT NULL,
    week_end TEXT NOT NULL,
    content_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'published',
    published_at TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_weekly_news_week_start
    ON weekly_news_issues(week_start);

-- 주간 메랜 합성 이미지 (표지·카드뉴스, 로컬 렌더 후 발행 시 업로드)
CREATE TABLE IF NOT EXISTS weekly_news_images (
    issue_no INTEGER NOT NULL,
    slot TEXT NOT NULL,               -- 'cover' | 'card-1' | ...
    mime TEXT NOT NULL DEFAULT 'image/png',
    data BLOB NOT NULL,
    created_at TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (issue_no, slot)
);

CREATE TABLE IF NOT EXISTS game_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_type TEXT NOT NULL,
    participants_json TEXT NOT NULL,
    winner TEXT NOT NULL,
    result_json TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS quiz_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT NOT NULL,
    score INTEGER NOT NULL,
    total INTEGER NOT NULL,
    best_streak INTEGER NOT NULL DEFAULT 0,
    category TEXT NOT NULL DEFAULT 'all',
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_quiz_scores_rank ON quiz_scores(total, score DESC, best_streak DESC);

CREATE TABLE IF NOT EXISTS guild_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_type TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT,
    author TEXT DEFAULT '추억길드',
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS guild_members (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nickname TEXT NOT NULL UNIQUE,
  job TEXT NOT NULL,
  level INTEGER NOT NULL,
  rank TEXT NOT NULL,
  alias TEXT,
  note TEXT,
  updated_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS boss_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  boss_name TEXT NOT NULL,
  character_name TEXT NOT NULL,
  try_number INTEGER NOT NULL DEFAULT 1,
  cleared_at TEXT NOT NULL,
  drops TEXT,
  note TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS boss_recruitments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  boss_name TEXT NOT NULL,
  author TEXT NOT NULL,
  message TEXT,
  scheduled_at TEXT,
  max_members INTEGER DEFAULT 6,
  participants_json TEXT DEFAULT '[]',
  status TEXT DEFAULT 'open',
  created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS fee_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  calc_type TEXT NOT NULL,
  input_json TEXT NOT NULL,
  result_json TEXT NOT NULL,
  note TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS bot_settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

-- 디스코드 자유 대화/Gemini 일일 사용량 (한국 시간 날짜 기준)
CREATE TABLE IF NOT EXISTS discord_ai_usage (
  guild_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  usage_date TEXT NOT NULL,
  request_count INTEGER NOT NULL DEFAULT 0,
  search_count INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT DEFAULT (datetime('now')),
  PRIMARY KEY (guild_id, user_id, usage_date)
);

CREATE INDEX IF NOT EXISTS idx_discord_ai_usage_guild_date
  ON discord_ai_usage(guild_id, usage_date);

-- 디스코드 서버 구성원이 직접 등록하는 공유 메모
CREATE TABLE IF NOT EXISTS discord_bot_memories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  guild_id TEXT NOT NULL,
  memory_key TEXT NOT NULL,
  normalized_key TEXT NOT NULL,
  content TEXT NOT NULL,
  author_id TEXT NOT NULL,
  author_name TEXT,
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now')),
  UNIQUE(guild_id, normalized_key)
);

CREATE INDEX IF NOT EXISTS idx_discord_bot_memories_guild
  ON discord_bot_memories(guild_id);

CREATE TABLE IF NOT EXISTS free_board_posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nickname TEXT NOT NULL,
  title TEXT NOT NULL,
  content TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS free_board_comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL,
  nickname TEXT NOT NULL,
  content TEXT NOT NULL,
  upvotes INTEGER DEFAULT 0,
  created_at TEXT DEFAULT (datetime('now')),
  FOREIGN KEY (post_id) REFERENCES free_board_posts(id)
);

CREATE TABLE IF NOT EXISTS free_board_comment_votes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  comment_id INTEGER NOT NULL,
  voter_ip TEXT NOT NULL,
  UNIQUE(comment_id, voter_ip),
  FOREIGN KEY (comment_id) REFERENCES free_board_comments(id)
);

-- 정보공유 게시판 (엑셀 업로드 지원: 표 뷰 JSON + 원본 스타일 HTML)
CREATE TABLE IF NOT EXISTS info_posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nickname TEXT NOT NULL,
  title TEXT NOT NULL,
  content TEXT,
  excel_filename TEXT,
  excel_json TEXT,
  excel_html TEXT,
  upvotes INTEGER DEFAULT 0,
  views INTEGER DEFAULT 0,
  created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS info_post_votes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL,
  voter_ip TEXT NOT NULL,
  UNIQUE(post_id, voter_ip),
  FOREIGN KEY (post_id) REFERENCES info_posts(id)
);

CREATE TABLE IF NOT EXISTS info_comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL,
  nickname TEXT NOT NULL,
  content TEXT NOT NULL,
  upvotes INTEGER DEFAULT 0,
  created_at TEXT DEFAULT (datetime('now')),
  FOREIGN KEY (post_id) REFERENCES info_posts(id)
);

CREATE TABLE IF NOT EXISTS info_comment_votes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  comment_id INTEGER NOT NULL,
  voter_ip TEXT NOT NULL,
  UNIQUE(comment_id, voter_ip),
  FOREIGN KEY (comment_id) REFERENCES info_comments(id)
);

-- 오늘의 운세 캐시 (같은 조합 최대 3개)
CREATE TABLE IF NOT EXISTS fortune_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cache_date TEXT NOT NULL,
    zodiac TEXT NOT NULL,
    constellation TEXT NOT NULL,
    job TEXT NOT NULL,
    maple_fortune TEXT NOT NULL,
    real_fortune TEXT NOT NULL,
    lucky_monster TEXT,
    lucky_map TEXT,
    lucky_item TEXT,
    enhance_luck INTEGER DEFAULT 3,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_fortune_lookup
    ON fortune_cache(cache_date, zodiac, constellation, job);

-- 운세 Rate Limiting
CREATE TABLE IF NOT EXISTS fortune_rate_limit (
    ip TEXT NOT NULL,
    request_date TEXT NOT NULL,
    request_count INTEGER DEFAULT 1,
    last_request_at REAL NOT NULL,
    PRIMARY KEY (ip, request_date)
);

-- 코디 자랑 갤러리 (유저 데이터 — 시드 금지)
CREATE TABLE IF NOT EXISTS codi_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT NOT NULL,
    title TEXT NOT NULL,
    outfit_json TEXT NOT NULL,
    likes INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS codi_post_votes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER NOT NULL,
    voter_ip TEXT NOT NULL,
    UNIQUE(post_id, voter_ip),
    FOREIGN KEY (post_id) REFERENCES codi_posts(id)
);

-- 주간 메랜 댓글 (유저 데이터 — 시드 동기화 금지, 작성은 디스코드 로그인 전용)
CREATE TABLE IF NOT EXISTS weekly_comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_no INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);

-- 디스코드 로그인 계정 (유저 데이터 — 시드 동기화 금지)
-- 사냥 정산 기록: 유저 데이터. 배포 SEED_TABLES에 포함하지 않는다.
CREATE TABLE IF NOT EXISTS hunt_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    client_key TEXT NOT NULL,
    visibility TEXT NOT NULL DEFAULT 'private',
    map_name TEXT NOT NULL,
    job TEXT NOT NULL,
    level INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, client_key)
);
CREATE INDEX IF NOT EXISTS idx_hunt_public ON hunt_records(visibility, id DESC);
CREATE INDEX IF NOT EXISTS idx_hunt_owner ON hunt_records(user_id, id DESC);

-- 페이지 사용량 일별 집계 (익명 카운터, 유저 활동 데이터 — 시드 동기화 금지)
CREATE TABLE IF NOT EXISTS page_views_daily (
    day TEXT NOT NULL,
    path TEXT NOT NULL,
    views INTEGER NOT NULL DEFAULT 0,
    visitors INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, path)
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT NOT NULL UNIQUE,
    username TEXT,
    global_name TEXT,
    avatar_url TEXT,
    guild_member INTEGER DEFAULT 0,   -- 추억길드 디스코드 서버 멤버 여부
    guild_nick TEXT,                  -- 길드 서버 별명
    guild_roles TEXT,                 -- 역할 이름 JSON 배열
    site_nickname TEXT,               -- 사이트 표시 닉네임 (직접 설정, 최우선)
    guild_checked_at INTEGER,         -- 길드 서버 멤버 여부를 마지막으로 확인한 시각(unix 초)
    created_at TEXT DEFAULT (datetime('now')),
    last_login_at TEXT
);

-- 필드보스 처치 채널 제보 (유저 데이터 — 시드 동기화 금지)
CREATE TABLE IF NOT EXISTS field_boss_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    boss_id INTEGER NOT NULL,
    channel INTEGER NOT NULL,
    killed_at TEXT NOT NULL,
    reporter TEXT,
    user_id INTEGER,
    client_ip TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- 길드 이벤트 모집 (유저 데이터 — 시드 동기화 금지)
CREATE TABLE IF NOT EXISTS guild_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    reward TEXT,
    author TEXT NOT NULL,
    owner_token TEXT NOT NULL,
    user_id INTEGER,
    deadline TEXT NOT NULL,
    capacity INTEGER,
    participants_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'open',
    result_json TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

-- 계정별 개인화 저장 (key-value JSON)
CREATE TABLE IF NOT EXISTS user_settings (
    user_id INTEGER NOT NULL,
    key TEXT NOT NULL,
    value TEXT,
    updated_at TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, key),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- 메이플랜드 현행 아이템 수치 (mapledb.kr 전수 수집, scripts/import_mapledb_item_stats.py)
-- items 테이블(GMS v92 원작)과 별도로 두어 상세 페이지가 "메랜 수치 + 원작 대조"를 함께 보여준다.
CREATE TABLE IF NOT EXISTS item_mapleland_stats (
    item_id INTEGER PRIMARY KEY,
    name_kr TEXT,
    level INTEGER,
    jobs TEXT,            -- "공용" | "전사" | "전사,도적" … | "not"(직업 개념 없음: 소비·기타)
    gender TEXT,          -- "공용" | "남" | "여" | NULL
    category TEXT,        -- 주 카테고리 (방어구 · 한손 무기 · …)
    subcategory TEXT,     -- 부 카테고리 = 인게임 장비분류 (모자 · 한손 검 · …)
    req_json TEXT,        -- {"STR":140,"LUK":260,"POP":0}
    stats_json TEXT,      -- {"물리방어력":{"base":105,"min":100,"max":110}, ...}
    price INTEGER,        -- 상점 판매가
    attack_speed TEXT,    -- 무기 공격속도 숫자(2~9)
    description TEXT,
    source_url TEXT,
    fetched_at TEXT
);

-- 아이템 수치 출처별 보관 (v4.17.0): matip(메팁 옛날 메이플 DB API) · maplelog(로그지지 item_db*.js) · mapledb(2024 스냅샷)
-- 상세 API 가 crawler/item_sources.resolve 로 병합한다. 수집: scripts/import_item_source_stats.py
CREATE TABLE IF NOT EXISTS item_source_stats (
    item_id INTEGER NOT NULL,
    source TEXT NOT NULL,           -- matip | maplelog | mapledb
    name_kr TEXT,
    level INTEGER,
    jobs TEXT,                      -- "전사,도적" | "공용" | NULL
    req_job INTEGER,                -- 비트마스크 (1 전사 2 마법사 4 궁수 8 도적 16 해적, 0 공용)
    gender TEXT,
    category TEXT,
    subcategory TEXT,               -- 인게임 장비분류 (출처가 세분류를 줄 때만)
    req_json TEXT,                  -- {"STR":140,...,"POP":0}
    stats_json TEXT,                -- {"incSTR":3,"incPDD":100,"incMHPr":10,...}
    ranges_json TEXT,               -- {"incPDD":{"min":95,"max":105}} (mapledb 만)
    price INTEGER,
    attack_speed TEXT,
    tuc INTEGER,
    description TEXT,
    note TEXT,                      -- 출처가 남긴 메모 (로그지지 주석: "메랜 실측값", "KMS389" 등)
    source_url TEXT,
    fetched_at TEXT,
    PRIMARY KEY (item_id, source)
);

-- 드롭률 출처별 보관 (v4.18.0): matip(메팁 옛날 메이플 DB monster_detail combined_drops). 수집: scripts/import_matip_drops.py
-- mob_drops 는 표시용 단일값(출처 배지 포함), 이 테이블은 출처 원본값. 상세 API 가 대체값(matip_rate)으로 함께 내보낸다.
CREATE TABLE IF NOT EXISTS mob_drop_sources (
    mob_id INTEGER NOT NULL,
    item_id INTEGER NOT NULL,
    source TEXT NOT NULL,           -- matip
    rate REAL,                      -- 0~1
    chance INTEGER,
    chance_denominator INTEGER,
    min_qty INTEGER,
    max_qty INTEGER,
    drop_source TEXT,               -- 출처 내부 파일명 (monster_drops.sql 등)
    fetched_at TEXT,
    PRIMARY KEY (mob_id, item_id, source)
);
"""

FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS search_index USING fts5(
    entity_type,
    entity_id UNINDEXED,
    name,
    content,
    tokenize='unicode61'
);
"""


def migrate_db(conn: sqlite3.Connection) -> None:
    """ALTER TABLE 마이그레이션 — 이미 존재하는 컬럼은 무시."""
    migrations = [
        ("mobs", "physical_damage", "INTEGER"),
        ("mobs", "magic_damage", "INTEGER"),
        ("mobs", "magic_defense", "INTEGER"),
        ("mobs", "speed", "INTEGER"),
        ("mobs", "is_undead", "INTEGER DEFAULT 0"),
        ("mobs", "spawn_time", "TEXT"),
        ("mobs", "is_hidden", "INTEGER DEFAULT 0"),
        ("items", "is_hidden", "INTEGER DEFAULT 0"),
        ("items", "attack_speed", "TEXT"),
        ("items", "price", "INTEGER"),
        ("items", "upgrade_slots", "INTEGER"),
        ("items", "overall_category", "TEXT"),
        ("maps", "is_town", "INTEGER DEFAULT 0"),
        ("maps", "mob_rate", "REAL"),
        ("maps", "portals_json", "TEXT"),
        ("npcs", "is_shop", "INTEGER DEFAULT 0"),
        ("npcs", "dialogue", "TEXT"),
        ("npcs", "related_quests", "TEXT"),
        ("npcs", "found_at", "TEXT"),
        ("guild_members", "alias", "TEXT"),
        ("bimae_posts", "user_id", "INTEGER"),  # 작성자 계정 (v4.32.0부터 로그인 필수, 이전 글은 NULL)
        ("community_polls", "allow_user_options", "INTEGER DEFAULT 0"),
        ("community_polls", "allow_multiple", "INTEGER DEFAULT 0"),
        ("community_polls", "deadline", "TEXT"),
        ("maple_land_posts", "summary", "TEXT"),
        ("maple_land_posts", "source", "TEXT DEFAULT 'main'"),
        ("maple_land_posts", "content_hash", "TEXT"),  # 원문 수정 감지용 해시
        ("maple_land_posts", "updated_at", "TEXT"),  # 원문 수정 반영 시각
        ("mob_spawns", "spawn_count", "INTEGER"),  # 맵별 몹 젠 수 (maplestory.io GMS/62 map life 기준)
        # Quest.wz 확장 컬럼
        ("quests", "category", "TEXT"),
        ("quests", "prerequisite_quests", "TEXT"),
        ("quests", "required_items", "TEXT"),
        ("quests", "required_mobs", "TEXT"),
        ("quests", "completion_items", "TEXT"),
        ("quests", "quest_type", "TEXT"),
        ("quests", "area", "TEXT"),
        ("quests", "auto_start", "INTEGER DEFAULT 0"),
        ("quests", "npc_start_id", "INTEGER"),
        ("quests", "npc_end_id", "INTEGER"),
        ("quests", "exp_reward", "INTEGER DEFAULT 0"),
        ("quests", "meso_reward", "INTEGER DEFAULT 0"),
        ("quests", "reward_items", "TEXT"),
        ("quests", "npc_dialogue", "TEXT"),
        ("quests", "start_level", "INTEGER DEFAULT 0"),
        ("quests", "end_level", "INTEGER DEFAULT 0"),
        ("quests", "next_quest_id", "INTEGER"),
        ("quests", "is_mapleland", "INTEGER DEFAULT 1"),
    ]
    for table, column, col_type in migrations:
        try:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
        except Exception:
            pass  # Column already exists
    try:
        conn.execute("UPDATE maple_land_posts SET source = 'main' WHERE source IS NULL OR source = ''")
    except Exception:
        pass
    conn.commit()

    # community_poll_votes UNIQUE 제약 변경: (poll_id, voter_ip) → (poll_id, voter_ip, option_index)
    try:
        # 기존 테이블에 UNIQUE(poll_id, voter_ip)만 있는지 확인
        info = conn.execute("PRAGMA table_info(community_poll_votes)").fetchall()
        col_names = [r[1] for r in info]
        if "option_index" in col_names:
            # 이미 option_index 컬럼 존재 → UNIQUE 제약 확인
            idx_info = conn.execute("PRAGMA index_list(community_poll_votes)").fetchall()
            needs_migrate = False
            for idx in idx_info:
                idx_cols = conn.execute(f"PRAGMA index_info({idx[1]})").fetchall()
                col_count = len(idx_cols)
                # UNIQUE(poll_id, voter_ip) = 2 columns 인 인덱스가 있으면 마이그레이션 필요
                if col_count == 2:
                    needs_migrate = True
                    break
            if needs_migrate:
                conn.executescript("""
                    CREATE TABLE IF NOT EXISTS community_poll_votes_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        poll_id INTEGER NOT NULL,
                        option_index INTEGER NOT NULL,
                        voter_ip TEXT NOT NULL,
                        created_at TEXT DEFAULT (datetime('now')),
                        UNIQUE(poll_id, voter_ip, option_index)
                    );
                    INSERT OR IGNORE INTO community_poll_votes_new (id, poll_id, option_index, voter_ip, created_at)
                        SELECT id, poll_id, option_index, voter_ip, created_at FROM community_poll_votes;
                    DROP TABLE community_poll_votes;
                    ALTER TABLE community_poll_votes_new RENAME TO community_poll_votes;
                """)
    except Exception:
        pass  # 마이그레이션 이미 완료 또는 불필요


_wal_initialized = False


def get_connection() -> sqlite3.Connection:
    global _wal_initialized
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    if not _wal_initialized:
        conn.execute("PRAGMA journal_mode=WAL")
        _wal_initialized = True
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


GUILD_MEMBERS_SEED = [
    # (nickname, job, level, rank)
    ("푸두", "신궁", 172, "마스터"),
    ("요정주영", "비숍", 178, "부마스터"),
    ("추억놀이", "신궁", 172, "부마스터"),
    ("중디", "비숍", 199, "부마스터"),
    ("중2이이새", "새도어", 161, "부마스터"),
    ("딱팡", "히어로", 180, "부마스터"),
    ("동대문잡상인", "로그", 27, "부마스터"),
    ("추억보따리", "허밋", 77, "부마스터"),
    ("몰리형아", "신궁", 160, "길드원"),
    ("애플쏙", "다크나이트", 144, "길드원"),
    ("시박빡", "나이트로드", 153, "길드원"),
    ("슈쇼슈", "보우마스터", 171, "길드원"),
    ("운반비", "아크메이지", 169, "길드원"),
    ("알콩아린", "히어로", 125, "길드원"),
    ("타투문의", "신궁", 166, "길드원"),
    ("감튀살", "팔라딘", 165, "길드원"),
    ("세르사", "보우마스터", 164, "길드원"),
    ("귀엽덩이c", "메이지", 77, "길드원"),
    ("이구십팔", "아크메이지", 168, "길드원"),
    ("후하이", "보우마스터", 176, "길드원"),
    ("동으니", "나이트로드", 171, "길드원"),
    ("애국열사", "비숍", 153, "길드원"),
    ("검매", "신궁", 155, "길드원"),
    ("김형준91", "다크나이트", 154, "길드원"),
    ("추억치료사", "비숍", 159, "길드원"),
    ("정밀조준", "신궁", 160, "길드원"),
    ("판타그래프", "신궁", 167, "길드원"),
    ("들쥐", "비숍", 138, "길드원"),
    ("월급루팡꿀벌", "비숍", 170, "길드원"),
    ("법사는심부터", "프리스트", 113, "길드원"),
    ("PEL귀염둥이", "다크나이트", 135, "길드원"),
    ("구루취", "아크메이지", 138, "길드원"),
    ("로뽕", "나이트로드", 156, "길드원"),
    ("슬이생활", "아크메이지", 140, "길드원"),
    ("쫑뚤딩", "나이트로드", 161, "길드원"),
    ("박사야", "아크메이지", 131, "길드원"),
    ("쌍추쌈", "비숍", 152, "길드원"),
    ("징애", "다크나이트", 156, "길드원"),
    ("Eagle", "나이트로드", 165, "길드원"),
    ("박정희대통령", "비숍", 136, "길드원"),
    ("소리새", "비숍", 157, "길드원"),
    ("민야돌", "다크나이트", 151, "길드원"),
    ("별그대", "비숍", 148, "길드원"),
    ("테스론", "새도어", 160, "길드원"),
    ("그리운날", "비숍", 132, "길드원"),
    ("킷사텐", "신궁", 149, "길드원"),
    ("zi존잠홍v", "나이트로드", 138, "길드원"),
    ("ScyllaDB", "다크나이트", 178, "길드원"),
    ("름다", "히어로", 142, "길드원"),
    ("마카롱이좋아", "비숍", 143, "길드원"),
    ("허벅다리", "다크나이트", 140, "길드원"),
    ("프라", "신궁", 171, "길드원"),
    ("함아람", "나이트로드", 147, "길드원"),
    ("예종", "보우마스터", 167, "길드원"),
    ("작감", "신궁", 162, "길드원"),
    ("Achileus", "다크나이트", 171, "길드원"),
    ("펠사", "보우마스터", 169, "길드원"),
    ("헤등", "보우마스터", 167, "길드원"),
    ("치명적실수", "신궁", 173, "길드원"),
    ("오리등장", "비숍", 153, "길드원"),
    ("가다로진", "나이트로드", 159, "길드원"),
    ("클레해보자", "프리스트", 100, "길드원"),
    ("순뚜부조아", "히어로", 151, "길드원"),
    ("압압eee", "보우마스터", 158, "길드원"),
    ("아린보스", "보우마스터", 169, "길드원"),
    ("포효기사", "용기사", 104, "길드원"),
    ("추억갓메", "비숍", 149, "길드원"),
    ("추억시", "보우마스터", 144, "길드원"),
    ("터Rl", "나이트로드", 199, "길드원"),
    ("열심히팰께요", "나이트로드", 153, "길드원"),
    ("10퍼초벌", "보우마스터", 134, "길드원"),
    ("마법의우유", "히어로", 123, "길드원"),
    ("아슈파", "비숍", 174, "길드원"),
    ("삽삽", "비숍", 160, "길드원"),
    ("효성동주민", "보우마스터", 142, "길드원"),
    ("흥흥흥", "나이트로드", 160, "길드원"),
    ("사수해보까", "보우마스터", 162, "길드원"),
    ("포피자", "아크메이지", 131, "길드원"),
    ("해적아루루", "나이트로드", 151, "길드원"),
    ("곽주철", "다크나이트", 151, "길드원"),
    ("5300그랜저", "아크메이지", 144, "길드원"),
    ("JIWOOGAE", "비숍", 155, "길드원"),
    ("헌병", "저격수", 82, "길드원"),
    ("이슈기", "아크메이지", 133, "길드원"),
    ("대한k", "비숍", 169, "길드원"),
    ("은색궁수", "신궁", 155, "길드원"),
    ("빡꼼이", "나이트로드", 155, "길드원"),
    ("활럽", "신궁", 145, "길드원"),
    ("안벵벵", "나이트로드", 126, "길드원"),
    ("내란K", "비숍", 169, "길드원"),
    ("양키준", "클레릭", 45, "길드원"),
    ("블를", "새도어", 129, "길드원"),
    ("르사엘", "프리스트", 119, "부캐릭"),
    ("야마개돈다", "파이터", 54, "부캐릭"),
    ("꽈삐쥬", "새도어", 152, "부캐릭"),
    ("아해보세요", "아크메이지", 137, "부캐릭"),
    ("난이로운", "나이트로드", 131, "부캐릭"),
    ("냥만심", "비숍", 133, "부캐릭"),
    ("시조기부", "다크나이트", 132, "부캐릭"),
    ("곽미자", "프리스트", 113, "부캐릭"),
    ("치과의사", "프리스트", 108, "부캐릭"),
    ("한화강백호", "보우마스터", 145, "부캐릭"),
    ("쪼꼬맛우유", "프리스트", 110, "부캐릭"),
    ("쭈닝", "아크메이지", 125, "부캐릭"),
    ("추억메소", "어쌔신", 68, "부캐릭"),
    ("셔셔셔", "매지선", 28, "부캐릭"),
    ("곰탕탕", "팔라딘", 144, "부캐릭"),
    ("중디z", "히어로", 136, "부캐릭"),
    ("표봇", "허밋", 108, "부캐릭"),
    ("전사힘든가요", "다크나이트", 142, "부캐릭"),
    ("단원경찰서", "비숍", 137, "부캐릭"),
    ("난슬히어로", "히어로", 138, "부캐릭"),
    ("암마대답", "다크나이트", 142, "부캐릭"),
    ("양날토끼", "크루세이더", 71, "부캐릭"),
    ("운송비", "나이트로드", 135, "부캐릭"),
    ("마바사순", "나이트로드", 137, "부캐릭"),
    ("행탄", "신궁", 141, "부캐릭"),
    ("차홍이", "프리스트", 74, "부캐릭"),
    ("z짱쎈사람z", "히어로", 161, "부캐릭"),
    ("콩서리", "용기사", 92, "부캐릭"),
    ("VVVF", "프리스트", 100, "부캐릭"),
    ("삽업", "어쌔신", 42, "부캐릭"),
    ("추옥", "위자드", 54, "부캐릭"),
    ("딸기찹쌀뚝", "나이트", 110, "새싹"),
]


def seed_guild_members(conn: sqlite3.Connection) -> None:
    """guild_members 테이블이 비어 있을 때 초기 데이터 삽입."""
    count = conn.execute("SELECT COUNT(*) FROM guild_members").fetchone()[0]
    if count > 0:
        return
    conn.executemany(
        "INSERT OR IGNORE INTO guild_members (nickname, job, level, rank) VALUES (?, ?, ?, ?)",
        GUILD_MEMBERS_SEED,
    )
    conn.commit()


def seed_bot_settings(conn: sqlite3.Connection) -> None:
    """bot_settings 테이블 초기 시드."""
    defaults = [
        ("channel_id", ""),
        ("notify_maple_land", "false"),
        ("notify_guild_post", "false"),
        ("notify_weekly_news", "true"),
        ("mention_type", "none"),
        ("mention_role_id", ""),
    ]
    for key, value in defaults:
        conn.execute(
            "INSERT OR IGNORE INTO bot_settings (key, value) VALUES (?, ?)",
            (key, value),
        )
    conn.commit()


MAPLELAND_OVERRIDE_COLUMNS = {
    "mobs": {
        "level", "hp", "mp", "exp", "defense", "accuracy", "evasion",
        "is_boss", "physical_damage", "magic_damage", "magic_defense",
        "speed", "is_undead",
    },
    "items": {
        "level_req", "job_req", "category", "subcategory", "stats",
        "description", "attack_speed", "price", "upgrade_slots",
    },
    "quests": {
        "level_req", "npc_start", "npc_end", "rewards", "description",
        "exp_reward", "meso_reward", "item_reward", "extra_reward",
    },
}


def apply_mapleland_overrides(conn: sqlite3.Connection, override_path: Path | None = None) -> dict[str, int]:
    """검증된 메이플랜드 실서버 값만 원작 기반 DB 위에 멱등 적용한다."""
    path = override_path or (DATA_DIR / "mapleland_overrides.json")
    applied = {table: 0 for table in MAPLELAND_OVERRIDE_COLUMNS}
    if not path.exists():
        return applied

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return applied

    existing_tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    for table, allowed_columns in MAPLELAND_OVERRIDE_COLUMNS.items():
        if table not in existing_tables:
            continue
        records = payload.get(table, {})
        if not isinstance(records, dict):
            continue
        table_columns = {
            row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
        }
        for raw_id, patch in records.items():
            if not isinstance(patch, dict):
                continue
            updates = [
                (column, value)
                for column, value in patch.items()
                if column in allowed_columns and column in table_columns
            ]
            if not updates:
                continue
            try:
                entity_id = int(raw_id)
            except (TypeError, ValueError):
                continue
            set_sql = ", ".join(f"{column} = ?" for column, _ in updates)
            values = [
                json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value
                for _, value in updates
            ]
            cursor = conn.execute(
                f"UPDATE {table} SET {set_sql} WHERE id = ?",
                (*values, entity_id),
            )
            if cursor.rowcount > 0:
                applied[table] += 1
    # 라이브의 mobs.is_hidden 은 시드로 덮이지 않는다 → 새로 공개하는 숨김 몬스터만 여기서 푼다
    if "mobs" in existing_tables and any(r[1] == "is_hidden" for r in conn.execute("PRAGMA table_info(mobs)")):
        conn.executemany("UPDATE mobs SET is_hidden=0 WHERE id=? AND is_hidden=1",
                         [(int(i),) for i in payload.get("visible_mobs", [])])
    conn.commit()
    return applied


def _apply_mapleland_renames(conn: sqlite3.Connection) -> int:
    """메이플랜드가 원작 개체를 다시 꾸민 경우(소다타운 등) 원작 한글명·이름까지 새 이름으로 맞춘다.

    화면 일부는 source='kms' 이름을 쓰고, 라이브의 mobs.name·entity_names_en 은 시드로 덮이지 않아 여기서 고친다.
    """
    try:
        renames = json.loads((DATA_DIR / "mapleland_overrides.json").read_text(encoding="utf-8")).get("renames", {})
    except (OSError, json.JSONDecodeError):
        return 0
    changed = 0
    for entity_type, table in (("mob", "mobs"), ("item", "items")):
        for raw_id, name in renames.get(entity_type, {}).items():
            entity_id = int(raw_id)
            if not conn.execute(f"SELECT 1 FROM {table} WHERE id=?", (entity_id,)).fetchone():
                continue
            changed += conn.execute(
                f"UPDATE {table} SET name=? WHERE id=? AND name!=?", (name, entity_id, name)).rowcount
            changed += max(conn.execute(
                """INSERT INTO entity_names_en (entity_type, entity_id, name_en, source, source_url)
                   VALUES (?, ?, ?, 'kms', 'https://maple.land/')
                   ON CONFLICT(entity_type, entity_id, source) DO UPDATE SET name_en=excluded.name_en
                   WHERE entity_names_en.name_en != excluded.name_en""",
                (entity_type, entity_id, name)).rowcount, 0)
    return changed


def apply_mapleland_reference_names(conn: sqlite3.Connection, reference_path: Path | None = None) -> int:
    """현행 공개 DB의 한글명을 별도 출처로 저장해 검색·표시에 우선 활용한다."""
    path = reference_path or (DATA_DIR / "mapleland_reference.json")
    if not path.exists():
        return 0
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0

    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='entity_names_en'"
    ).fetchone():
        return 0

    entity_types = {"items": "item", "mobs": "mob", "maps": "map", "npcs": "npc"}
    changed = 0
    for kind, entity_type in entity_types.items():
        records = []
        if reference_path is None:
            standalone = DATA_DIR / f"mapleland_{kind}.json"
            try:
                standalone_payload = json.loads(standalone.read_text(encoding="utf-8"))
                records = standalone_payload.get(kind, [])
            except (OSError, json.JSONDecodeError):
                records = []
        if not records:
            records = payload.get("entities", {}).get(kind, {}).get("records", [])
        if not isinstance(records, list):
            continue
        for record in records:
            try:
                entity_id = int(record["id"])
            except (KeyError, TypeError, ValueError):
                continue
            name = str(record.get("name_kr") or "").strip()
            if not name or name.lower() in {"스트링 없음", "string not found", "null", "none"}:
                continue
            cursor = conn.execute(
                """
                INSERT INTO entity_names_en (entity_type, entity_id, name_en, source, source_url)
                VALUES (?, ?, ?, 'mapleland-current', 'https://mapledb.kr/')
                ON CONFLICT(entity_type, entity_id, source) DO UPDATE SET
                    name_en=excluded.name_en,
                    source_url=excluded.source_url
                WHERE entity_names_en.name_en != excluded.name_en
                """,
                (entity_type, entity_id, name),
            )
            changed += max(cursor.rowcount, 0)
    if reference_path is None:
        changed += _apply_mapleland_renames(conn)
    # Verified additions absent from the upstream public catalog, plus search aliases.
    if reference_path is None:
        from crawler.catalog_data import equipment_notes
        for item_id, note in equipment_notes().items():
            if not conn.execute("SELECT 1 FROM items WHERE id=?", (int(item_id),)).fetchone():
                continue
            names = [("mapleland-current", note["name_kr"])] + [
                (f"catalog-alias-{i}", name) for i, name in enumerate(note.get("aliases", []))
            ]
            for source, name in names:
                cursor = conn.execute(
                    """INSERT INTO entity_names_en (entity_type,entity_id,name_en,source,source_url)
                       VALUES ('item',?,?,?,?)
                       ON CONFLICT(entity_type,entity_id,source) DO UPDATE SET
                         name_en=excluded.name_en, source_url=excluded.source_url
                       WHERE entity_names_en.name_en != excluded.name_en
                          OR entity_names_en.source_url != excluded.source_url""",
                    (int(item_id), name, source, note["sources"][0]["url"]),
                )
                changed += max(cursor.rowcount, 0)
    conn.commit()
    return changed


def init_db() -> sqlite3.Connection:
    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.executescript(FTS_SCHEMA)
    conn.commit()
    migrate_db(conn)
    apply_mapleland_overrides(conn)
    reference_names_changed = apply_mapleland_reference_names(conn)
    if reference_names_changed:
        rebuild_search_index(conn)
    else:
        ensure_search_index(conn)
    seed_guild_members(conn)
    seed_bot_settings(conn)
    return conn


SEARCH_INDEX_TABLES = {
    "item": "items",
    "mob": "mobs",
    "map": "maps",
    "npc": "npcs",
    "quest": "quests",
    "skill": "skills",
}


def ensure_search_index(conn: sqlite3.Connection) -> bool:
    """검색 인덱스가 현재 공개 엔티티 테이블과 어긋나면 자동 재구축한다."""
    expected = {
        entity_type: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for entity_type, table in SEARCH_INDEX_TABLES.items()
    }
    actual = {
        row[0]: row[1]
        for row in conn.execute(
            "SELECT entity_type, COUNT(*) FROM search_index GROUP BY entity_type"
        ).fetchall()
    }
    counts_mismatch = (
        any(actual.get(entity_type, 0) != count for entity_type, count in expected.items())
        or any(entity_type not in expected for entity_type in actual)
    )
    id_mismatch = any(
        conn.execute(
            f"""
            SELECT
                (SELECT COUNT(*) FROM search_index s
                 WHERE s.entity_type = ?
                   AND NOT EXISTS (SELECT 1 FROM {table} e WHERE e.id = s.entity_id))
              + (SELECT COUNT(*) FROM {table} e
                 WHERE NOT EXISTS (
                     SELECT 1 FROM search_index s
                     WHERE s.entity_type = ? AND s.entity_id = e.id
                 ))
            """,
            (entity_type, entity_type),
        ).fetchone()[0] > 0
        for entity_type, table in SEARCH_INDEX_TABLES.items()
    )
    # Deployment adds seed aliases before init_db, so row/ID counts can stay
    # unchanged while the volume's existing index still lacks the new names.
    catalog_alias_mismatch = conn.execute(
        """SELECT 1 FROM entity_names_en e
           WHERE e.source LIKE 'catalog-alias-%'
             AND NOT EXISTS (
                 SELECT 1 FROM search_index s
                 WHERE s.entity_type=e.entity_type AND s.entity_id=e.entity_id
                   AND INSTR(COALESCE(s.content,''),e.name_en)>0
             ) LIMIT 1"""
    ).fetchone() is not None
    if counts_mismatch or id_mismatch or catalog_alias_mismatch:
        rebuild_search_index(conn)
        return True
    return False


def rebuild_search_index(conn: sqlite3.Connection):
    """상세 페이지가 존재하는 공개 엔티티의 전문검색 인덱스를 재구축한다."""
    conn.execute("DELETE FROM search_index")

    # 영문명을 content에 포함시키기 위한 서브쿼리 헬퍼
    en_name_sub = """
        COALESCE(
            (SELECT GROUP_CONCAT(name_en, ' ')
             FROM entity_names_en
             WHERE entity_type = '{etype}' AND entity_id = {table}.id),
            ''
        )
    """

    conn.execute(f"""
        INSERT INTO search_index(entity_type, entity_id, name, content)
        SELECT 'item', id, name,
            COALESCE(category,'') || ' ' || COALESCE(subcategory,'') || ' '
            || COALESCE(description,'') || ' '
            || {en_name_sub.format(etype='item', table='items')}
        FROM items
    """)
    conn.execute(f"""
        INSERT INTO search_index(entity_type, entity_id, name, content)
        SELECT 'mob', id, name,
            {en_name_sub.format(etype='mob', table='mobs')}
        FROM mobs
    """)
    conn.execute(f"""
        INSERT INTO search_index(entity_type, entity_id, name, content)
        SELECT 'map', id, name,
            COALESCE(street_name,'') || ' ' || COALESCE(area,'') || ' '
            || {en_name_sub.format(etype='map', table='maps')}
        FROM maps
    """)
    conn.execute(f"""
        INSERT INTO search_index(entity_type, entity_id, name, content)
        SELECT 'npc', id, name,
            COALESCE(description,'') || ' '
            || {en_name_sub.format(etype='npc', table='npcs')}
        FROM npcs
    """)
    quest_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(quests)").fetchall()
    }
    quest_content_columns = [
        column
        for column in (
            "description",
            "area",
            "start_location",
            "quest_conditions",
            "item_reward",
            "extra_reward",
            "note",
            "tip",
            "category",
            "prerequisite_quests",
            "required_items",
            "required_mobs",
            "completion_items",
            "npc_dialogue",
            "npc_start",
            "npc_end",
            "rewards",
        )
        if column in quest_columns
    ]
    quest_content_sql = " || ' ' || ".join(
        f"COALESCE({column}, '')" for column in quest_content_columns
    ) or "''"
    conn.execute(
        f"""
        INSERT INTO search_index(entity_type, entity_id, name, content)
        SELECT 'quest', id, name,
            {quest_content_sql} || ' '
            || {en_name_sub.format(etype='quest', table='quests')}
        FROM quests
        """
    )
    conn.execute("""
        INSERT INTO search_index(entity_type, entity_id, name, content)
        SELECT 'skill', id, skill_name,
            COALESCE(job_class,'') || ' ' || COALESCE(job_branch,'') || ' '
            || COALESCE(description,'')
        FROM skills
    """)
    conn.commit()
