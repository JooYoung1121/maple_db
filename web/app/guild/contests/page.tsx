"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { eventsApi, fmtKst, type EventSummary } from "@/lib/treeContest";
import { ErrorText } from "../tree-contest/Shared";
import { EventsHeader, StatusBadge } from "./EventParts";

function dueText(e: EventSummary): string {
  if (e.status === "ended") return "끝난 이벤트";
  if (e.features.vote && e.phase.vote_ended) return "투표 마감 · 결과 공개";
  if (e.features.vote && e.phase.vote_open) return `투표 ~ ${fmtKst(e.vote_close)}`;
  if (e.features.image && e.phase.submit_open) return `제출 ~ ${fmtKst(e.submit_deadline)}`;
  return "진행 중";
}

function EventCard({ e }: { e: EventSummary }) {
  return (
    <Link href={e.href} className="pixel-card p-4 flex flex-col gap-1 hover:text-maple">
      <div className="flex items-center gap-2">
        <span className="text-2xl" aria-hidden="true">{e.emoji}</span>
        <span className="font-pixel font-bold text-ink">{e.title}</span>
        <StatusBadge status={e.status} />
      </div>
      {e.summary && <p className="text-sm text-dim">{e.summary}</p>}
      <div className="text-xs text-dim flex flex-wrap gap-x-3">
        <span>{dueText(e)}</span>
        {e.first_prize && <span className="text-maple">🏆 {e.first_prize}</span>}
      </div>
    </Link>
  );
}

export default function GuildEventsPage() {
  const [events, setEvents] = useState<EventSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    eventsApi.list().then((d) => setEvents(d.events)).catch((e) => setError(String(e.message)));
  }, []);

  const live = (events ?? []).filter((e) => e.status === "published");
  const past = (events ?? []).filter((e) => e.status === "ended");

  return (
    <div className="max-w-5xl mx-auto">
      <EventsHeader title="🎉 추억길드 이벤트" sub="길드 운영진이 여는 이벤트 — 참가 신청 · 길드원 투표 · 지난 결과" back={false} />
      <ErrorText text={error} />
      {!events && !error && <p className="text-sm text-dim">불러오는 중…</p>}
      {events && (
        <>
          <h2 className="font-pixel font-bold mb-3">진행 중</h2>
          {live.length === 0 ? (
            <p className="pixel-panel p-4 text-sm text-dim mb-6">지금 진행 중인 이벤트가 없어요.</p>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-6">{live.map((e) => <EventCard key={e.key} e={e} />)}</div>
          )}
          {past.length > 0 && (
            <>
              <h2 className="font-pixel font-bold mb-3">지난 이벤트</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-6">{past.map((e) => <EventCard key={e.key} e={e} />)}</div>
            </>
          )}
        </>
      )}
      <p className="text-xs text-dim">
        운영진은 <Link href="/guild/contests/admin" className="underline hover:text-maple">이벤트 관리</Link>에서 새 이벤트를 만들고 발행해요.
      </p>
    </div>
  );
}
