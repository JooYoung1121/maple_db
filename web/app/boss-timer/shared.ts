// 보스 타이머 공용 타입·상수·계산 — page / CombatBoard / ExpeditionPanel / TimerAlerts 가 함께 쓴다.

export interface RaidTimer {
  id: string;
  label: string;
  duration: number; // 초
  endAt: number | null; // 실행 중이면 종료 시각(ms), 아니면 null. 공유 방에선 서버 시계 기준
  removable: boolean;
  repeat?: boolean; // 만료 시 자동 재시작(주기 패턴용). 구버전 저장분엔 없음(=꺼짐)
}

export interface TimerSection {
  id: string;
  title: string;
  icon: string;
  desc: string;
  timers: RaidTimer[];
}

/* ── 원정대 ── */
export interface ExpMember {
  id: string;
  name: string;
  job: string;
  deathEndAt: number | null; // 사망 복귀 타이머 종료 시각(ms) — 방 모드에선 서버 시계 기준
  skillEndAt: number | null; // 직업 스킬 쿨 종료 시각(ms)
}
export interface ExpParty {
  id: string;
  members: ExpMember[];
}
export interface Expedition {
  startedAt: number | null; // 레이드 입장 시각(ms)
  parties: ExpParty[];
  order: string[]; // 입장 순서(유혹 순번) — 파티원 id, 앞이 1번
}

export const EMPTY_EXPEDITION: Expedition = { startedAt: null, parties: [], order: [] };
export const DEATH_RETURN_SECONDS = 900; // 사망 후 마을 복귀 15분 (실측 약 14분 + 여유 — 혼테일 프리셋과 동일)
export const MAX_PARTIES = 6;
export const MAX_MEMBERS = 6;
export const EXP_JOBS = [
  "비숍", "히어로", "팔라딘", "다크나이트", "불독", "썬콜",
  "보우마스터", "신궁", "나이트로드", "섀도어", "바이퍼", "캡틴", "아란", "배틀메이지", "기타",
];

/* 멤버별 쿨타임 버튼이 붙는 직업 스킬 — 쿨 근거는 보스 프리셋과 동일 (리저 30분 · 인레이지 8분 · 타임리프 20분 · 연막탄 10분)
 * 아이콘: web/public/skill-icons (sim_skills.icon_path와 동일 에셋, 원본 스킬 ID) */
export const EXP_JOB_SKILLS: Record<string, { label: string; duration: number; icon: string }> = {
  비숍: { label: "리저렉션", duration: 1800, icon: "/skill-icons/2321006.png" },
  섀도어: { label: "연막탄", duration: 600, icon: "/skill-icons/4221006.png" },
  바이퍼: { label: "타임리프", duration: 1200, icon: "/skill-icons/5121010.png" },
  히어로: { label: "인레이지", duration: 480, icon: "/skill-icons/1121010.png" },
};

export const newId = (prefix: string) => `${prefix}${Math.random().toString(36).slice(2, 8)}`;

export function newMember(name: string, job: string): ExpMember {
  return { id: newId("m"), name, job, deathEndAt: null, skillEndAt: null };
}

/* 기본 3파티 편성 — 통상 구성: 파티마다 닼나(하이퍼바디) + 비숍 + 격수 4인 (백엔드 exp_preset과 동일 구성) */
export function defaultExpParties(): ExpParty[] {
  return [1, 2, 3].map((p) => ({
    id: newId("p"),
    members: [
      newMember(`닼나 ${p}`, "다크나이트"),
      newMember(`비숍 ${p}`, "비숍"),
      ...[1, 2, 3, 4].map((n) => newMember(`격수 ${p}-${n}`, "기타")),
    ],
  }));
}

/* 저장분·구 방 응답 방어 — order가 없거나 사라진 파티원을 가리키면 정리한다 */
export function normalizeExpedition(raw: Partial<Expedition> | null | undefined): Expedition {
  if (!raw || !Array.isArray(raw.parties)) return EMPTY_EXPEDITION;
  const ids = new Set(raw.parties.flatMap((p) => p.members.map((m) => m.id)));
  const order = Array.isArray(raw.order) ? raw.order.filter((id, i, all) => ids.has(id) && all.indexOf(id) === i) : [];
  return { startedAt: raw.startedAt ?? null, parties: raw.parties, order };
}

export interface MemberRef {
  party: ExpParty;
  partyNo: number;
  member: ExpMember;
}
export function allMembers(exp: Expedition): MemberRef[] {
  return exp.parties.flatMap((party, i) => party.members.map((member) => ({ party, partyNo: i + 1, member })));
}
/** 입장 순서대로 정렬된 파티원 (순번이 없는 사람은 빠진다) */
export function orderedMembers(exp: Expedition): MemberRef[] {
  const byId = new Map(allMembers(exp).map((r) => [r.member.id, r]));
  return exp.order.map((id) => byId.get(id)).filter((r): r is MemberRef => !!r);
}

/* ── 명단 붙여넣기 해석 ── */
const JOB_ALIASES: Record<string, string> = {
  숍: "비숍", 힐러: "비숍", 히로: "히어로", 히: "히어로", 팔라: "팔라딘", 팔: "팔라딘",
  닼나: "다크나이트", 다크: "다크나이트", 닥나: "다크나이트", 불: "불독", 썬: "썬콜",
  보마: "보우마스터", 신: "신궁", 나로: "나이트로드", 섀: "섀도어", 섀도: "섀도어", 쉐도어: "섀도어", 새도어: "섀도어",
  바: "바이퍼", 캡: "캡틴", 배메: "배틀메이지",
};
function jobOf(word: string): string | null {
  return EXP_JOBS.includes(word) ? word : JOB_ALIASES[word] ?? null;
}

/**
 * 한 줄에 한 명("비숍 닉네임" 또는 "닉네임 비숍"). 빈 줄이나 "2파티" 같은 줄에서 파티를 나누고,
 * 한 파티가 6명을 넘으면 다음 파티로 넘긴다. 직업이 없으면 "기타".
 */
export function parseRoster(text: string): { parties: ExpParty[]; overflow: number } {
  const groups: ExpMember[][] = [[]];
  let overflow = 0;
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || /^\[?\s*\d\s*(파티|파|팟)\s*\]?:?$/.test(line)) {
      if (groups[groups.length - 1].length > 0) groups.push([]);
      continue;
    }
    // "1. ", "2) ", "- " 같은 목록 기호 제거
    const words = line.replace(/^(?:\d{1,2}\s*[.):]|[-•*])\s*/, "").split(/[\s,/|:]+/).filter(Boolean);
    if (words.length === 0) continue;
    let job = "기타";
    let nameWords = words;
    if (words.length > 1) {
      const first = jobOf(words[0]);
      const last = jobOf(words[words.length - 1]);
      if (first) { job = first; nameWords = words.slice(1); }
      else if (last) { job = last; nameWords = words.slice(0, -1); }
    } else {
      job = jobOf(words[0]) ?? "기타"; // 직업만 적은 줄은 직업명을 이름으로도 쓴다
    }
    if (groups[groups.length - 1].length >= MAX_MEMBERS) groups.push([]);
    if (groups.length > MAX_PARTIES) { overflow++; continue; }
    groups[groups.length - 1].push(newMember(nameWords.join(" ").slice(0, 12), job));
  }
  const parties = groups.slice(0, MAX_PARTIES).filter((g) => g.length > 0).map((members) => ({ id: newId("p"), members }));
  return { parties, overflow };
}

/* ── 시간 ── */
export function fmt(sec: number): string {
  const s = Math.max(0, Math.ceil(sec));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}
export function fmtHMS(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60].map((n) => String(n).padStart(2, "0")).join(":");
}
export function parseDuration(text: string): number | null {
  const t = text.trim();
  if (/^\d+$/.test(t)) return parseInt(t, 10); // 초 단위
  const m = t.match(/^(\d+):([0-5]?\d)$/);
  return m ? parseInt(m[1], 10) * 60 + parseInt(m[2], 10) : null;
}

/* 타이머 표시 상태 — 반복 타이머는 만료 후에도 다음 주기를 계속 카운트다운 */
export function timerState(timer: RaidTimer, now: number) {
  const running = timer.endAt !== null;
  const repeatOn = !!timer.repeat;
  const raw = running ? (timer.endAt! - now) / 1000 : timer.duration;
  let remaining = raw;
  let cycle = 0; // 0 = 첫 실행, 1부터 반복 회차
  if (running && raw <= 0 && repeatOn && timer.duration > 0) {
    const over = -raw;
    cycle = Math.floor(over / timer.duration) + 1;
    remaining = timer.duration - (over % timer.duration);
  }
  const expired = running && !repeatOn && raw <= 0;
  const urgent = running && !expired && remaining <= Math.min(10, timer.duration * 0.2);
  return { running, repeatOn, remaining: Math.max(0, remaining), cycle, expired, urgent, overdue: expired ? -raw : 0 };
}
