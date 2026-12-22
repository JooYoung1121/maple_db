"""관리자 비밀번호 확인 — 모든 관리자 API가 이 파일 하나로 확인한다.

- 비밀번호는 환경변수 GAME_ADMIN_PASSWORD 만 쓴다. 코드에 기본값을 두지 않는다(저장소가 공개다).
- 틀린 비밀번호를 여러 번 넣으면 잠시 막는다. 같은 값을 반복해서 보내는 것은 한 번으로 센다
  (예전 비밀번호가 저장된 관리자 화면이 스스로 막히지 않게).
- 비밀번호가 짧으면(12자 미만) 주소를 바꿔 가며 찍는 것에 대비해 전체 횟수도 제한한다.
"""
from __future__ import annotations

import hashlib
import os
import secrets
import threading
import time

from fastapi import HTTPException, Request

WINDOW_SECONDS = 15 * 60
MAX_WRONG_PER_IP = 10      # 한 주소에서 15분 동안 넣어 볼 수 있는 서로 다른 틀린 값
MAX_WRONG_TOTAL = 50       # 짧은 비밀번호일 때 사이트 전체 15분 한도
STRONG_LENGTH = 12

_lock = threading.Lock()
_wrong: dict[str, dict[bytes, float]] = {}   # 주소 → {틀린 값의 해시: 시각}
_trusted: set[str] = set()                   # 맞는 비밀번호를 넣은 적 있는 주소(전체 한도에 걸리지 않음)


def admin_password() -> str:
    return os.environ.get("GAME_ADMIN_PASSWORD", "").strip()


def is_strong() -> bool:
    return len(admin_password()) >= STRONG_LENGTH


def reset_attempts() -> None:
    """테스트용."""
    with _lock:
        _wrong.clear()
        _trusted.clear()


def _client_ip(request: Request) -> str:
    # Railway 프록시가 넣는 실제 접속 주소. X-Forwarded-For 앞부분은 보내는 쪽이 꾸밀 수 있어 뒤로 미룬다.
    real = (request.headers.get("x-real-ip") or "").strip()
    if real:
        return real
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    client = getattr(request, "client", None)
    return forwarded or (client.host if client else "unknown")


def _prune(now: float) -> None:
    for ip in list(_wrong):
        fresh = {h: t for h, t in _wrong[ip].items() if now - t < WINDOW_SECONDS}
        if fresh:
            _wrong[ip] = fresh
        else:
            del _wrong[ip]


def is_admin(request: Request) -> bool:
    """관리자 비밀번호가 맞으면 True. 비밀번호를 안 보냈으면 False. 너무 많이 틀렸으면 429."""
    supplied = request.headers.get("X-Admin-Password") or ""
    expected = admin_password()
    if not supplied or not expected:
        return False
    ip = _client_ip(request)
    now = time.time()
    with _lock:
        _prune(now)
        total = sum(len(v) for v in _wrong.values())
        blocked = len(_wrong.get(ip, ())) >= MAX_WRONG_PER_IP or (
            not is_strong() and ip not in _trusted and total >= MAX_WRONG_TOTAL
        )
        if blocked:
            raise HTTPException(status_code=429, detail="비밀번호를 여러 번 틀렸습니다. 15분 뒤에 다시 시도해 주세요.")
        if secrets.compare_digest(supplied.encode(), expected.encode()):
            _trusted.add(ip)
            return True
        _wrong.setdefault(ip, {})[hashlib.sha256(supplied.encode()).digest()] = now
        return False


def require_admin(request: Request, detail: str = "비밀번호가 틀립니다.") -> None:
    if not is_admin(request):
        raise HTTPException(status_code=403, detail=detail)
