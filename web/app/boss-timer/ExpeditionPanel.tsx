"use client";

// 원정대 관리 — 명단 등록, 파티 편성, 입장 순서(유혹 순번), 멤버별 사망·스킬 쿨.
import { useEffect, useState } from "react";
import { CooldownButton } from "./CombatBoard";
import { allMembers, DEATH_RETURN_SECONDS, EXP_JOBS, EXP_JOB_SKILLS, fmtHMS, MAX_MEMBERS, MAX_PARTIES, orderedMembers, parseRoster, type Expedition, type ExpMember, type ExpParty, type MemberRef } from "./shared";

export interface ExpeditionActions {
  raid: (op: "start" | "stop") => void;
  preset: () => void;
  roster: (parties: ExpParty[], order: string[]) => void;
  partyAdd: () => void;
  partyRemove: (partyId: string) => void;
  memberAdd: (partyId: string) => void;
  memberEdit: (partyId: string, memberId: string, patch: { name?: string; job?: string }) => void;
  memberMove: (toPartyId: string, memberId: string) => void;
  memberRemove: (partyId: string, memberId: string) => void;
  memberTimer: (ref: MemberRef, kind: "death" | "skill", op: "start" | "stop", duration: number) => void;
  order: (op: "add" | "remove" | "move" | "fill" | "clear" | "reenter", memberId?: string, index?: number) => void;
}

const subBtn = "min-h-9 px-3 text-xs border-2 border-edge text-dim hover:text-maple hover:border-maple transition-colors disabled:opacity-30 disabled:pointer-events-none";

function NameInput({ value, onCommit }: { value: string; onCommit: (name: string) => void }) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  const commit = () => {
    const name = draft.trim().slice(0, 12);
    if (!name || name === value) setDraft(value);
    else onCommit(name);
  };
  return (
    <input
      type="text" value={draft} maxLength={12} aria-label="닉네임"
      onChange={(e) => setDraft(e.target.value)} onFocus={(e) => e.target.select()} onBlur={commit}
      onKeyDown={(e) => { if (e.key === "Enter" && !e.nativeEvent.isComposing) (e.target as HTMLInputElement).blur(); }}
      className="pixel-input min-h-9 px-2 text-xs font-bold flex-1 min-w-0"
    />
  );
}

/* ── 명단 붙여넣기 ── */
function RosterForm({ hasMembers, onSubmit, onClose }: { hasMembers: boolean; onSubmit: ExpeditionActions["roster"]; onClose: () => void }) {
  const [text, setText] = useState("");
  const [asOrder, setAsOrder] = useState(true);
  const { parties, overflow } = parseRoster(text);
  const count = parties.reduce((n, p) => n + p.members.length, 0);
  return (
    <div className="pixel-card p-3 mb-4">
      <label htmlFor="roster-text" className="block text-sm font-semibold mb-1">명단 붙여넣기</label>
      <p className="text-xs text-dim mb-2">한 줄에 한 명씩 &ldquo;직업 닉네임&rdquo;으로 적습니다. 빈 줄에서 파티가 나뉘고, 6명이 차면 다음 파티로 넘어갑니다.</p>
      <textarea
        id="roster-text" value={text} onChange={(e) => setText(e.target.value)} rows={8}
        placeholder={"닼나 홍길동\n비숍 숍숍이\n섀도어 연막왕\n\n닼나 둘째파티\n비숍 …"}
        className="pixel-input w-full p-2 text-sm"
      />
      {count > 0 && (
        <div className="mt-2 text-xs space-y-0.5">
          {parties.map((p, i) => <p key={p.id}><b>{i + 1}파티</b> <span className="text-dim">{p.members.map((m) => `${m.name}(${m.job})`).join(", ")}</span></p>)}
          {overflow > 0 && <p className="text-mush">최대 {MAX_PARTIES * MAX_MEMBERS}명까지라 {overflow}명이 빠집니다.</p>}
        </div>
      )}
      <label className="flex items-center gap-2 mt-2 min-h-9 text-xs">
        <input type="checkbox" checked={asOrder} onChange={(e) => setAsOrder(e.target.checked)} /> 적은 순서를 입장 순서(유혹 순번)로 쓰기
      </label>
      <div className="flex gap-2 mt-1">
        <button
          type="button" disabled={count === 0} className="pixel-btn min-h-9 px-3 text-xs disabled:opacity-50"
          onClick={() => {
            if (hasMembers && !confirm(`현재 편성을 지우고 ${count}명으로 바꿀까요?`)) return;
            onSubmit(parties, asOrder ? parties.flatMap((p) => p.members.map((m) => m.id)) : []);
            onClose();
          }}
        >
          {count > 0 ? `${count}명 등록` : "등록"}
        </button>
        <button type="button" onClick={onClose} className={subBtn}>취소</button>
      </div>
    </div>
  );
}

/* ── 입장 순서 ── */
function EntryOrder({ exp, hint, onOrder }: { exp: Expedition; hint: string; onOrder: ExpeditionActions["order"] }) {
  const ordered = orderedMembers(exp);
  const rest = allMembers(exp).filter((r) => !exp.order.includes(r.member.id));
  const firstAlive = ordered.find((r) => r.member.deathEndAt === null)?.member.id;
  return (
    <section className="pixel-card p-3 mb-4">
      <div className="flex flex-wrap items-center gap-2 mb-1">
        <h3 className="font-pixel text-sm mr-auto">🌀 입장 순서 (유혹 순번)</h3>
        <button type="button" disabled={rest.length === 0} onClick={() => onOrder("fill")} className={subBtn}>파티 순서대로 채우기</button>
        <button type="button" disabled={ordered.length === 0} onClick={() => { if (confirm("입장 순서를 모두 지울까요?")) onOrder("clear"); }} className={subBtn}>초기화</button>
      </div>
      <p className="text-xs text-dim mb-3">{hint}</p>
      {rest.length > 0 && (
        <div className="mb-3">
          <p className="text-xs mb-1.5">입장하는 차례대로 누르세요. 다음은 <b className="text-maple">{ordered.length + 1}번</b>입니다.</p>
          <div className="flex flex-wrap gap-1.5">
            {rest.map((r) => (
              <button key={r.member.id} type="button" onClick={() => onOrder("add", r.member.id)} className="min-h-10 px-2.5 text-xs border-2 border-edge hover:border-maple hover:text-maple">
                <b>{r.member.name}</b> <span className="text-dim">{r.partyNo}파티</span>
              </button>
            ))}
          </div>
        </div>
      )}
      {ordered.length > 0 && (
        <ol className="grid sm:grid-cols-2 lg:grid-cols-3 gap-1.5">
          {ordered.map((r, i) => {
            const dead = r.member.deathEndAt !== null;
            return (
              <li key={r.member.id} className={`flex items-center border-2 pl-2 ${r.member.id === firstAlive ? "border-maple" : "border-edge"}`}>
                <span className="w-6 shrink-0 font-mono font-bold text-sm text-maple">{i + 1}</span>
                <span className={`text-xs font-semibold truncate mr-auto ${dead ? "line-through text-dim" : ""}`}>{r.member.name}</span>
                {dead && <button type="button" onClick={() => onOrder("reenter", r.member.id)} className="min-h-10 px-1.5 text-[11px] text-slime underline" title="순번이 맨 뒤로 갑니다">재입장</button>}
                <button type="button" disabled={i === 0} aria-label={`${r.member.name} 앞으로`} onClick={() => onOrder("move", r.member.id, i - 1)} className="w-9 min-h-10 text-dim hover:text-maple disabled:opacity-20">▲</button>
                <button type="button" disabled={i === ordered.length - 1} aria-label={`${r.member.name} 뒤로`} onClick={() => onOrder("move", r.member.id, i + 1)} className="w-9 min-h-10 text-dim hover:text-maple disabled:opacity-20">▼</button>
                <button type="button" aria-label={`${r.member.name} 순번 빼기`} onClick={() => onOrder("remove", r.member.id)} className="w-9 min-h-10 text-dim hover:text-mush">✕</button>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}

/* ── 파티원 한 명 — 직업을 누르면 전체 직업이 펼쳐져 한 번에 고른다 ── */
function MemberRow({ refInfo, exp, now, orderNo, editing, onEdit, actions }: {
  refInfo: MemberRef;
  exp: Expedition;
  now: number;
  orderNo: number; // 0 = 순번 없음
  editing: boolean;
  onEdit: (open: boolean) => void;
  actions: ExpeditionActions;
}) {
  const { party, member } = refInfo;
  const skill = EXP_JOB_SKILLS[member.job];
  const chip = (on: boolean) => `min-h-9 px-2 text-xs border-2 ${on ? "border-maple text-maple font-bold" : "border-edge text-dim hover:border-maple hover:text-maple"} disabled:opacity-30`;
  return (
    <div className="border border-edge/70 p-1.5 space-y-1.5 bg-surface2/50">
      <div className="flex items-center gap-1.5">
        <span className="w-5 shrink-0 text-center font-mono text-xs font-bold text-maple" title="입장 순서">{orderNo || "-"}</span>
        <button type="button" aria-expanded={editing} onClick={() => onEdit(!editing)} className={`${chip(editing)} w-[88px] shrink-0 truncate`}>{member.job} ▾</button>
        <NameInput value={member.name} onCommit={(name) => actions.memberEdit(party.id, member.id, { name })} />
      </div>
      {editing && (
        <div className="space-y-2 py-1">
          <div className="grid grid-cols-3 gap-1">
            {EXP_JOBS.map((j) => (
              <button key={j} type="button" className={chip(j === member.job)} onClick={() => { if (j !== member.job) actions.memberEdit(party.id, member.id, { job: j }); onEdit(false); }}>{j}</button>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-1">
            {exp.parties.map((p, i) => (
              <button key={p.id} type="button" disabled={p.id !== party.id && p.members.length >= MAX_MEMBERS} className={chip(p.id === party.id)}
                onClick={() => { if (p.id !== party.id) actions.memberMove(p.id, member.id); onEdit(false); }}>{i + 1}파티</button>
            ))}
            <button type="button" className="ml-auto min-h-9 px-2 text-xs text-mush underline" onClick={() => actions.memberRemove(party.id, member.id)}>제외</button>
          </div>
        </div>
      )}
      <div className="grid grid-cols-2 gap-1.5">
        <CooldownButton
          endAt={member.deathEndAt} now={now} name="🪦 사망" idle={`복귀 ${DEATH_RETURN_SECONDS / 60}분`} ready="복귀 가능" clearWhenReady
          onStart={() => actions.memberTimer(refInfo, "death", "start", DEATH_RETURN_SECONDS)}
          onStop={() => actions.memberTimer(refInfo, "death", "stop", 0)}
        />
        {skill && (
          <CooldownButton
            endAt={member.skillEndAt} now={now} icon={skill.icon} name={skill.label} idle={`쿨 ${skill.duration / 60}분`} ready="준비됨"
            onStart={() => actions.memberTimer(refInfo, "skill", "start", skill.duration)}
            onStop={() => actions.memberTimer(refInfo, "skill", "stop", 0)}
          />
        )}
      </div>
    </div>
  );
}

/* ── 레이드 경과 ── */
export function RaidClock({ startedAt, now, onRaid }: { startedAt: number | null; now: number; onRaid: ExpeditionActions["raid"] }) {
  if (startedAt === null) return <button type="button" onClick={() => onRaid("start")} className="pixel-btn min-h-9 px-3 text-xs">▶ 입장 (경과 기록)</button>;
  return (
    <div className="flex items-center gap-2">
      <span className="text-[11px] text-dim">입장 {new Date(startedAt).toLocaleTimeString("ko-KR", { hour12: false, hour: "2-digit", minute: "2-digit" })}</span>
      <span className="font-mono font-bold tabular-nums text-xl text-slime">{fmtHMS((now - startedAt) / 1000)}</span>
      <button type="button" onClick={() => { if (confirm("레이드 경과 시간을 초기화할까요?")) onRaid("stop"); }} className={subBtn}>초기화</button>
    </div>
  );
}

export default function ExpeditionPanel({ exp, now, orderHint, actions }: { exp: Expedition; now: number; orderHint: string; actions: ExpeditionActions }) {
  const [rosterOpen, setRosterOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const hasMembers = allMembers(exp).length > 0;
  return (
    <div className="mb-8">
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <button type="button" onClick={() => setRosterOpen((v) => !v)} aria-expanded={rosterOpen} className={hasMembers ? subBtn : "pixel-btn min-h-9 px-3 text-xs"}>📋 명단 붙여넣기</button>
        <button type="button" onClick={actions.preset} className={subBtn} title="파티마다 닼나 + 비숍 + 격수 4인">기본 3파티 만들기</button>
      </div>
      {rosterOpen && <RosterForm hasMembers={hasMembers} onSubmit={actions.roster} onClose={() => setRosterOpen(false)} />}
      {hasMembers && <EntryOrder exp={exp} hint={orderHint} onOrder={actions.order} />}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 items-start">
        {exp.parties.map((party, pi) => (
          <section key={party.id} className="pixel-card p-2.5">
            <div className="flex items-center justify-between mb-2">
              <h3 className="font-pixel text-xs">{pi + 1}파티 <span className="text-dim">{party.members.length}/{MAX_MEMBERS}</span></h3>
              <button type="button" className="min-h-8 px-1 text-[11px] text-dim hover:text-mush"
                onClick={() => { if (party.members.length === 0 || confirm(`${pi + 1}파티를 삭제할까요?`)) actions.partyRemove(party.id); }}>파티 삭제</button>
            </div>
            <div className="space-y-2">
              {party.members.map((member: ExpMember) => (
                <MemberRow
                  key={member.id} refInfo={{ party, partyNo: pi + 1, member }} exp={exp} now={now}
                  orderNo={exp.order.indexOf(member.id) + 1} editing={editingId === member.id}
                  onEdit={(open) => setEditingId(open ? member.id : null)} actions={actions}
                />
              ))}
              {party.members.length < MAX_MEMBERS && (
                <button type="button" onClick={() => actions.memberAdd(party.id)} className="w-full min-h-10 border border-dashed border-edge text-xs text-dim hover:border-maple hover:text-maple">+ 파티원</button>
              )}
            </div>
          </section>
        ))}
        {exp.parties.length < MAX_PARTIES && (
          <button type="button" onClick={actions.partyAdd} className="min-h-[88px] border-2 border-dashed border-edge text-sm text-dim hover:border-maple hover:text-maple">+ 파티 추가</button>
        )}
      </div>
    </div>
  );
}
