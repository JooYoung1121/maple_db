#!/usr/bin/env python3
"""2026-12-04 메이플랜드 패치(스킬) 반영 + 스킬 페이지 차수 오류 정리.

출처:
- 메랜 12/4 패치노트: https://maple.land/board/notices/ke61vb8evskxfdi4w0uxwqnf
  · 다크나이트 버서크: 온오프 스킬로 변경. 켜면 스킬 레벨과 관계없이 최대 HP가 전체의 50%로 고정되고,
    레벨별 데미지 증가가 적용된다. 50%를 넘게 회복할 수 없다. (패시브 → 액티브, 아이콘 변경)
  · 드래곤 로어: 잔여 HP가 전체의 50%를 '초과'할 때만 사용 가능 (정확히 50%일 때 사용 불가로 변경)

차수 정리 (스킬 페이지 = skills 테이블, 블로그 파서 출처):
- 블로그 글의 차수 경계에서 직전 차수의 마지막 스킬이 다음 차수로 밀려 들어간 행이 있다
  (예: 애로우 블로우가 2차로 표기). 스킬 시뮬레이터 데이터(skill_sim_data.json, 직업 ID 기준)와
  이름을 대조해 차수를 바로잡는다.
- 파서가 이름 앞부분을 잘라 먹은 행(": 창", "부스터", "마스터리", "버스터", "도끼")의 이름을 복원한다.
  복원 근거: 같은 글 안의 앞뒤 행 순서와 스킬 시뮬레이터의 해당 직업 스킬 목록.

사용:
  python3 scripts/patch_20261204_skills.py          # dry-run
  python3 scripts/patch_20261204_skills.py --apply  # 로컬 DB + skill_sim_data.json 반영
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "maple.db"
SIM_PATH = ROOT / "data" / "skill_sim_data.json"

BERSERK_DESC = (
    "켜고 끄는 스킬입니다. 켜면 스킬 레벨과 관계없이 최대 HP가 전체 HP의 50%로 고정되고, "
    "레벨별 데미지 증가 효과가 적용됩니다. 켜져 있는 동안 HP를 50% 넘게 회복할 수 없습니다. "
    "(2026-12-04 메이플랜드 패치로 패시브에서 변경)"
)
ROAR_DESC = (
    "거대한 용의 포효로 15마리 이하 다수의 적을 공격한다. 발동시 스턴 상태가 된다. "
    "잔여 HP가 전체 HP의 50%를 초과할 때만 사용할 수 있다(정확히 50%일 때는 사용 불가, 2026-12-04 패치)."
)
BERSERK_SIM_TEMPLATE = "켜면 최대 HP 50% 고정, 데미지 #damage%"

# (skills.id, 바른 차수)
BRANCH_FIX = {
    330: "1차", 269: "2차", 338: "2차", 278: "3차", 312: "3차", 347: "3차",  # 전사
    148: "1차", 126: "2차", 154: "2차", 161: "3차",  # 궁수
    64: "1차", 70: "2차", 98: "2차", 77: "3차", 105: "3차",  # 도적
    233: "1차", 182: "2차", 211: "2차", 239: "2차", 189: "3차", 218: "3차", 246: "3차",  # 마법사
    34: "1차", 12: "2차", 42: "2차", 18: "3차", 48: "3차",  # 해적
}
# (skills.id, 잘린 이름, 복원 이름)
NAME_FIX = {
    264: (": 창", "파이널 어택 : 창"),
    265: (": 폴암", "파이널 어택 : 폴암"),
    266: ("부스터", "스피어 부스터"),
    272: ("버스터", "폴암 버스터"),
    332: ("마스터리", "엑스 마스터리"),
    343: ("도끼", "패닉 : 도끼"),
}


def patch_db(conn: sqlite3.Connection) -> list[str]:
    log = []
    for sid, branch in BRANCH_FIX.items():
        row = conn.execute("SELECT skill_name, job_branch FROM skills WHERE id=?", (sid,)).fetchone()
        if row and row[1] != branch:
            conn.execute("UPDATE skills SET job_branch=? WHERE id=?", (branch, sid))
            log.append(f"차수 {sid} {row[0]}: {row[1]} → {branch}")
    for sid, (old, new) in NAME_FIX.items():
        row = conn.execute("SELECT skill_name FROM skills WHERE id=?", (sid,)).fetchone()
        if row and row[0] == old:
            conn.execute("UPDATE skills SET skill_name=? WHERE id=?", (new, sid))
            log.append(f"이름 {sid}: {old!r} → {new}")

    row = conn.execute("SELECT skill_type, description, level_data FROM skills WHERE id=285 AND skill_name='버서크'").fetchone()
    if row and row[1] != BERSERK_DESC:
        levels = json.loads(row[2] or "[]")
        for lv in levels:
            eff = lv.get("effect", "")
            if "데미지" in eff and "최대 HP 50%" not in eff:
                lv["effect"] = "켜면 최대 HP 50% 고정, " + eff[eff.index("데미지"):]
        conn.execute(
            "UPDATE skills SET skill_type='active', description=?, level_data=? WHERE id=285",
            (BERSERK_DESC, json.dumps(levels, ensure_ascii=False)),
        )
        log.append("버서크: passive → active, 설명·레벨 효과 갱신")
    row = conn.execute("SELECT description FROM skills WHERE id=276 AND skill_name='드래곤 로어'").fetchone()
    if row and row[0] != ROAR_DESC:
        conn.execute("UPDATE skills SET description=? WHERE id=276", (ROAR_DESC, ))
        log.append("드래곤 로어: 사용 조건(HP 50% 초과) 갱신")

    for sid, desc, tmpl in ((1320006, BERSERK_DESC, BERSERK_SIM_TEMPLATE), (1311006, ROAR_DESC, None)):
        row = conn.execute("SELECT description, detail_template FROM sim_skills WHERE id=?", (sid,)).fetchone()
        if row and (row[0] != desc or (tmpl and row[1] != tmpl)):
            conn.execute(
                "UPDATE sim_skills SET description=?, detail_template=? WHERE id=?",
                (desc, tmpl or row[1], sid),
            )
            log.append(f"sim_skills {sid} 갱신")
    return log


def patch_sim_json(data: dict) -> list[str]:
    log = []
    for s in data["skills"]:
        if s[0] == 1320006 and (s[3] != BERSERK_DESC or s[4] != BERSERK_SIM_TEMPLATE):
            s[3], s[4] = BERSERK_DESC, BERSERK_SIM_TEMPLATE
            log.append("skill_sim_data 버서크 갱신")
        if s[0] == 1311006 and s[3] != ROAR_DESC:
            s[3] = ROAR_DESC
            log.append("skill_sim_data 드래곤 로어 갱신")
    return log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    conn = sqlite3.connect(DB_PATH)
    sim = json.loads(SIM_PATH.read_text(encoding="utf-8"))
    log = patch_db(conn) + patch_sim_json(sim)
    print("\n".join(log) or "변경 없음")
    if args.apply:
        conn.commit()
        SIM_PATH.write_text(json.dumps(sim, ensure_ascii=False), encoding="utf-8")
        print(f"적용 완료 ({len(log)}건)")
    else:
        conn.rollback()
        print("dry-run — --apply 로 반영")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
