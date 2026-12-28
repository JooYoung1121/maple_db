"use client";

import Link from "next/link";
import { fmtKst, STATUS_LABEL, type ContestSettings, type EventSummary } from "@/lib/treeContest";

/** 이벤트 목록 · 상세 · 관리 공통 머리말 */
export function EventsHeader({ title, sub, back = true }: { title: string; sub?: string; back?: boolean }) {
  return (
    <div className="mb-5">
      {back && (
        <Link href="/guild/contests" className="text-xs text-dim hover:text-maple">← 길드 이벤트 목록</Link>
      )}
      <h1 className="text-2xl font-bold font-pixel mt-1">{title}</h1>
      {sub && <p className="text-sm text-dim mt-1">{sub}</p>}
    </div>
  );
}

export function StatusBadge({ status }: { status: EventSummary["status"] }) {
  const cls = status === "published" ? "text-maple" : "text-dim";
  return <span className={`pixel-badge px-1.5 text-[10px] ${cls}`}>{STATUS_LABEL[status]}</span>;
}

/** 켜진 기능에 맞춰 일정 칸만 보여 준다. */
export function EventSchedule({ settings }: { settings: ContestSettings }) {
  const f = settings.features ?? { teams: true, image: true, vote: true, fee: false };
  const cells: { label: string; value: string; accent?: boolean }[] = [];
  if (f.teams) cells.push({ label: "팀 신청", value: `~ ${fmtKst(settings.team_deadline)}` });
  if (f.image) cells.push({ label: "이미지 제출", value: `~ ${fmtKst(settings.submit_deadline)}` });
  if (f.vote) cells.push({ label: "투표", value: `${fmtKst(settings.vote_open)} ~ ${fmtKst(settings.vote_close)}` });
  if (settings.first_prize) cells.push({ label: "1등 상품", value: settings.first_prize, accent: true });
  if (cells.length === 0) return null;
  return (
    <div className="pixel-panel p-4 mb-4 grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
      {cells.map((c) => (
        <div key={c.label}>
          <div className="text-xs text-dim">{c.label}</div>
          <div className={`font-semibold ${c.accent ? "text-maple" : "text-ink"}`}>{c.value}</div>
        </div>
      ))}
    </div>
  );
}

/** 관리자가 적은 규칙(한 줄에 하나) + 켜진 기능에서 나오는 기본 규칙 */
export function EventRules({ settings }: { settings: ContestSettings }) {
  const f = settings.features ?? { teams: true, image: true, vote: true, fee: false };
  const custom = (settings.rules ?? "").split("\n").map((l) => l.trim()).filter(Boolean);
  const auto: string[] = [];
  if (f.teams) auto.push(`팀은 ${settings.team_min}명 이상이고, 팀 신청은 ${fmtKst(settings.team_deadline)}까지입니다.`);
  if (f.fee && settings.fee_note) auto.push(settings.fee_note);
  if (f.image) auto.push(`팀장이 ${fmtKst(settings.submit_deadline)}까지 이미지 1장을 올립니다. 올린 뒤에는 바꿀 수 없어요.${f.vote ? " 다른 팀 이미지는 투표가 시작되면 공개돼요." : ""}`);
  if (f.vote) auto.push("투표는 디스코드 로그인한 길드원 1인 1회이고, 자기 팀에는 투표할 수 없습니다. 득표수는 투표가 끝난 뒤 공개하고, 투표 중에는 운영진만 볼 수 있습니다.");
  const all = [...custom, ...auto];
  if (all.length === 0) return null;
  return (
    <details className="pixel-panel p-4 mb-4 text-sm" open={custom.length > 0}>
      <summary className="cursor-pointer font-pixel font-bold">📜 이벤트 규칙</summary>
      <ol className="list-decimal pl-5 mt-3 space-y-1 text-ink">
        {all.map((r, i) => <li key={i}>{r}</li>)}
      </ol>
    </details>
  );
}
