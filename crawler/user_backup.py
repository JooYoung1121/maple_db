"""유저 데이터 백업 — 라이브 볼륨 DB에서 다시 만들 수 없는 테이블을 따로 떠 둔다.

- 대상: 시드로 다시 채울 수 있는 레퍼런스·캐시·검색 인덱스를 뺀 모든 테이블.
  목록에 '넣는' 방식이 아니라 '빼는' 방식이라, 새 유저 테이블이 생겨도 빠지지 않는다.
- 시점: 배포할 때마다 시드 동기화 직전(start.sh) + 서버가 켜져 있는 동안 6시간마다(api/main.py).
- 위치: 볼륨의 backups/user-YYYYMMDD-HHMMSS-<이유>.db.gz (USER_BACKUP_DIR 로 바꿀 수 있다)
- 보관: 최근 4개 + 하루 1개씩 14일치. 전체 크기 한도를 넘으면 오래된 것부터 지운다.
- 같은 볼륨에 두므로 볼륨 자체가 사라지는 사고는 막지 못한다. 그건 Railway 볼륨 백업으로 막는다.

사용:
  python -m crawler.user_backup backup --reason manual
  python -m crawler.user_backup list
  python -m crawler.user_backup restore <파일> --table tree_contest_votes          # 미리 보기
  python -m crawler.user_backup restore <파일> --table tree_contest_votes --apply  # 없는 행만 되살림
"""
from __future__ import annotations

import argparse
import gzip
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from crawler.db import DB_PATH

KST = timezone(timedelta(hours=9))
# start.sh SEED_TABLES 와 같은 표 + 다시 받을 수 있는 캐시
SKIP_TABLES = {
    "quests", "mob_drops", "mob_spawns", "sim_jobs", "sim_skills", "items", "map_details", "mapledb_quests",
    "skills", "maps", "item_mapleland_stats", "item_source_stats", "mob_drop_sources",
    "maplestory_io_cache", "kms_quest_cache", "seed_sync_log",
}
SKIP_PREFIXES = ("sqlite_", "search_index")
KEEP_RECENT = 4
KEEP_DAYS = 14
MAX_TOTAL_BYTES = 1024 ** 3
MIN_FREE_BYTES = 100 * 1024 ** 2
NAME_RE = re.compile(r"^user-(\d{8})-(\d{6})-[a-z-]+\.db\.gz$")


def backup_dir() -> Optional[Path]:
    """백업 폴더. 볼륨이 없는 로컬에서는 None(자동 백업 안 함)."""
    env = os.environ.get("USER_BACKUP_DIR", "").strip()
    if env:
        return Path(env)
    return Path("/data/backups") if Path("/data").is_dir() else None


def list_backups(folder: Optional[Path] = None) -> list[Path]:
    """새것부터."""
    folder = folder or backup_dir()
    if not folder or not folder.is_dir():
        return []
    return sorted((p for p in folder.iterdir() if NAME_RE.match(p.name)), key=lambda p: p.name[5:20], reverse=True)


def _made_at(path: Path) -> datetime:
    day, clock = NAME_RE.match(path.name).groups()
    return datetime.strptime(day + clock, "%Y%m%d%H%M%S").replace(tzinfo=KST)


def latest_age_hours(now: Optional[datetime] = None) -> Optional[float]:
    files = list_backups()
    if not files:
        return None
    return ((now or datetime.now(KST)) - _made_at(files[0])).total_seconds() / 3600


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def user_tables(conn: sqlite3.Connection, schema: str = "main") -> list[tuple[str, str]]:
    rows = conn.execute(f"SELECT name, sql FROM {schema}.sqlite_master WHERE type='table' AND sql IS NOT NULL ORDER BY name")
    return [(r[0], r[1]) for r in rows if r[0] not in SKIP_TABLES and not r[0].startswith(SKIP_PREFIXES)]


def _prune(folder: Path) -> None:
    keep, days = [], set()
    files = list_backups(folder)
    oldest_day = datetime.now(KST) - timedelta(days=KEEP_DAYS)
    for i, p in enumerate(files):
        made = _made_at(p)
        first_of_day = made.date() not in days
        days.add(made.date())
        if i < KEEP_RECENT or (first_of_day and made >= oldest_day):
            keep.append(p)
    limit = min(MAX_TOTAL_BYTES, shutil.disk_usage(folder).total // 4)
    total = 0
    for i, p in enumerate(keep[:]):
        total += p.stat().st_size
        if i >= 2 and total > limit:  # 최근 2개는 한도를 넘어도 남긴다
            keep.remove(p)
    for p in files:
        if p not in keep:
            p.unlink()


def make_backup(reason: str = "manual", db_path: Optional[Path] = None, folder: Optional[Path] = None) -> Optional[Path]:
    folder = folder or backup_dir()
    if folder is None:
        return None
    source = Path(os.path.realpath(db_path or DB_PATH))
    if not source.exists():
        return None
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("tmp-*"):  # 중간에 꺼진 백업 찌꺼기(이 파일이 만든 이름만)
        if time.time() - old.stat().st_mtime > 3600:
            old.unlink()
    conn = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=30, isolation_level=None)
    stamp = datetime.now(KST).strftime("%Y%m%d-%H%M%S")
    raw, packed = folder / f"tmp-{stamp}.db", folder / f"tmp-{stamp}.db.gz"
    try:
        conn.execute("ATTACH ? AS bak", (f"file:{raw}?mode=rwc",))
        conn.execute("PRAGMA bak.journal_mode=OFF")
        conn.execute("BEGIN")  # 한 시점의 내용으로 복사
        for name, sql in user_tables(conn):
            # 쓸 공간이 모자라면 서비스 DB가 못 쓰게 되므로 백업을 포기한다
            if shutil.disk_usage(folder).free < MIN_FREE_BYTES:
                raise OSError("디스크 여유가 100MB보다 적어 백업을 멈춥니다")
            conn.execute(re.sub(r"^CREATE TABLE\s+", "CREATE TABLE bak.", sql, count=1, flags=re.I))
            conn.execute(f"INSERT INTO bak.{_q(name)} SELECT * FROM main.{_q(name)}")
        conn.execute("COMMIT")
        if conn.execute("PRAGMA bak.integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("백업 파일 검사 실패")
        conn.execute("DETACH bak")
        with open(raw, "rb") as src, gzip.open(packed, "wb", compresslevel=3) as dst:
            shutil.copyfileobj(src, dst, 1024 * 1024)
        final = folder / f"user-{stamp}-{reason}.db.gz"
        os.replace(packed, final)
    finally:
        conn.close()
        raw.unlink(missing_ok=True)
        packed.unlink(missing_ok=True)
    _prune(folder)
    return final


def restore(path: Path, tables: list[str], apply: bool = False, db_path: Optional[Path] = None) -> dict[str, int]:
    """백업에 있고 지금 DB에는 없는 행만 되살린다. 지금 있는 행은 지우거나 덮어쓰지 않는다."""
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "restore.db"
        with gzip.open(path, "rb") as src, open(raw, "wb") as dst:
            shutil.copyfileobj(src, dst, 1024 * 1024)
        conn = sqlite3.connect(str(Path(os.path.realpath(db_path or DB_PATH))), timeout=30, isolation_level=None)
        try:
            conn.execute("ATTACH ? AS bak", (str(raw),))
            have = dict(user_tables(conn, "bak"))
            missing = [t for t in tables if t not in have]
            if missing:
                raise ValueError(f"백업에 없는 테이블: {', '.join(missing)}")
            out = {}
            conn.execute("BEGIN IMMEDIATE")
            for t in tables or have:
                if not conn.execute("SELECT 1 FROM main.sqlite_master WHERE type='table' AND name=?", (t,)).fetchone():
                    conn.execute(have[t])
                now_cols = {r[1] for r in conn.execute(f"PRAGMA main.table_info({_q(t)})")}
                cols = ", ".join(_q(r[1]) for r in conn.execute(f"PRAGMA bak.table_info({_q(t)})") if r[1] in now_cols)
                out[t] = conn.execute(f"INSERT OR IGNORE INTO main.{_q(t)} ({cols}) SELECT {cols} FROM bak.{_q(t)}").rowcount
            conn.execute("COMMIT" if apply else "ROLLBACK")
            return out
        finally:
            conn.close()


def main() -> None:
    ap = argparse.ArgumentParser(description="유저 데이터 백업 · 복구")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backup")
    b.add_argument("--db", type=Path, help="백업할 DB(기본: 서비스 DB)")
    b.add_argument("--reason", default="manual", choices=["manual", "deploy", "scheduled"])
    sub.add_parser("list")
    r = sub.add_parser("restore")
    r.add_argument("file", type=Path)
    r.add_argument("--table", action="append", required=True, help="되살릴 테이블(여러 번 쓸 수 있음)")
    r.add_argument("--apply", action="store_true", help="실제로 저장(없으면 몇 행이 되살아나는지만 보여 줌)")
    a = ap.parse_args()
    if a.cmd == "backup":
        made = make_backup(a.reason, a.db)
        print(f"[backup] {made} ({made.stat().st_size / 1e6:.1f}MB)" if made else "[backup] 백업 폴더가 없어 건너뜀")
    elif a.cmd == "list":
        for p in list_backups():
            print(p, f"{p.stat().st_size / 1e6:.1f}MB")
    else:
        if a.apply:
            # 정리 과정에서 지금 되살릴 파일이 지워지지 않게 먼저 옮겨 두고 백업한다
            with tempfile.TemporaryDirectory() as tmp:
                kept = Path(shutil.copy(a.file, tmp))
                print(f"[backup] 복구 전 백업: {make_backup('manual')}")
                result = restore(kept, a.table, True)
        else:
            result = restore(a.file, a.table)
        for t, n in result.items():
            print(f"{t}: {n}행 {'되살림' if a.apply else '되살릴 수 있음'}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.exit(f"[backup] 실패: {e}")
