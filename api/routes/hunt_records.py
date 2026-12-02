"""사냥 정산: 서버 계산, 소유자 편집, 명시적으로 공유한 기록만 공개."""
import json
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from crawler.db import get_connection
from api.routes.auth import current_user_id

router = APIRouter(prefix="/hunt-records")
EXP = json.loads((Path(__file__).resolve().parents[2] / "web/data/expTable.json").read_text())
Money = Annotated[int, Field(ge=0, le=100_000_000_000, strict=True)]
Count = Annotated[int, Field(ge=0, le=1_000_000, strict=True)]


class Potion(BaseModel):
    item_id: int = Field(gt=0)
    name: str = Field(default="", max_length=150)
    start: Count = 0
    added: Count = 0
    end: Count = 0
    unit_cost: Money = 0

    @model_validator(mode="after")
    def check_inventory(self):
        if self.end > self.start + self.added:
            raise ValueError("종료 수량이 시작+보충 수량보다 큽니다. 보충분을 입력하세요.")
        return self


class Loot(BaseModel):
    item_id: int = Field(gt=0)
    name: str = Field(default="", max_length=150)
    quantity: Count = 0
    sold: Count = 0
    npc_price: Money | None = None
    sale_total: Money = 0
    fee: Money = 0

    @model_validator(mode="after")
    def check_sale(self):
        if self.sold > self.quantity:
            raise ValueError("판매 수량이 획득 수량보다 큽니다.")
        if not self.sold and (self.sale_total or self.fee):
            raise ValueError("판매대금이 있으면 판매 수량을 입력하세요.")
        if self.fee > self.sale_total:
            raise ValueError("수수료는 판매대금을 초과할 수 없습니다.")
        return self


class HuntInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    client_key: UUID
    version: int = Field(default=1, ge=1)
    visibility: Literal["private", "public"] = "private"
    map_name: str = Field(min_length=1, max_length=100)
    job: str = Field(min_length=1, max_length=40)
    note: str = Field(default="", max_length=2000)
    duration_seconds: int = Field(ge=1, le=86400, strict=True)
    start_level: int = Field(ge=1, le=200, strict=True)
    end_level: int = Field(ge=1, le=200, strict=True)
    start_exp: Money = 0
    end_exp: Money = 0
    meso: Money = 0  # 직접 획득 메소만. 전리품 판매대금 제외. inventory 모드에서는 서버가 다시 계산한다.
    # inventory: 시작·종료 보유 메소 차이 + 사냥 중 쓴 메소 − 사냥 중 판매 수입 = 직접 획득 메소.
    # 필드가 없는 이전 기록은 direct(직접 입력)로 처리한다.
    meso_mode: Literal["inventory", "direct"] = "direct"
    meso_start: Money = 0
    meso_end: Money = 0
    meso_shop_spent: Money = 0
    meso_shop_income: Money = 0
    other_cost: Money = 0
    potions: list[Potion] = Field(default_factory=list, max_length=40)
    loot: list[Loot] = Field(default_factory=list, max_length=80)

    @model_validator(mode="after")
    def check_exp(self):
        for level, exp in ((self.start_level, self.start_exp), (self.end_level, self.end_exp)):
            if (level == 200 and exp != 0) or (level < 200 and exp >= EXP[level]):
                raise ValueError("현재 경험치는 해당 레벨 필요 경험치 미만이어야 합니다. 200레벨은 0을 입력하세요.")
        if self.meso_mode == "inventory":
            picked = self.meso_end - self.meso_start + self.meso_shop_spent - self.meso_shop_income
            if picked < 0:
                raise ValueError("보유 메소 계산 결과 주운 메소가 음수입니다. 종료 보유 메소와 사냥 중 쓴 메소를 확인하세요.")
            if picked > 100_000_000_000:
                raise ValueError("주운 메소는 1,000억 이하여야 합니다.")
            self.meso = picked
        for lines in (self.potions, self.loot):
            if len({line.item_id for line in lines}) != len(lines):
                raise ValueError("같은 아이템은 한 줄에 합쳐 입력하세요.")
        return self


def calculate(body: HuntInput) -> dict:
    experience = sum(EXP[1:body.end_level]) + body.end_exp - sum(EXP[1:body.start_level]) - body.start_exp
    cost = sum((p.start + p.added - p.end) * p.unit_cost for p in body.potions)
    sales = sum(p.sale_total for p in body.loot)
    fees = sum(p.fee for p in body.loot)
    remaining = sum((p.quantity - p.sold) * (p.npc_price or 0) for p in body.loot)
    npc_total = sum(p.quantity * (p.npc_price or 0) for p in body.loot)
    net = body.meso + sales - fees - cost - body.other_cost
    result = dict(exp=experience, meso=body.meso, sales=sales, fees=fees,
                  potion_cost=cost, other_cost=body.other_cost, net=net,
                  remaining_npc=remaining, total_with_npc=net + remaining,
                  npc_baseline=body.meso + npc_total - cost - body.other_cost,
                  unknown_npc=sum(p.quantity - p.sold for p in body.loot if p.npc_price is None),
                  exp_per_hour=(experience * 7200 + body.duration_seconds) // (2 * body.duration_seconds),
                  net_per_hour=(net * 7200 + body.duration_seconds) // (2 * body.duration_seconds))
    if any(abs(value) > 9_007_199_254_740_991 for value in result.values()):
        raise HTTPException(422, "입력 금액·수량의 합계가 너무 큽니다.")
    return result


def _user(conn, request: Request):
    uid = current_user_id(request)
    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone() if uid else None
    if not row:
        raise HTTPException(401, "로그인 후 저장할 수 있습니다.")
    return row


def _canonical_items(conn, body: HuntInput):
    # 가격은 이용자의 실제 입력값으로 보존하되, 이름과 ID는 DB에서 검증한다.
    for line in [*body.potions, *body.loot]:
        row = conn.execute("""SELECT i.name, COALESCE((SELECT name_en FROM entity_names_en
            WHERE entity_type='item' AND entity_id=i.id
            ORDER BY CASE source WHEN 'mapleland-current' THEN 0 WHEN 'kms' THEN 1 ELSE 2 END LIMIT 1), i.name) AS label
            FROM items i WHERE id=? AND COALESCE(is_hidden,0)=0""", (line.item_id,)).fetchone()
        if not row:
            raise HTTPException(422, f"아이템 {line.item_id}을 찾을 수 없습니다.")
        line.name = row["label"]


def _record(row, uid):
    return {"id": row["id"], "owned": row["user_id"] == uid,
            "author": row["author"] or "모험가", "created_at": row["created_at"],
            "updated_at": row["updated_at"], "version": row["version"],
            "data": json.loads(row["payload_json"]), "summary": json.loads(row["summary_json"])}


SELECT = """SELECT h.*, COALESCE(NULLIF(u.site_nickname,''), NULLIF(u.guild_nick,''),
    NULLIF(u.global_name,''),u.username) AS author FROM hunt_records h
    JOIN users u ON u.id=h.user_id"""


@router.get("")
def list_records(request: Request, mine: bool = False, q: str = Query("", max_length=100),
                 job: str = Query("", max_length=40), level_min: int = Query(1, ge=1, le=200),
                 level_max: int = Query(200, ge=1, le=200), page: int = Query(1, ge=1),
                 per_page: int = Query(12, ge=1, le=30)):
    conn = get_connection()
    try:
        uid = _user(conn, request)["id"] if mine else current_user_id(request)
        clauses = ["h.user_id=?" if mine else "h.visibility='public'", "h.level BETWEEN ? AND ?"]
        params = ([uid] if mine else []) + [level_min, level_max]
        if q:
            clauses.append("h.map_name LIKE ? ESCAPE '\\'")
            params.append("%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
        if job:
            clauses.append("h.job=?")
            params.append(job)
        where = " WHERE " + " AND ".join(clauses)
        total = conn.execute("SELECT COUNT(*) FROM hunt_records h" + where, params).fetchone()[0]
        rows = conn.execute(SELECT + where + " ORDER BY h.id DESC LIMIT ? OFFSET ?",
                            params + [per_page, (page - 1) * per_page]).fetchall()
        return {"records": [_record(r, uid) for r in rows], "total": total}
    finally:
        conn.close()


@router.get("/{record_id}")
def get_record(record_id: int, request: Request):
    conn = get_connection()
    try:
        uid = current_user_id(request)
        row = conn.execute(SELECT + " WHERE h.id=?", (record_id,)).fetchone()
        if not row or (row["visibility"] != "public" and row["user_id"] != uid):
            raise HTTPException(404, "기록을 찾을 수 없습니다.")
        return _record(row, uid)
    finally:
        conn.close()


@router.post("")
def create_record(body: HuntInput, request: Request):
    conn = get_connection()
    try:
        uid = _user(conn, request)["id"]
        _canonical_items(conn, body)
        summary = calculate(body)
        conn.execute("""INSERT INTO hunt_records
            (user_id,client_key,visibility,map_name,job,level,payload_json,summary_json)
            VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(user_id,client_key) DO NOTHING""",
            (uid, str(body.client_key), body.visibility, body.map_name, body.job, body.start_level,
             body.model_dump_json(), json.dumps(summary)))
        conn.commit()
        row = conn.execute(SELECT + " WHERE h.user_id=? AND h.client_key=?", (uid, str(body.client_key))).fetchone()
        return _record(row, uid)
    finally:
        conn.close()


@router.put("/{record_id}")
def update_record(record_id: int, body: HuntInput, request: Request):
    conn = get_connection()
    try:
        uid = _user(conn, request)["id"]
        old = conn.execute("SELECT * FROM hunt_records WHERE id=? AND user_id=?", (record_id, uid)).fetchone()
        if not old:
            raise HTTPException(404, "수정할 기록을 찾을 수 없습니다.")
        if str(body.client_key) != old["client_key"]:
            raise HTTPException(422, "기록 식별자가 일치하지 않습니다.")
        _canonical_items(conn, body)
        summary = calculate(body)
        cur = conn.execute("""UPDATE hunt_records SET visibility=?, map_name=?, job=?, level=?,
            payload_json=?, summary_json=?, version=version+1, updated_at=datetime('now')
            WHERE id=? AND user_id=? AND version=?""",
            (body.visibility, body.map_name, body.job, body.start_level, body.model_dump_json(),
             json.dumps(summary), record_id, uid, body.version))
        if not cur.rowcount:
            raise HTTPException(409, "다른 창에서 수정됐습니다. 기록을 다시 열어 주세요.")
        conn.commit()
        return _record(conn.execute(SELECT + " WHERE h.id=?", (record_id,)).fetchone(), uid)
    finally:
        conn.close()


@router.delete("/{record_id}")
def delete_record(record_id: int, request: Request):
    conn = get_connection()
    try:
        uid = _user(conn, request)["id"]
        cur = conn.execute("DELETE FROM hunt_records WHERE id=? AND user_id=?", (record_id, uid))
        if not cur.rowcount:
            raise HTTPException(404, "삭제할 기록을 찾을 수 없습니다.")
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
