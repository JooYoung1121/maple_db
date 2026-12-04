"""페이지 사용량 집계 — 익명 일별 카운터.

개인 식별 정보는 저장하지 않는다. IP·쿠키·유저 ID 없이 (KST 날짜, 기능 경로)별
조회수와 "그날 처음 본 방문" 수만 더한다. 경로는 사이트 기능 카탈로그
(data/site_features.json, siteFeatures.ts 산출물)에 있는 것만 받아 테이블이 부풀지 않게 한다.

page_views_daily 는 유저 활동 데이터라 배포 SEED_TABLES 에 넣지 않는다.
"""
import json
import re
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from crawler.db import get_connection
from api.routes.admin import _require_admin

router = APIRouter()

KST = timezone(timedelta(hours=9))
SITE_FEATURES_PATH = Path(__file__).resolve().parents[2] / "data" / "site_features.json"
HOME_PATH = "/"
OTHER_PATH = "/_other"  # 카탈로그 밖 경로(상세·숨김 페이지 등)는 한 칸으로 모은다

RATE_LIMIT = 60  # IP당 분당 최대 기록 수 (메모리에서만 쓰고 저장하지 않음)
RATE_WINDOW = 60.0
_rate_lock = threading.Lock()
_rate_hits: dict[str, deque[float]] = {}


def _load_catalog() -> list[dict]:
    try:
        features = json.loads(SITE_FEATURES_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    return [
        {"href": f["href"], "label": f.get("label") or f["href"]}
        for f in features
        if isinstance(f, dict) and isinstance(f.get("href"), str)
    ]


CATALOG = _load_catalog()
ALLOWED_PATHS = {HOME_PATH, OTHER_PATH} | {f["href"] for f in CATALOG}


def kst_now() -> datetime:
    return datetime.now(KST)


def kst_today() -> str:
    return kst_now().strftime("%Y-%m-%d")


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _rate_limited(ip: str, now: float | None = None) -> bool:
    now = time.monotonic() if now is None else now
    with _rate_lock:
        hits = _rate_hits.setdefault(ip, deque())
        while hits and now - hits[0] > RATE_WINDOW:
            hits.popleft()
        if len(hits) >= RATE_LIMIT:
            return True
        hits.append(now)
        # 오래된 IP 키 정리 — 메모리만 쓰므로 가볍게
        if len(_rate_hits) > 5000:
            for key in [k for k, v in _rate_hits.items() if not v or now - v[-1] > RATE_WINDOW]:
                _rate_hits.pop(key, None)
        return False


_SAFE_PATH_RE = re.compile(r"^/[a-z0-9\-/?=&_]{0,80}$")


def normalize_path(raw: str) -> str | None:
    """기록할 경로 키. None 이면 기록하지 않는다(관리자 페이지·잘못된 값)."""
    if not raw.startswith("/") or raw.startswith("/admin"):
        return None
    if CATALOG:
        return raw if raw in ALLOWED_PATHS else OTHER_PATH
    # 카탈로그를 못 읽은 경우: 형식만 검사하고 나머지는 기타로
    return raw if _SAFE_PATH_RE.match(raw) else OTHER_PATH


class PageViewIn(BaseModel):
    path: str = Field(min_length=1, max_length=120)
    unique: bool = False


@router.post("/analytics/pageview")
def record_pageview(body: PageViewIn, request: Request):
    path = normalize_path(body.path)
    if path is None:
        return {"ok": False}
    if _rate_limited(_client_ip(request)):
        return {"ok": False}
    try:
        conn = get_connection()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")
    try:
        conn.execute(
            """INSERT INTO page_views_daily (day, path, views, visitors) VALUES (?, ?, 1, ?)
               ON CONFLICT(day, path) DO UPDATE SET
                 views = views + 1,
                 visitors = visitors + excluded.visitors""",
            [kst_today(), path, 1 if body.unique else 0],
        )
        conn.commit()
    finally:
        conn.close()
    return {"ok": True}


@router.get("/admin/analytics")
def admin_analytics(request: Request, days: int = Query(default=30, ge=1, le=365)):
    _require_admin(request)
    today = kst_now().date()
    start = (today - timedelta(days=days - 1)).isoformat()
    prev_start = (today - timedelta(days=2 * days - 1)).isoformat()
    try:
        conn = get_connection()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")
    try:
        rows = conn.execute(
            """SELECT path,
                      SUM(CASE WHEN day >= ? THEN views ELSE 0 END) AS views,
                      SUM(CASE WHEN day >= ? THEN visitors ELSE 0 END) AS visitors,
                      SUM(CASE WHEN day < ? THEN views ELSE 0 END) AS prev_views,
                      MAX(day) AS last_day
               FROM page_views_daily
               WHERE day >= ?
               GROUP BY path""",
            [start, start, start, prev_start],
        ).fetchall()
        daily = conn.execute(
            """SELECT day, SUM(views) AS views, SUM(visitors) AS visitors
               FROM page_views_daily WHERE day >= ? GROUP BY day ORDER BY day""",
            [start],
        ).fetchall()
        first = conn.execute("SELECT MIN(day) FROM page_views_daily").fetchone()[0]
    finally:
        conn.close()

    labels = {f["href"]: f["label"] for f in CATALOG}
    labels[HOME_PATH] = "홈"
    labels[OTHER_PATH] = "기타(카탈로그 밖)"
    stats = {r["path"]: r for r in rows}
    pages = []
    for path in sorted(set(labels) | set(stats)):
        r = stats.get(path)
        pages.append({
            "path": path,
            "label": labels.get(path, path),
            "views": (r["views"] if r else 0) or 0,
            "visitors": (r["visitors"] if r else 0) or 0,
            "prev_views": (r["prev_views"] if r else 0) or 0,
            "last_day": r["last_day"] if r else None,
        })
    pages.sort(key=lambda p: (-p["views"], p["path"]))
    return {
        "days": days,
        "start": start,
        "collecting_since": first,
        "total_views": sum(p["views"] for p in pages),
        "total_visitors": sum(p["visitors"] for p in pages),
        "daily": [dict(d) for d in daily],
        "pages": pages,
    }
