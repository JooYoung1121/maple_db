#!/bin/bash
set -e

PORT="${PORT:-3000}"
API_PORT="${API_PORT:-8000}"

VOLUME_DB="/data/maple.db"
APP_DB="/app/data/maple.db"

echo "=== DB Sync ==="

if [ -d "/data" ]; then
  if [ -f "$VOLUME_DB" ]; then
    # 레퍼런스 교체 전에 유저 데이터를 따로 떠 둔다(실패해도 배포는 계속)
    USER_BACKUP_DIR="/data/backups" timeout 120 python -m crawler.user_backup backup --reason deploy --db "$VOLUME_DB" 2>&1 || echo "User backup failed"
    echo "Volume DB exists. Replacing reference tables from seed..."

    # 레퍼런스 테이블만 시드 DB 기준으로 완전 교체 (DROP+CREATE)
    # 유저 데이터 테이블(bimae_posts, free_board_*, community_*, game_results 등)은 절대 건드리지 않음
    python -c "
import sqlite3

VOLUME = '$VOLUME_DB'
SEED = '$APP_DB'

# 시드에서 교체할 레퍼런스 테이블 화이트리스트 (유저 데이터 아님)
# skills는 크롤러·패치 스크립트만 쓰는 순수 레퍼런스라 통째 교체 (2026-09-08, 9/7 밸런스 패치 반영용)
# maps는 라이브에서 쓰는 곳이 없는 순수 레퍼런스 — 체경비 젠 배율(mob_rate) 반영용 추가 (2026-09-30)
SEED_TABLES = ['quests', 'mob_drops', 'mob_spawns', 'sim_jobs', 'sim_skills', 'items', 'map_details', 'mapledb_quests', 'skills', 'maps', 'item_mapleland_stats', 'item_source_stats', 'mob_drop_sources']

try:
    vol = sqlite3.connect(VOLUME)
    vol.execute(f\"ATTACH '{SEED}' AS seed\")

    # 동기화 결과를 DB에 기록 — Railway 로그 없이 /api/admin/db-status로 원격 진단 가능
    vol.execute('CREATE TABLE IF NOT EXISTS seed_sync_log (ts TEXT, tbl TEXT, status TEXT, detail TEXT)')
    vol.execute('DELETE FROM seed_sync_log')
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()

    for tbl in SEED_TABLES:
        # 시드에 해당 테이블이 있을 때만 교체
        # 테이블 하나 실패해도 나머지는 계속 진행 (과거: map_details 실패 → 이후 전부 스킵되는 사고)
        try:
            exists = vol.execute(
                \"SELECT 1 FROM seed.sqlite_master WHERE type='table' AND name=?\", (tbl,)
            ).fetchone()
            if not exists:
                vol.execute('INSERT INTO seed_sync_log VALUES (?,?,?,?)', (now, tbl, 'missing_in_seed', ''))
                print(f'Seed table missing, skip: {tbl}')
                continue
            vol.execute(f'DROP TABLE IF EXISTS {tbl}')
            create_sql = vol.execute(
                \"SELECT sql FROM seed.sqlite_master WHERE type='table' AND name=?\", (tbl,)
            ).fetchone()[0]
            vol.execute(create_sql)
            vol.execute(f'INSERT INTO {tbl} SELECT * FROM seed.{tbl}')
            vol.commit()
            cnt = vol.execute(f'SELECT COUNT(*) FROM {tbl}').fetchone()[0]
            vol.execute('INSERT INTO seed_sync_log VALUES (?,?,?,?)', (now, tbl, 'ok', str(cnt)))
            print(f'Replaced {tbl}: {cnt} rows')
        except Exception as te:
            print(f'SEED SYNC FAIL [{tbl}]: {te!r}')
            try:
                vol.rollback()
            except Exception:
                pass
            try:
                vol.execute('INSERT INTO seed_sync_log VALUES (?,?,?,?)', (now, tbl, 'fail', repr(te)[:500]))
                vol.commit()
            except Exception:
                pass

    # entity_names_en은 관리자가 라이브에서 몹 한글명을 수정하므로 통째 교체 금지 —
    # 시드에만 있는 행을 추가만 한다 (기존 행은 INSERT OR IGNORE로 보존)
    try:
        added = vol.execute(
            'INSERT OR IGNORE INTO entity_names_en '
            '(entity_type, entity_id, name_en, source, source_url, last_crawled_at) '
            'SELECT entity_type, entity_id, name_en, source, source_url, last_crawled_at '
            'FROM seed.entity_names_en'
        ).rowcount
        print(f'entity_names_en: {added} rows added (additive only)')
    except Exception as ne:
        print(f'entity_names_en additive sync skip: {ne}')

    # mobs/maps는 관리자가 라이브에서 is_hidden 등을 수정할 수 있어 통째 교체 금지 —
    # 시드에만 있는 신규 행만 추가한다 (2026-09 에델슈타인 등 신규 지역 대응)
    # [2026-09-08] 볼륨/시드의 컬럼 구성이 달라 INSERT가 통째 실패하던 문제 수정:
    #   교집합 컬럼만 복사하고(어느 쪽 여분 컬럼이든 DEFAULT로), 결과를 seed_sync_log에 기록해 원격 진단 가능하게.
    # 몹 스탯은 시드가 원본(공식 패치노트·실측 반영)이므로 기존 행도 시드 기준으로 갱신하되,
    # 관리자가 라이브에서 수정하는 컬럼(is_hidden, is_boss)과 이름·아이콘은 건드리지 않는다.
    STAT_SYNC = {'mobs': ['level', 'hp', 'mp', 'exp', 'defense', 'accuracy', 'evasion',
                          'physical_damage', 'magic_damage', 'magic_defense', 'speed',
                          'is_undead', 'spawn_time']}
    for tbl in ['mobs', 'maps', 'npcs']:
        try:
            vol_cols = [r[1] for r in vol.execute(f'PRAGMA table_info({tbl})').fetchall()]
            seed_cols = {r[1] for r in vol.execute(f'PRAGMA seed.table_info({tbl})').fetchall()}
            common = [c for c in vol_cols if c in seed_cols]
            if not common:
                raise RuntimeError(f'no common columns (vol={len(vol_cols)}, seed={len(seed_cols)})')
            col_list = ', '.join(common)
            added = vol.execute(
                f'INSERT OR IGNORE INTO {tbl} ({col_list}) SELECT {col_list} FROM seed.{tbl}'
            ).rowcount
            print(f'{tbl}: {added} rows added (additive only)')
            vol.execute('INSERT INTO seed_sync_log VALUES (?,?,?,?)', (now, tbl, 'ok_additive', str(added)))
            sync_cols = [c for c in STAT_SYNC.get(tbl, []) if c in common]
            if sync_cols:
                set_clause = ', '.join(f'{c}=(SELECT s.{c} FROM seed.{tbl} s WHERE s.id={tbl}.id)' for c in sync_cols)
                synced = vol.execute(
                    f'UPDATE {tbl} SET {set_clause} WHERE id IN (SELECT id FROM seed.{tbl})'
                ).rowcount
                print(f'{tbl}: {synced} rows stat-synced')
                vol.execute('INSERT INTO seed_sync_log VALUES (?,?,?,?)', (now, tbl, 'ok_statsync', str(synced)))
        except Exception as ne:
            print(f'{tbl} additive sync skip: {ne}')
            try:
                vol.execute('INSERT INTO seed_sync_log VALUES (?,?,?,?)', (now, tbl, 'fail_additive', repr(ne)[:500]))
            except Exception:
                pass
    # DETACH 전에 반드시 커밋 — 미커밋 트랜잭션이 있으면 DETACH가 'database is locked'로 실패해
    # 이 블록 전체가 무효화된다 (2026-09-04 배포에서 에델 몹/맵이 라이브에 안 들어간 원인)
    vol.commit()

    # 검증: 퀘스트 조건 데이터가 제대로 들어왔는지
    sample = vol.execute(\"SELECT name, quest_conditions FROM quests WHERE name='버섯 몬스터를 연구하는 이유'\").fetchone()
    if sample:
        print(f'Sample: {sample[0]} -> {sample[1][:50]}')

    vol.execute('DETACH seed')
    vol.commit()
    vol.close()
    print('Reference tables replaced. User tables untouched.')

except Exception as e:
    print(f'Seed sync error: {e}')
    import traceback
    traceback.print_exc()
" 2>&1

  else
    echo "No DB in volume, copying seed DB..."
    cp "$APP_DB" "$VOLUME_DB"
  fi

  # 시드 사본을 남긴다 — 동기화가 실패한 레퍼런스 테이블을 API 기동 시 여기서 자가 복구한다
  # (crawler/audit_repairs.repair_empty_reference_tables). 2026-10-14 item_source_stats 가 라이브 볼륨에 비어 있던 사고 대응.
  SEED_COPY="/app/data/seed_reference.db"
  if [ -f "$APP_DB" ] && [ ! -L "$APP_DB" ]; then
    cp "$APP_DB" "$SEED_COPY" && echo "Seed copy kept: $SEED_COPY"
  fi
  rm -f "$APP_DB"
  ln -sf "$VOLUME_DB" "$APP_DB"
  echo "Symlink: $APP_DB -> $VOLUME_DB"
else
  echo "WARNING: No volume at /data"
fi

python -c "from crawler.db import init_db; init_db()" 2>/dev/null || true

# 정보공유 게시판 관리용 가이드 글 갱신 (--update: 시드 글만 최신본으로, 유저 글은 미접촉)
python scripts/seed_info_board_quest_guide.py --update 2>&1 || true
python scripts/seed_info_board_leafre_skyquest.py --update 2>&1 || true
python scripts/seed_info_board_chaos_scroll.py --update 2>&1 || true
python scripts/seed_info_board_malaysia.py --update 2>&1 || true

if [ -f "/app/data/local_news_summaries.json" ]; then
  python -c "
import json
import sqlite3

DB = '$APP_DB'
SUMMARY_FILE = '/app/data/local_news_summaries.json'

try:
    with open(SUMMARY_FILE, encoding='utf-8') as f:
        payload = json.load(f)
    summaries = payload.get('summaries', [])
    conn = sqlite3.connect(DB)
    changed = 0
    for item in summaries:
        post_id = item.get('post_id')
        summary = item.get('summary')
        if not post_id or not summary:
            continue
        cur = conn.execute(
            \"\"\"UPDATE maple_land_posts
               SET summary = ?
               WHERE post_id = ?
                 AND (summary IS NULL OR summary = '')\"\"\",
            (summary, post_id),
        )
        changed += cur.rowcount
    conn.commit()
    conn.close()
    print(f'Local news summaries applied: {changed} rows')
except Exception as e:
    print(f'Local news summary sync error: {e}')
" 2>&1
fi

python -c "
import sqlite3
conn = sqlite3.connect('$APP_DB')
q = conn.execute('SELECT COUNT(*) FROM quests').fetchone()[0]
try:
    b = conn.execute('SELECT COUNT(*) FROM bimae_posts').fetchone()[0]
except:
    b = 'N/A'
print(f'=== Quests: {q} | Bimae: {b} ===')
conn.close()
" 2>/dev/null || echo "DB check failed"

echo "=== DB Sync Done ==="

echo "Starting FastAPI on port $API_PORT..."
uvicorn api.main:app --host 0.0.0.0 --port "$API_PORT" &
sleep 3

echo "Starting Next.js on port $PORT..."
cd web-standalone
HOSTNAME="0.0.0.0" PORT="$PORT" NEXT_PUBLIC_API_URL="http://localhost:$API_PORT" node server.js
