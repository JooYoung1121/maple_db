"""데이터 수정 제안 — 길드원이 사이트나 AI(MCP)로 제안하고, 관리자가 승인하면 바로 반영한다.

표 두 개로 나눈다(둘 다 유저 데이터 — SEED_TABLES 에 넣지 않는다).
- data_proposals: 누가 무엇을 왜 바꾸자고 했는지와 검토 상태
- data_edits: 승인된 값. 칸(target·key·field)마다 한 줄이고 base 에 원본 값을 둔다

레퍼런스 표(mob_drops·mobs)는 배포할 때마다 시드로 돌아간다. 그래서 서버가 켜질 때
apply_all() 이 승인된 값을 다시 입힌다. 그사이 시드가 다른 값으로 바뀌었으면(공식 패치 반영 등)
덮어쓰지 않고 conflict 로 남겨 관리자가 고르게 한다.
아이템 수치는 표를 고치지 않고 상세 응답에 겹친다(overlay_item).
"""
from __future__ import annotations

import json
import sqlite3
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlsplit

from api.routes.mapleland_reference import require_mapleland_id
from crawler.item_sources import REQ_KEYS, STAT_KEYS

OVERRIDES_PATH = Path(__file__).resolve().parents[1] / "data" / "mapleland_overrides.json"
MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_PENDING = 30          # 한 사람이 검토를 기다리게 둘 수 있는 제안
MAX_PER_DAY = 50
MIN_KILLS = 100           # 실측 확률로 받는 최소 처치 수

# 칸 이름 → (표시 이름, 최솟값, 최댓값)
MOB_FIELDS: dict[str, tuple[str, int, int]] = {
    "level": ("레벨", 1, 250), "hp": ("HP", 1, 2_100_000_000), "mp": ("MP", 0, 2_100_000_000),
    "exp": ("경험치", 0, 100_000_000), "defense": ("물리방어력", 0, 99_999), "magic_defense": ("마법방어력", 0, 99_999),
    "accuracy": ("명중률", 0, 9_999), "evasion": ("회피율", 0, 9_999),
    "physical_damage": ("물리공격력", 0, 99_999), "magic_damage": ("마법공격력", 0, 99_999),
    "speed": ("이동속도", -100, 400),
}
_STAT_LABEL = {
    "incSTR": "STR", "incDEX": "DEX", "incINT": "INT", "incLUK": "LUK", "incMHP": "최대 HP", "incMMP": "최대 MP",
    "incMHPr": "최대 HP(%)", "incMMPr": "최대 MP(%)", "incPAD": "공격력", "incMAD": "마력",
    "incPDD": "물리방어력", "incMDD": "마법방어력", "incACC": "명중률", "incEVA": "회피율",
    "incSpeed": "이동속도", "incJump": "점프력",
}
ITEM_FIELDS: dict[str, tuple[str, int, int]] = {
    **{k: (_STAT_LABEL[k], -999, 30_000) for k in STAT_KEYS},
    **{f"req{k}": (f"요구 {'인기도' if k == 'POP' else k}", 0, 999) for k in REQ_KEYS},
    "level": ("요구 레벨", 0, 250), "tuc": ("업그레이드 가능 횟수", 0, 15), "price": ("상점 판매가", 0, 100_000_000),
}
EVIDENCE_TYPES = {"notice": "공식 공지", "ingame": "게임 화면", "measured": "직접 실측", "other": "기타 자료"}
STATUS_LABEL = {"pending": "검토 중", "approved": "반영됨", "rejected": "거절", "withdrawn": "취소", "reverted": "되돌림"}
DROP_COLUMNS = ("item_name", "drop_rate", "drop_rate_source", "list_source")

SCHEMA = """
CREATE TABLE IF NOT EXISTS data_proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    via TEXT NOT NULL,              -- site | mcp
    client_name TEXT,
    kind TEXT NOT NULL,             -- drop_add | drop_remove | drop_rate | mob_stats | item_stats
    entity_type TEXT NOT NULL,      -- mob | item (제안이 붙는 화면)
    entity_id INTEGER NOT NULL,
    changes TEXT NOT NULL,          -- [{target,key,field,old,new}]
    evidence_type TEXT NOT NULL,
    evidence TEXT NOT NULL,
    evidence_url TEXT,
    sample TEXT,                    -- 실측 {"kills":..,"drops":..}
    warnings TEXT NOT NULL DEFAULT '[]',
    image BLOB,
    image_mime TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    note TEXT,                      -- 관리자가 남긴 말
    created_at TEXT NOT NULL DEFAULT (datetime('now', '+9 hours')),
    decided_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_data_proposals_status ON data_proposals(status, id);
CREATE INDEX IF NOT EXISTS idx_data_proposals_user ON data_proposals(user_id, id);
CREATE TABLE IF NOT EXISTS data_edits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id INTEGER NOT NULL,
    target TEXT NOT NULL,           -- mob | item | drop
    key TEXT NOT NULL,              -- 몹·아이템 번호, 드롭은 '몹:아이템'
    field TEXT NOT NULL,
    base TEXT NOT NULL,             -- 제안을 하나도 입히지 않은 원본 값(JSON)
    value TEXT NOT NULL,
    status TEXT NOT NULL,           -- active | superseded | conflict | reverted
    superseded_by INTEGER,
    seed_value TEXT,                -- conflict 일 때 지금 원본에 있는 값
    created_at TEXT NOT NULL DEFAULT (datetime('now', '+9 hours'))
);
CREATE INDEX IF NOT EXISTS idx_data_edits_key ON data_edits(target, key, status);
"""


class EditError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def ensure_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


# ── 사람 ─────────────────────────────────────────────────
def require_guild_member(conn, uid: Optional[int]) -> int:
    row = conn.execute("SELECT guild_member FROM users WHERE id=?", (uid,)).fetchone() if uid is not None else None
    if not row:
        raise EditError(401, "디스코드 로그인이 필요합니다.")
    if row["guild_member"] != 1:
        raise EditError(403, "추억길드 디스코드 서버 멤버만 수정을 제안할 수 있습니다.")
    return uid


# ── 이름 ─────────────────────────────────────────────────
def _name(conn, kind: str, entity_id: int) -> str:
    row = conn.execute(
        """SELECT name_en FROM entity_names_en WHERE entity_type=? AND entity_id=? AND source IN ('mapleland-current','kms')
           ORDER BY source='mapleland-current' DESC LIMIT 1""", (kind, entity_id)).fetchone()
    if row:
        return row["name_en"]
    row = conn.execute(f"SELECT name FROM {'mobs' if kind == 'mob' else 'items'} WHERE id=?", (entity_id,)).fetchone()
    return row["name"] if row else str(entity_id)


# ── 지금 값 읽고 쓰기 ────────────────────────────────────
def _drop_key(mob_id: int, item_id: int) -> str:
    return f"{mob_id}:{item_id}"


def _item_block(conn, item_id: int, with_edits: bool) -> dict | None:
    from api.routes.items import _mapleland_block
    row = conn.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
    block = _mapleland_block(conn, dict(row), with_edits=with_edits) if row else None
    return block if block and block.get("stats") is not None else None


def _item_values(block: dict) -> dict[str, int]:
    values = {k: 0 for k in STAT_KEYS} | {line["key"]: line["value"] for line in block["stats"]}
    values |= {f"req{k}": (block.get("req") or {}).get(k) or 0 for k in REQ_KEYS}
    return values | {k: block.get(k) or 0 for k in ("level", "tuc", "price")}


def _read(conn, target: str, key: str, field: str, with_edits: bool = True) -> Any:
    if target == "mob":
        row = conn.execute(f"SELECT {field} FROM mobs WHERE id=?", (int(key),)).fetchone() if field in MOB_FIELDS else None
        return row[0] if row else None
    if target == "item":
        block = _item_block(conn, int(key), with_edits)
        return _item_values(block).get(field) if block else None
    mob_id, item_id = key.split(":")
    row = conn.execute(f"SELECT {','.join(DROP_COLUMNS)} FROM mob_drops WHERE mob_id=? AND item_id=?", (mob_id, item_id)).fetchone()
    return dict(row) if row else None


def _write(conn, target: str, key: str, field: str, value: Any) -> None:
    if target == "mob" and field in MOB_FIELDS:
        conn.execute(f"UPDATE mobs SET {field}=? WHERE id=?", (value, int(key)))
    elif target == "drop":
        mob_id, item_id = key.split(":")
        conn.execute("DELETE FROM mob_drops WHERE mob_id=? AND item_id=?", (mob_id, item_id))
        if value is not None:
            conn.execute(f"INSERT INTO mob_drops (mob_id, item_id, {','.join(DROP_COLUMNS)}) VALUES (?,?,?,?,?,?)",
                         (mob_id, item_id, *(value.get(c) for c in DROP_COLUMNS)))


def overlay_item(conn, item_id: int, resolved: dict, original: dict) -> dict:
    """승인된 아이템 수치를 병합 결과 위에 겹친다. 출처 이름은 'guild'."""
    try:
        rows = conn.execute("SELECT field, value FROM data_edits WHERE target='item' AND key=? AND status='active'", (str(item_id),)).fetchall()
    except sqlite3.OperationalError:
        return resolved
    if not rows:
        return resolved
    lines = {line["key"]: line for line in resolved["stats"]}
    for row in rows:
        field, value = row["field"], json.loads(row["value"])
        if field in STAT_KEYS:
            lines.pop(field, None)
            if value:
                lines[field] = {"key": field, "value": value, "source": "guild", "min": None, "max": None, "conflict": False}
            resolved["conflicts"] = [c for c in resolved["conflicts"] if c["key"] != field]
        elif field.startswith("req"):
            resolved["req"] = {k: 0 for k in REQ_KEYS} | (resolved.get("req") or {}) | {field[3:]: value}
        elif field in ("level", "tuc", "price"):
            resolved[field] = value
            if field == "level":
                resolved["level_conflict"] = None
    resolved["stats"] = [lines[k] for k in STAT_KEYS if k in lines]
    diff = []
    for key in STAT_KEYS:
        ours, theirs = (lines.get(key) or {}).get("value", 0), int(original.get(key) or 0)
        if ours != theirs:
            diff.append({"key": key, "mapleland": ours, "original": theirs})
    resolved["diff"] = diff
    resolved["sources_used"] = ["guild", *resolved["sources_used"]]
    resolved["source_meta"] = {"guild": {"label": "길드원 제안 · 운영자 승인", "short": "길드원 확인", "url": None}, **resolved["source_meta"]}
    return resolved


def current_values(conn, entity_type: str, entity_id: int) -> Optional[dict]:
    """제안 화면에 채울 지금 값. 수치를 고칠 수 없는 대상이면 None."""
    if entity_type == "mob":
        _require_mob(conn, entity_id)
        row = conn.execute(f"SELECT {','.join(MOB_FIELDS)} FROM mobs WHERE id=?", (entity_id,)).fetchone()
        return {k: row[k] or 0 for k in MOB_FIELDS}
    _require_item(conn, entity_id)
    block = _item_block(conn, entity_id, True) if 1_000_000 <= entity_id < 2_000_000 else None
    return {k: v for k, v in _item_values(block).items() if k in ITEM_FIELDS} if block else None


# ── 제안 검사 ────────────────────────────────────────────
def _int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise EditError(400, f"{label}은(는) 숫자여야 합니다.")
    try:
        number = float(str(value).replace(",", ""))
        if number != int(number):
            raise ValueError
        return int(number)
    except (ValueError, OverflowError):
        raise EditError(400, f"{label}은(는) 정수여야 합니다.")


def _require_mob(conn, mob_id: int) -> None:
    row = conn.execute("SELECT is_boss, COALESCE(is_hidden,0) AS hidden FROM mobs WHERE id=?", (mob_id,)).fetchone()
    if not row or row["hidden"] or not (require_mapleland_id(mob_id, "mobs") or row["is_boss"]):
        raise EditError(404, f"사이트에 없는 몬스터입니다 (번호 {mob_id}). 먼저 검색해서 번호를 확인해 주세요.")


def _require_item(conn, item_id: int) -> None:
    if not require_mapleland_id(item_id, "items") or not conn.execute("SELECT 1 FROM items WHERE id=?", (item_id,)).fetchone():
        raise EditError(404, f"메랜 도감에 없는 아이템입니다 (번호 {item_id}). 먼저 검색해서 번호를 확인해 주세요.")


@lru_cache(maxsize=1)
def _overrides() -> dict:
    try:
        return json.loads(OVERRIDES_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _evidence(data: dict) -> tuple[str, str, Optional[str]]:
    kind = str(data.get("evidence_type") or "")
    if kind not in EVIDENCE_TYPES:
        raise EditError(400, "근거 종류를 골라 주세요: " + ", ".join(f"{k}({v})" for k, v in EVIDENCE_TYPES.items()))
    text = " ".join(str(data.get("evidence") or "").split())
    if not 10 <= len(text) <= 500:
        raise EditError(400, "근거를 10~500자로 적어 주세요. 언제 어디서 어떻게 확인했는지가 필요합니다.")
    url = str(data.get("evidence_url") or "").strip() or None
    if url:
        try:
            parts = urlsplit(url)
            valid = parts.scheme in ("http", "https") and bool(parts.hostname) and len(url) <= 500 and not any(c.isspace() for c in url)
        except ValueError:
            valid = False
        if not valid:
            raise EditError(400, "근거 링크는 http 또는 https 주소여야 합니다.")
    if kind == "notice" and not url:
        raise EditError(400, "공식 공지가 근거면 공지 링크를 넣어 주세요.")
    return kind, text, url


def _measured(data: dict) -> Optional[dict]:
    if data.get("kills") in (None, "") and data.get("drops") in (None, ""):
        return None
    kills, drops = _int(data.get("kills"), "잡은 수"), _int(data.get("drops"), "나온 수")
    if kills < MIN_KILLS:
        raise EditError(400, f"실측 확률은 {MIN_KILLS}마리 이상 잡은 기록부터 받습니다.")
    if not 1 <= drops <= kills <= 10_000_000:
        raise EditError(400, "나온 수는 1개 이상이고 잡은 수보다 클 수 없습니다.")
    return {"kills": kills, "drops": drops}


def _drop_changes(conn, data: dict) -> tuple[list[dict], list[str], Optional[dict], tuple[str, int]]:
    kind = data["kind"]
    mob_id, item_id = _int(data.get("mob_id"), "몬스터 번호"), _int(data.get("item_id"), "아이템 번호")
    _require_mob(conn, mob_id)
    _require_item(conn, item_id)
    key = _drop_key(mob_id, item_id)
    old = _read(conn, "drop", key, "row")
    sample = _measured(data) if kind != "drop_remove" else None
    warnings: list[str] = []
    if kind == "drop_add":
        if old:
            raise EditError(409, "이미 있는 드롭입니다. 확률만 고치려면 실측 확률로 제안해 주세요.")
        new = {"item_name": _name(conn, "item", item_id), "drop_rate": None, "drop_rate_source": None, "list_source": "community"}
    elif not old:
        raise EditError(404, "사이트에 없는 드롭입니다.")
    else:
        # 저장소에 있는 실측값은 덮어쓰지 않는다. 승인된 제안으로 들어온 실측값은 표본이 더 클 때만 바꾼다
        if "community" in (old["drop_rate_source"], old["list_source"]):
            before = conn.execute(
                """SELECT p.sample FROM data_edits e JOIN data_proposals p ON p.id=e.proposal_id
                   WHERE e.target='drop' AND e.key=? AND e.status='active'""", (key,)).fetchone()
            if not before:
                raise EditError(409, "이미 실측으로 확인된 드롭이라 제안으로 바꾸지 않습니다. 운영진에게 직접 알려 주세요.")
            known = json.loads(before["sample"] or "null")
            if kind == "drop_rate" and known and sample and sample["kills"] <= known["kills"]:
                raise EditError(409, f"이미 {known['kills']:,}마리 실측이 반영돼 있습니다. 표본이 더 큰 기록만 받습니다.")
        if old["list_source"] == "official":
            warnings.append("공식 패치노트에 나온 드롭입니다.")
        new = None if kind == "drop_remove" else dict(old)
        if kind == "drop_remove" and not old["list_source"] == "matip":
            warnings.append("한 번도 나오지 않았다는 것만으로는 드롭이 없다고 확인되지 않습니다.")
    if kind == "drop_rate" and not sample:
        raise EditError(400, "확률은 실측으로만 바꿀 수 있습니다. 잡은 수와 나온 수를 넣어 주세요.")
    if sample:
        rate = sample["drops"] / sample["kills"]
        new |= {"drop_rate": rate, "drop_rate_source": "community"}
        if sample["drops"] < 10:
            warnings.append(f"나온 수가 {sample['drops']}개라 확률 오차가 큽니다.")
        if old and old["drop_rate"] and not 0.5 <= rate / old["drop_rate"] <= 2:
            warnings.append("지금 표시된 확률과 2배 넘게 다릅니다.")
    if new == old:
        raise EditError(409, "지금 값과 같습니다.")
    entity = ("item", item_id) if data.get("from") == "item" else ("mob", mob_id)
    return [{"target": "drop", "key": key, "field": "row", "old": old, "new": new}], warnings, sample, entity


def _stat_changes(conn, data: dict) -> tuple[list[dict], list[str], None, tuple[str, int]]:
    target = "mob" if data["kind"] == "mob_stats" else "item"
    fields = MOB_FIELDS if target == "mob" else ITEM_FIELDS
    entity_id = _int(data.get("id"), "번호")
    requested = data.get("changes")
    if not isinstance(requested, dict) or not 1 <= len(requested) <= len(fields):
        raise EditError(400, "바꿀 칸과 새 값을 하나 이상 넣어 주세요.")
    unknown = [k for k in requested if k not in fields]
    if unknown:
        raise EditError(400, f"고칠 수 없는 칸입니다: {', '.join(map(str, unknown))[:100]}. 가능한 칸: {', '.join(fields)}")
    (_require_mob if target == "mob" else _require_item)(conn, entity_id)
    if target == "item":
        if not 1_000_000 <= entity_id < 2_000_000:
            raise EditError(400, "수치 수정은 장비 아이템만 받습니다.")
        block = _item_block(conn, entity_id, True)
        if not block:
            raise EditError(409, "이 아이템은 비교할 메랜 수치 자료가 없어 제안으로 고칠 수 없습니다. 운영진에게 알려 주세요.")
        current = _item_values(block)
    else:
        current = dict(conn.execute("SELECT * FROM mobs WHERE id=?", (entity_id,)).fetchone())
    pinned = (_overrides().get("mobs" if target == "mob" else "items") or {}).get(str(entity_id)) or {}
    changes, warnings = [], []
    for field, raw in requested.items():
        label, low, high = fields[field]
        new, old = _int(raw, label), current.get(field)
        if not low <= new <= high:
            raise EditError(400, f"{label}은(는) {low:,}~{high:,} 사이여야 합니다.")
        if new == (old or 0):
            continue
        changes.append({"target": target, "key": str(entity_id), "field": field, "old": old, "new": new})
        if old and new and not 0.5 <= abs(new / old) <= 2:
            warnings.append(f"{label}이(가) 지금 값과 2배 넘게 다릅니다.")
        if field in pinned or field in (pinned.get("stats") or {}):
            warnings.append(f"{label}은(는) 운영자가 이미 확인해 고정한 값입니다.")
    if not changes:
        raise EditError(409, "지금 값과 같습니다.")
    return changes, warnings, None, (target, entity_id)


def submit(conn, uid: Optional[int], data: dict, via: str = "site", client_name: Optional[str] = None) -> dict:
    require_guild_member(conn, uid)
    kind = data.get("kind")
    if kind in ("drop_add", "drop_remove", "drop_rate"):
        build = _drop_changes
    elif kind in ("mob_stats", "item_stats"):
        build = _stat_changes
    else:
        raise EditError(400, "제안 종류가 올바르지 않습니다.")
    evidence_type, evidence, url = _evidence(data)
    conn.execute("BEGIN IMMEDIATE")
    try:
        changes, warnings, sample, (entity_type, entity_id) = build(conn, data)
        waiting, today = conn.execute(
            """SELECT COALESCE(SUM(status='pending'),0), COALESCE(SUM(created_at >= datetime('now','+9 hours','-1 day')),0)
               FROM data_proposals WHERE user_id=?""", (uid,)).fetchone()
        if waiting >= MAX_PENDING or today >= MAX_PER_DAY:
            raise EditError(429, f"검토를 기다리는 제안은 {MAX_PENDING}건, 하루 제안은 {MAX_PER_DAY}건까지입니다.")
        wanted = {(c["target"], c["key"], c["field"]): _dump(c["new"]) for c in changes}
        rivals = 0
        for row in conn.execute("SELECT changes FROM data_proposals WHERE status='pending'"):
            theirs = {(c["target"], c["key"], c["field"]): _dump(c["new"]) for c in json.loads(row["changes"])}
            if theirs == wanted:
                raise EditError(409, "같은 제안이 이미 검토를 기다리고 있습니다.")
            rivals += bool(theirs.keys() & wanted.keys())
        if rivals:
            warnings.append(f"같은 칸을 다르게 고치자는 제안이 {rivals}건 더 있습니다.")
        if evidence_type == "other" and not url:
            warnings.append("링크가 없는 기타 자료입니다.")
        cur = conn.execute(
            """INSERT INTO data_proposals (user_id, via, client_name, kind, entity_type, entity_id, changes,
                 evidence_type, evidence, evidence_url, sample, warnings) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (uid, via, (client_name or "")[:60] or None, kind, entity_type, entity_id, _dump(changes),
             evidence_type, evidence, url, _dump(sample) if sample else None, _dump(warnings)))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return public(conn, _get(conn, cur.lastrowid))


# ── 보여주기 ─────────────────────────────────────────────
_COLUMNS = """p.id, p.user_id, p.via, p.client_name, p.kind, p.entity_type, p.entity_id, p.changes, p.evidence_type, p.evidence,
  p.evidence_url, p.sample, p.warnings, p.image IS NOT NULL AS has_image, p.status, p.note, p.created_at, p.decided_at"""


def _get(conn, proposal_id: int):
    row = conn.execute(f"SELECT {_COLUMNS} FROM data_proposals p WHERE p.id=?", (proposal_id,)).fetchone()
    if not row:
        raise EditError(404, "없는 제안입니다.")
    return row


def _value_text(value: Any) -> str:
    return "없음" if value is None else f"{value:,}"


def _drop_text(row: Optional[dict]) -> str:
    from api.drop_rates import SOURCE_LABELS, format_percent
    if not row:
        return "드롭 없음"
    source = SOURCE_LABELS.get(row.get("drop_rate_source") or row.get("list_source") or "")
    text = format_percent(row["drop_rate"]) if row.get("drop_rate") is not None else "확률 미상"
    return f"드롭함 · {text}" + (f" ({source})" if source and row.get("drop_rate") is not None else "")


def _lines(conn, changes: list[dict]) -> list[dict]:
    out = []
    for c in changes:
        if c["target"] == "drop":
            mob_id, item_id = map(int, c["key"].split(":"))
            label = f"{_name(conn, 'mob', mob_id)} → {_name(conn, 'item', item_id)}"
            out.append({"label": label, "old": _drop_text(c["old"]), "new": _drop_text(c["new"])})
        else:
            label = (MOB_FIELDS if c["target"] == "mob" else ITEM_FIELDS)[c["field"]][0]
            out.append({"label": label, "old": _value_text(c["old"]), "new": _value_text(c["new"])})
    return out


KIND_LABEL = {"drop_add": "드롭 추가", "drop_remove": "드롭 삭제", "drop_rate": "실측 드롭 확률",
              "mob_stats": "몬스터 능력치", "item_stats": "아이템 수치"}


def public(conn, row) -> dict:
    return {
        "id": row["id"], "kind": row["kind"], "kind_label": KIND_LABEL[row["kind"]], "via": row["via"],
        "entity_type": row["entity_type"], "entity_id": row["entity_id"],
        "entity_name": _name(conn, row["entity_type"], row["entity_id"]),
        "lines": _lines(conn, json.loads(row["changes"])),
        "evidence_type": row["evidence_type"], "evidence_label": EVIDENCE_TYPES[row["evidence_type"]],
        "evidence": row["evidence"], "evidence_url": row["evidence_url"],
        "sample": json.loads(row["sample"]) if row["sample"] else None, "warnings": json.loads(row["warnings"]),
        "has_image": bool(row["has_image"]), "status": row["status"], "status_label": STATUS_LABEL[row["status"]],
        "note": row["note"], "created_at": row["created_at"], "decided_at": row["decided_at"],
    }


def mine(conn, uid: Optional[int], limit: int = 50) -> list[dict]:
    require_guild_member(conn, uid)
    rows = conn.execute(f"SELECT {_COLUMNS} FROM data_proposals p WHERE p.user_id=? ORDER BY p.id DESC LIMIT ?", (uid, limit)).fetchall()
    return [public(conn, r) for r in rows]


def _own(conn, uid: Optional[int], proposal_id: int):
    require_guild_member(conn, uid)
    row = _get(conn, proposal_id)
    if row["user_id"] != uid:
        raise EditError(404, "없는 제안입니다.")
    return row


def check_can_attach(conn, uid: Optional[int], proposal_id: int) -> None:
    if _own(conn, uid, proposal_id)["status"] != "pending":
        raise EditError(409, "이미 검토가 끝난 제안입니다.")


def attach_image(conn, uid: Optional[int], proposal_id: int, data: bytes) -> dict:
    from api.tree_contest import detect_mime
    check_can_attach(conn, uid, proposal_id)
    mime = detect_mime(data)
    if not mime or len(data) > MAX_IMAGE_BYTES:
        raise EditError(400, "4MB 이하의 JPG · PNG · WEBP 사진만 올릴 수 있습니다.")
    conn.execute("UPDATE data_proposals SET image=?, image_mime=? WHERE id=? AND status='pending'", (data, mime, proposal_id))
    conn.commit()
    return public(conn, _get(conn, proposal_id))


def image(conn, proposal_id: int, uid: Optional[int] = None, admin: bool = False) -> tuple[bytes, str]:
    if not admin:
        _own(conn, uid, proposal_id)
    row = conn.execute("SELECT image, image_mime FROM data_proposals WHERE id=? AND image IS NOT NULL", (proposal_id,)).fetchone()
    if not row:
        raise EditError(404, "사진이 없습니다.")
    return bytes(row["image"]), row["image_mime"]


def withdraw(conn, uid: Optional[int], proposal_id: int) -> dict:
    _own(conn, uid, proposal_id)
    done = conn.execute("UPDATE data_proposals SET status='withdrawn', decided_at=datetime('now','+9 hours') WHERE id=? AND status='pending'",
                        (proposal_id,)).rowcount
    conn.commit()
    if not done:
        raise EditError(409, "이미 검토가 끝난 제안입니다.")
    return public(conn, _get(conn, proposal_id))


# ── 관리자 ───────────────────────────────────────────────
def admin_list(conn, status: str = "pending", limit: int = 100) -> dict:
    conflict = "EXISTS (SELECT 1 FROM data_edits e WHERE e.proposal_id=p.id AND e.status='conflict')"
    where, params = ("1=1", []) if status == "all" else (conflict, []) if status == "conflict" else ("p.status=?", [status])
    rows = conn.execute(
        f"""SELECT {_COLUMNS}, COALESCE(u.guild_nick, u.global_name, u.username, '탈퇴한 사용자') AS author, {conflict} AS conflict
            FROM data_proposals p LEFT JOIN users u ON u.id=p.user_id
            WHERE {where} ORDER BY p.id {'ASC' if status == 'pending' else 'DESC'} LIMIT ?""", (*params, limit)).fetchall()
    out = []
    for row in rows:
        item = public(conn, row) | {"author": row["author"], "client_name": row["client_name"], "conflict": bool(row["conflict"]), "stale": False}
        changes = json.loads(row["changes"])
        if row["status"] == "pending":
            # 제안한 뒤 값이 바뀌었으면 승인할 수 없다고 미리 알린다
            item["stale"] = any(_dump(_read(conn, c["target"], c["key"], c["field"])) != _dump(c["old"]) for c in changes)
        if row["conflict"]:
            edits = conn.execute("SELECT target, key, field, value, seed_value FROM data_edits WHERE proposal_id=? AND status='conflict'", (row["id"],))
            item["conflict_lines"] = _lines(conn, [
                {"target": e["target"], "key": e["key"], "field": e["field"], "old": json.loads(e["seed_value"] or "null"), "new": json.loads(e["value"])}
                for e in edits])
        out.append(item)
    counts = {r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) AS n FROM data_proposals GROUP BY status")}
    counts["conflict"] = conn.execute("SELECT COUNT(DISTINCT proposal_id) FROM data_edits WHERE status='conflict'").fetchone()[0]
    return {"proposals": out, "counts": counts}


def _approve(conn, row) -> None:
    for c in json.loads(row["changes"]):
        target, key, field, new = c["target"], c["key"], c["field"], c["new"]
        current = _read(conn, target, key, field)
        if _dump(current) != _dump(c["old"]):
            raise EditError(409, "제안한 뒤 사이트 값이 바뀌었습니다. 거절하고 새 값으로 다시 제안받아 주세요.")
        older = conn.execute("SELECT id, base, status FROM data_edits WHERE target=? AND key=? AND field=? AND status IN ('active','conflict')",
                             (target, key, field)).fetchall()
        active = next((e for e in older if e["status"] == "active"), None)
        edit_id = conn.execute(
            "INSERT INTO data_edits (proposal_id, target, key, field, base, value, status) VALUES (?,?,?,?,?,?,'active')",
            (row["id"], target, key, field, active["base"] if active else _dump(current), _dump(new))).lastrowid
        for e in older:
            if e["status"] == "active":
                conn.execute("UPDATE data_edits SET status='superseded', superseded_by=? WHERE id=?", (edit_id, e["id"]))
            else:
                conn.execute("UPDATE data_edits SET status='reverted' WHERE id=?", (e["id"],))
        _write(conn, target, key, field, new)


def _revert(conn, row) -> None:
    edits = conn.execute("SELECT * FROM data_edits WHERE proposal_id=? AND status IN ('active','superseded','conflict')", (row["id"],)).fetchall()
    for e in edits:
        older = conn.execute("SELECT id, value FROM data_edits WHERE superseded_by=? AND status='superseded'", (e["id"],)).fetchone()
        if e["status"] == "active":
            _write(conn, e["target"], e["key"], e["field"], json.loads(older["value"] if older else e["base"]))
            if older:
                conn.execute("UPDATE data_edits SET status='active', superseded_by=NULL WHERE id=?", (older["id"],))
        elif older:  # 더 새 제안에 덮인 상태 — 값은 그대로 두고 순서만 잇는다
            conn.execute("UPDATE data_edits SET superseded_by=? WHERE id=?", (e["superseded_by"], older["id"]))
        conn.execute("UPDATE data_edits SET status='reverted' WHERE id=?", (e["id"],))


def _reapply(conn, row) -> None:
    edits = conn.execute("SELECT * FROM data_edits WHERE proposal_id=? AND status='conflict'", (row["id"],)).fetchall()
    if not edits:
        raise EditError(409, "원본과 달라진 항목이 없습니다.")
    for e in edits:
        base = _dump(_read(conn, e["target"], e["key"], e["field"], with_edits=False))
        conn.execute("UPDATE data_edits SET status='active', base=?, seed_value=NULL WHERE id=?", (base, e["id"]))
        _write(conn, e["target"], e["key"], e["field"], json.loads(e["value"]))


# 작업 → (할 수 있는 상태, 바뀔 상태, 함수)
_ACTIONS = {
    "approve": ("pending", "approved", _approve),
    "reject": ("pending", "rejected", None),
    "revert": ("approved", "reverted", _revert),
    "reapply": ("approved", "approved", _reapply),
}


def decide(conn, proposal_id: int, action: str, note: str = "") -> dict:
    if action not in _ACTIONS:
        raise EditError(400, "할 수 없는 작업입니다.")
    before, after, work = _ACTIONS[action]
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = _get(conn, proposal_id)
        if row["status"] != before:
            raise EditError(409, "이미 처리된 제안입니다. 새로고침해 주세요.")
        if work:
            work(conn, row)
        conn.execute("UPDATE data_proposals SET status=?, note=COALESCE(?, note), decided_at=datetime('now','+9 hours') WHERE id=?",
                     (after, note.strip()[:300] or None, proposal_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return public(conn, _get(conn, proposal_id))


# ── 배포 뒤 다시 입히기 ──────────────────────────────────
def apply_all(conn) -> dict[str, int]:
    """시드로 돌아간 값 위에 승인된 수정을 다시 입힌다. 여러 번 돌려도 결과가 같다."""
    counts = {"applied": 0, "kept": 0, "conflict": 0}
    conn.execute("BEGIN IMMEDIATE")
    try:
        for e in conn.execute("SELECT * FROM data_edits WHERE status IN ('active','conflict') ORDER BY id").fetchall():
            current = _dump(_read(conn, e["target"], e["key"], e["field"], with_edits=False))
            if current == e["value"]:
                state = "kept"
            elif current == e["base"]:
                _write(conn, e["target"], e["key"], e["field"], json.loads(e["value"]))
                state = "applied"
            else:
                state = "conflict"
            counts[state] += 1
            conn.execute("UPDATE data_edits SET status=?, seed_value=? WHERE id=?",
                         ("conflict", current, e["id"]) if state == "conflict" else ("active", None, e["id"]))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return counts
