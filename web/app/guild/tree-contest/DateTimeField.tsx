"use client";

import { fmtKst } from "@/lib/treeContest";

/**
 * 관리자용 날짜·시간 고르기 — 저장 형식(2026-12-24T23:00:00, KST)을 몰라도 되도록
 * 달력(날짜) + 시·분 고르기 + 자주 쓰는 버튼 + "언제인지" 미리보기를 보여 준다.
 */
const MINUTES = [0, 10, 15, 20, 30, 40, 45, 50, 59];

const pad = (n: number) => String(n).padStart(2, "0");

function split(value: string) {
  const m = value.match(/^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})/);
  return m ? { date: m[1], hour: Number(m[2]), minute: Number(m[3]) } : { date: "", hour: 23, minute: 59 };
}

/** 59분은 그 분 끝까지(…:59:59) 허용하는 마감으로 저장한다 */
function join(date: string, hour: number, minute: number) {
  return `${date}T${pad(hour)}:${pad(minute)}:${minute === 59 ? "59" : "00"}`;
}

const hourLabel = (h: number) => {
  const ampm = h < 12 ? "오전" : "오후";
  const h12 = h % 12 === 0 ? 12 : h % 12;
  if (h === 0) return "00시 (밤 12시)";
  if (h === 12) return "12시 (낮 12시)";
  return `${pad(h)}시 (${ampm} ${h12}시)`;
};

/** 지금(KST)부터 얼마나 남았는지 */
export function untilText(value: string, now = Date.now()): string {
  const t = Date.parse(`${value}+09:00`);
  if (Number.isNaN(t)) return "";
  const diff = t - now;
  const abs = Math.abs(diff);
  const days = Math.floor(abs / 86400_000);
  const hours = Math.floor((abs % 86400_000) / 3600_000);
  const mins = Math.floor((abs % 3600_000) / 60_000);
  const span = days > 0 ? `${days}일 ${hours}시간` : hours > 0 ? `${hours}시간 ${mins}분` : `${mins}분`;
  return diff >= 0 ? `지금부터 ${span} 뒤` : `${span} 전에 지났어요`;
}

export function DateTimeField({ label, value, onChange, hint }: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  hint?: string;
}) {
  const { date, hour, minute } = split(value);
  const minutes = MINUTES.includes(minute) ? MINUTES : [...MINUTES, minute].sort((a, b) => a - b);
  const set = (d = date, h = hour, m = minute) => d && onChange(join(d, h, m));
  const past = value && Date.parse(`${value}+09:00`) < Date.now();

  return (
    <div className="flex flex-col gap-1.5 pixel-card p-3">
      <span className="text-xs text-dim">{label}</span>
      <div className="flex flex-wrap gap-2">
        <input
          type="date"
          value={date}
          onChange={(e) => set(e.target.value)}
          aria-label={`${label} 날짜`}
          className="pixel-input px-2 py-1.5 text-sm"
        />
        <select
          value={hour}
          onChange={(e) => set(date, Number(e.target.value))}
          aria-label={`${label} 시`}
          className="pixel-input px-2 py-1.5 text-sm"
        >
          {Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{hourLabel(h)}</option>)}
        </select>
        <select
          value={minute}
          onChange={(e) => set(date, hour, Number(e.target.value))}
          aria-label={`${label} 분`}
          className="pixel-input px-2 py-1.5 text-sm"
        >
          {minutes.map((m) => <option key={m} value={m}>{pad(m)}분</option>)}
        </select>
      </div>
      <div className="flex flex-wrap gap-1.5">
        <button type="button" onClick={() => set(date, 23, 59)} className="pixel-btn px-2 py-0.5 text-[11px]">그날 끝까지 (23:59)</button>
        <button type="button" onClick={() => set(date, 0, 0)} className="pixel-btn px-2 py-0.5 text-[11px]">그날 시작 (00:00)</button>
      </div>
      {date ? (
        <p className={`text-xs ${past ? "text-dim" : "text-ink"}`}>
          → <span className="font-semibold">{fmtKst(value)}</span> · {untilText(value)}
        </p>
      ) : (
        <p className="text-xs text-red-500">달력에서 날짜를 골라 주세요.</p>
      )}
      {hint && <p className="text-[11px] text-dim">{hint}</p>}
    </div>
  );
}

type Schedule = { team_deadline?: string; submit_deadline?: string; vote_open?: string; vote_close?: string };

/** 일정 순서가 이상하면 알려 준다(서버도 같은 순서를 확인해 저장을 막는다) */
export function scheduleWarnings(s: Schedule, use: { teams: boolean; vote: boolean } = { teams: true, vote: true }): string[] {
  const t = (v?: string) => (v ? Date.parse(`${v}+09:00`) : NaN);
  const out: string[] = [];
  if (use.teams && t(s.team_deadline) > t(s.submit_deadline)) {
    out.push("팀 신청 마감이 이미지 제출 마감보다 늦어요. 팀 신청은 제출 마감과 같거나 더 일러야 합니다.");
  }
  if (use.vote && t(s.vote_open) >= t(s.vote_close)) {
    out.push("투표 시작이 투표 마감보다 늦거나 같아요.");
  }
  if (use.teams && use.vote && t(s.submit_deadline) > t(s.vote_open)) {
    out.push("투표가 이미지 제출 마감보다 먼저 시작돼요. 다른 팀 작품을 보고 낼 수 있어서 저장되지 않습니다.");
  }
  return out;
}

export function ScheduleWarnings({ items }: { items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div className="pixel-card p-3 text-xs text-red-500 space-y-1">
      {items.map((w) => <p key={w}>⚠️ {w}</p>)}
    </div>
  );
}
