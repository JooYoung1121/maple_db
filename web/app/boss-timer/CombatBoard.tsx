"use client";

// 전투 중에 누르는 화면 — 큰 타일(누르면 바로 시작), 공대 스킬 쿨, 유혹 순번 요약, PIP 창.
import { fmt, timerState, allMembers, orderedMembers, EXP_JOB_SKILLS, DEATH_RETURN_SECONDS, type Expedition, type MemberRef, type RaidTimer, type TimerSection } from "./shared";

/* ── 빠른 타일 — 대기/종료 상태에선 타일 전체가 시작 버튼 ── */
export function QuickTile({ timer, now, hotkey, onStart, onStop, onToggleRepeat }: {
  timer: RaidTimer;
  now: number;
  hotkey?: string;
  onStart: () => void;
  onStop: () => void;
  onToggleRepeat: () => void;
}) {
  const { running, repeatOn, remaining, cycle, expired, urgent, overdue } = timerState(timer, now);
  const active = running && !expired;
  const tone = expired ? "text-mush" : urgent ? "text-maple" : active ? "text-slime" : "text-ink";
  const action = "flex-1 min-h-10 font-pixel text-[12px] text-dim transition-colors";
  return (
    <div className={`pixel-card relative flex flex-col min-w-0 ${expired ? "border-mush" : urgent ? "border-maple" : active ? "border-slime" : ""}`}>
      <button
        type="button"
        onClick={onStart}
        disabled={active}
        aria-label={`${timer.label} 시작`}
        className="flex-1 min-w-0 w-full px-2 pt-2 pb-1.5 text-left enabled:hover:bg-surface2 enabled:cursor-pointer"
      >
        <span className="flex items-start gap-1 min-h-8">
          <span className="text-xs font-semibold leading-4 break-keep">{timer.label}</span>
          {hotkey && <kbd className="hidden sm:inline ml-auto shrink-0 font-mono text-[10px] leading-none text-dim border border-edge px-1 py-0.5 bg-surface2">{hotkey}</kbd>}
        </span>
        <span className={`block font-mono font-bold tabular-nums text-2xl sm:text-3xl leading-tight ${tone} ${expired && overdue < 10 ? "animate-pulse" : ""}`}>
          {fmt(remaining)}
        </span>
      </button>
      <div className="flex border-t-2 border-edge divide-x-2 divide-edge">
        {active ? (
          <>
            <button type="button" onClick={onStart} className={`${action} hover:text-maple`} title="지금부터 다시 카운트">다시</button>
            <button type="button" onClick={onStop} className={`${action} hover:text-mush`}>정지</button>
          </>
        ) : (
          <button type="button" onClick={onStart} className={`${action} text-maple hover:bg-surface2`}>{expired ? "다시 시작" : "시작"}</button>
        )}
        <button
          type="button"
          onClick={onToggleRepeat}
          aria-pressed={repeatOn}
          aria-label={`${timer.label} 반복`}
          title={repeatOn ? "반복 켜짐 — 끝나면 자동으로 다시 카운트합니다" : "반복 꺼짐"}
          className={`w-9 shrink-0 text-[11px] ${repeatOn ? "bg-surface2 text-maple" : "opacity-40 grayscale hover:opacity-100"}`}
        >
          🔁{cycle > 0 && <span className="block font-pixel text-[10px] leading-none">{cycle + 1}</span>}
        </button>
      </div>
      {active && (
        <div className={`absolute top-0 left-0 h-1 ${urgent ? "bg-maple" : "bg-slime"}`} style={{ width: `${Math.max(0, Math.min(1, remaining / timer.duration)) * 100}%` }} />
      )}
    </div>
  );
}

/* ── 쿨타임 버튼 (사망·직업 스킬) — 대기 → 카운트다운 → 준비됨 ── */
export function CooldownButton({ endAt, now, icon, name, idle, ready, clearWhenReady, onStart, onStop }: {
  endAt: number | null;
  now: number;
  icon?: string;
  name: string;
  idle: string; // 대기 중 보조 문구
  ready: string; // 만료 후 보조 문구
  clearWhenReady?: boolean; // 만료 후 누르면 다시 시작하지 않고 대기로 되돌린다 (사망 복귀용)
  onStart: () => void;
  onStop: () => void;
}) {
  const running = endAt !== null && now < endAt;
  const done = endAt !== null && !running;
  return (
    <button
      type="button"
      onClick={() => {
        // 쿨이 남았을 때만 되돌리기 확인 — 전투 중 두 번 눌러 긴 쿨이 날아가는 실수를 막는다
        if (!running) { if (done && clearWhenReady) onStop(); else onStart(); return; }
        if (confirm(`${name} 타이머를 취소할까요?`)) onStop();
      }}
      className={`flex items-center gap-2 min-h-11 px-2.5 py-1.5 border-2 text-left transition-colors ${
        done ? "border-slime text-slime" : running ? "border-mush text-mush" : "border-edge text-ink hover:border-maple hover:text-maple"
      }`}
    >
      {icon && <img src={icon} alt="" className="w-6 h-6 object-contain [image-rendering:pixelated] shrink-0" />}
      <span className="min-w-0">
        <span className="block text-xs font-semibold truncate">{name}</span>
        <span className={`block leading-tight ${running ? "font-mono font-bold tabular-nums text-base" : "text-[11px] text-dim"}`}>
          {running ? fmt((endAt! - now) / 1000) : done ? ready : idle}
        </span>
      </span>
    </button>
  );
}

type MemberTimer = (ref: MemberRef, kind: "death" | "skill", op: "start" | "stop", duration: number) => void;

/* ── 공대 현황 — 유혹 대상 · 공대 스킬 · 사망자 ── */
export function RaidStrip({ exp, now, targetCount, targetLabel, onMemberTimer, onReenter, onOpenExpedition }: {
  exp: Expedition;
  now: number;
  targetCount: number; // 유혹 대상 인원 (혼테일 1 · 카쿰 5)
  targetLabel: string;
  onMemberTimer: MemberTimer;
  onReenter: (memberId: string) => void;
  onOpenExpedition: () => void;
}) {
  const members = allMembers(exp);
  if (members.length === 0) {
    return (
      <button type="button" onClick={onOpenExpedition} className="w-full mb-6 p-3 border-2 border-dashed border-edge text-sm text-dim hover:border-maple hover:text-maple">
        원정대를 등록하면 리저렉션·연막탄·타임리프·인레이지 쿨과 유혹 순번이 여기에 표시됩니다 → 원정대 등록하기
      </button>
    );
  }
  const order = orderedMembers(exp);
  const alive = order.filter((r) => r.member.deathEndAt === null);
  const dead = members.filter((r) => r.member.deathEndAt !== null);
  return (
    <section className="pixel-panel p-3 sm:p-4 mb-6 space-y-4">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5">
        <h2 className="font-pixel text-sm mr-1">🌀 {targetLabel}</h2>
        {alive.length > 0 ? (
          <>
            {alive.slice(0, targetCount).map((r) => (
              <span key={r.member.id} className="px-2 py-1 text-sm font-bold border-2 border-maple text-maple">{order.indexOf(r) + 1}. {r.member.name}</span>
            ))}
            {alive.length > targetCount && (
              <span className="text-xs text-dim">다음 {alive.slice(targetCount, targetCount + 2).map((r) => `${order.indexOf(r) + 1}. ${r.member.name}`).join(" · ")}</span>
            )}
          </>
        ) : (
          <span className="text-xs text-dim">{order.length > 0 ? "순번에 생존자가 없습니다" : "입장 순서가 아직 없습니다"}</span>
        )}
        <button type="button" onClick={onOpenExpedition} className="ml-auto min-h-9 px-2 text-xs text-dim underline hover:text-maple">순번·편성 바꾸기</button>
      </div>

      <div className="grid lg:grid-cols-2 gap-x-4 gap-y-3">
      {Object.entries(EXP_JOB_SKILLS).map(([job, skill]) => {
        const owners = members.filter((r) => r.member.job === job);
        if (owners.length === 0) return null;
        return (
          <div key={job}>
            <h3 className="text-xs text-dim mb-1.5">{skill.label} <span className="font-mono">{fmt(skill.duration)}</span></h3>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {owners.map((r) => (
                <CooldownButton
                  key={r.member.id} endAt={r.member.skillEndAt} now={now} icon={skill.icon} name={r.member.name}
                  idle={`${r.partyNo}파티`} ready="준비됨"
                  onStart={() => onMemberTimer(r, "skill", "start", skill.duration)}
                  onStop={() => onMemberTimer(r, "skill", "stop", 0)}
                />
              ))}
            </div>
          </div>
        );
      })}
      </div>

      <div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-dim" htmlFor="boss-timer-death">🪦 사망 체크</label>
          <select
            id="boss-timer-death"
            value=""
            onChange={(e) => {
              const r = members.find((x) => x.member.id === e.target.value);
              if (r) onMemberTimer(r, "death", "start", DEATH_RETURN_SECONDS);
            }}
            className="pixel-input min-h-9 px-2 text-xs"
          >
            <option value="">사망한 사람 선택…</option>
            {exp.parties.map((p, i) => (
              <optgroup key={p.id} label={`${i + 1}파티`}>
                {p.members.filter((m) => m.deathEndAt === null).map((m) => <option key={m.id} value={m.id}>{m.name} ({m.job})</option>)}
              </optgroup>
            ))}
          </select>
        </div>
        {dead.length > 0 && (
          <ul className="mt-2 grid sm:grid-cols-2 gap-2">
            {dead.map((r) => {
              const left = (r.member.deathEndAt! - now) / 1000;
              return (
                <li key={r.member.id} className={`flex items-center gap-2 border-2 px-2 py-1 ${left > 0 ? "border-mush" : "border-slime"}`}>
                  <span className="text-xs font-semibold truncate">{r.member.name}</span>
                  <span className={`font-mono font-bold tabular-nums text-sm ${left > 0 ? "text-mush" : "text-slime"}`}>{left > 0 ? fmt(left) : "복귀 가능"}</span>
                  <button type="button" onClick={() => onMemberTimer(r, "death", "stop", 0)} className="ml-auto min-h-9 px-2 text-xs text-dim hover:text-maple" title="리저렉션으로 살아남 — 순번 유지">부활</button>
                  <button type="button" onClick={() => onReenter(r.member.id)} className="min-h-9 px-2 text-xs text-dim hover:text-maple" title="마을에서 다시 입장 — 순번이 맨 뒤로 갑니다">재입장</button>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </section>
  );
}

/* ── PIP 미니 뷰 — 진행 중 타이머(임박 순) + 빠른 시작. 인라인 스타일: PIP 창엔 앱 CSS가 없음 ── */
export function PipView({ title, sections, primary, expedition, target, now, roomCode, showSkills, onToggleSkills, onStart }: {
  title: string;
  sections: TimerSection[];
  primary: string[]; // 빠른 시작 버튼을 보여줄 섹션 id
  expedition: Expedition | null;
  target: string | null;
  now: number;
  roomCode: string | null;
  showSkills: boolean;
  onToggleSkills: () => void;
  onStart: (sectionId: string, timer: RaidTimer) => void;
}) {
  const rows = sections.flatMap((s) => s.timers).filter((t) => t.endAt !== null).map((t) => {
    const st = timerState(t, now);
    return { id: t.id, label: `${t.label}${st.repeatOn ? " 🔁" : ""}`, remaining: st.remaining, expired: st.expired, urgent: st.urgent };
  });
  if (expedition && showSkills) {
    for (const { member: m } of allMembers(expedition)) {
      const skill = EXP_JOB_SKILLS[m.job];
      const add = (endAt: number | null, id: string, label: string) => {
        if (endAt === null) return;
        const left = (endAt - now) / 1000;
        rows.push({ id, label, remaining: Math.max(0, left), expired: left <= 0, urgent: left <= 10 });
      };
      add(m.deathEndAt, `${m.id}-d`, `🪦 ${m.name}`);
      if (skill) add(m.skillEndAt, `${m.id}-s`, `${m.name} ${skill.label}`);
    }
  }
  rows.sort((a, b) => Number(b.expired) - Number(a.expired) || a.remaining - b.remaining);
  const quick = sections.filter((s) => primary.includes(s.id)).flatMap((s) => s.timers.map((t) => ({ s, t })));
  const btn = { background: "#2c2218", color: "#f0e6d6", border: "1px solid #4a3a28", padding: "6px 4px", fontSize: 11, cursor: "pointer", fontFamily: "inherit" };
  return (
    <div style={{ padding: "8px 10px", fontSize: 13 }}>
      <div style={{ display: "flex", gap: 8, alignItems: "baseline", marginBottom: 6, paddingBottom: 6, borderBottom: "1px solid #3a352b" }}>
        <span style={{ fontWeight: 700 }}>{title}</span>
        {roomCode && <span style={{ fontSize: 11, color: "#b09c80", letterSpacing: 2 }}>{roomCode}</span>}
        {expedition && (
          <label style={{ marginLeft: "auto", fontSize: 11, color: "#b09c80", cursor: "pointer" }}>
            <input type="checkbox" checked={showSkills} onChange={onToggleSkills} /> 공대 스킬
          </label>
        )}
      </div>
      {target && <div style={{ fontSize: 12, color: "#f8941e", marginBottom: 4 }}>🌀 {target}</div>}
      {rows.length === 0 && <div style={{ color: "#b09c80", fontSize: 12, padding: "8px 0" }}>실행 중인 타이머가 없습니다</div>}
      {rows.map((r) => (
        <div key={r.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "3px 0", gap: 8 }}>
          <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{r.label}</span>
          <span style={{ fontVariantNumeric: "tabular-nums", fontWeight: 700, fontSize: 18, color: r.expired ? "#e2495a" : r.urgent ? "#f8941e" : "#9bd43f" }}>{fmt(r.remaining)}</span>
        </div>
      ))}
      {quick.length > 0 && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 4, marginTop: 8, paddingTop: 8, borderTop: "1px solid #3a352b" }}>
          {quick.map(({ s, t }) => <button key={t.id} type="button" style={btn} onClick={() => onStart(s.id, t)}>{t.label.replace(/\s*\([^)]*\)/g, "")}</button>)}
        </div>
      )}
    </div>
  );
}
