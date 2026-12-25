"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { eventsApi, fmtKst, type EventSummary } from "@/lib/treeContest";

export function hasResults(event: EventSummary) {
  return event.features.vote && event.phase.vote_ended;
}

export function eventTiming(event: EventSummary) {
  if (hasResults(event)) return "투표 마감 · 결과 공개";
  if (event.status === "ended") return "종료";
  if (event.features.vote && event.phase.vote_open) return `투표 마감 ${fmtKst(event.vote_close)}`;
  if (event.features.image && event.phase.submit_open) return `제출 마감 ${fmtKst(event.submit_deadline)}`;
  return "진행 중";
}

export default function GuildSpotlight() {
  const [active, setActive] = useState<EventSummary[]>([]);
  useEffect(() => {
    let cancelled = false;
    eventsApi.list().then(({ events }) => {
      if (!cancelled) setActive(events.filter((e) => e.status === "published" && !hasResults(e)));
    }).catch(() => {});
    return () => { cancelled = true; };
  }, []);
  const event = active.find((e) => e.features.vote && e.phase.vote_open) ?? active[0];
  if (!event) return null;
  return (
    <section className="max-w-3xl mx-auto mt-3" aria-label="진행 중인 길드 이벤트">
      <Link href={event.href} className="pixel-card flex items-center gap-3 px-4 py-3 hover:text-maple">
        <span aria-hidden="true" className="text-3xl">{event.emoji || "🎉"}</span>
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold text-maple">길드 이벤트 · {eventTiming(event)}</p>
          <p className="mt-1 text-sm font-bold [overflow-wrap:anywhere]">{event.title}</p>
        </div>
        <span aria-hidden="true" className="text-maple">→</span>
      </Link>
      {active.length > 1 && <Link className="block py-2 text-right text-sm text-maple" href="/guild/contests">진행 중인 이벤트 {active.length}개 보기 →</Link>}
    </section>
  );
}
