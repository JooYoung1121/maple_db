"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { eventsApi, type ContestResult, type EventSummary } from "@/lib/treeContest";
import { eventTiming, hasResults } from "@/components/GuildSpotlight";
import { ErrorText } from "../tree-contest/Shared";
import { EventsHeader, StatusBadge } from "./EventParts";

function Podium({ event }: { event: EventSummary }) {
  const [results, setResults] = useState<ContestResult[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  async function show() {
    setBusy(true);
    setFailed(false);
    try {
      const data = await eventsApi.of(event.key).overview();
      setResults((data.results ?? []).filter((team) => team.rank <= 3 && team.votes > 0));
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="border-t border-edge px-4 py-2">
      {results === null ? (
        <button className="min-h-11 text-sm font-semibold text-maple" onClick={show} disabled={busy}>
          {busy ? "결과 확인 중…" : failed ? "결과를 불러오지 못했어요 · 다시 시도" : "🏆 상위 3위 보기"}
        </button>
      ) : results.length ? (
        <ol className="divide-y divide-edge/50" aria-label="투표 순위">
          {results.map((team) => (
            <li className="flex items-center gap-2 py-2 text-sm" key={team.team_id}>
              <strong className="shrink-0 text-maple">{team.rank}위</strong>
              <span className="min-w-0 [overflow-wrap:anywhere]">{team.name}</span>
              <span className="ml-auto shrink-0 tabular-nums text-dim">{team.votes}표</span>
            </li>
          ))}
        </ol>
      ) : <p className="py-2 text-sm text-dim">득표한 팀이 없습니다.</p>}
    </div>
  );
}

function EventCard({ e }: { e: EventSummary }) {
  return (
    <article className="pixel-card min-w-0">
      <Link href={e.href} className="p-4 flex flex-col gap-1 hover:text-maple">
        <div className="flex items-center gap-2">
          <span className="text-2xl" aria-hidden="true">{e.emoji}</span>
          <span className="font-pixel font-bold text-ink">{e.title}</span>
          {!hasResults(e) && <StatusBadge status={e.status} />}
        </div>
        {e.summary && <p className="text-sm text-dim">{e.summary}</p>}
        <div className="text-xs text-dim flex flex-wrap gap-x-3">
          <span>{eventTiming(e)}</span>
          {e.first_prize && <span className="text-maple">🏆 {e.first_prize}</span>}
        </div>
      </Link>
      {hasResults(e) && <Podium event={e} />}
    </article>
  );
}

export default function GuildEventsPage() {
  const [events, setEvents] = useState<EventSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    eventsApi.list().then((d) => setEvents(d.events)).catch((e) => setError(String(e.message)));
  }, []);

  const live = (events ?? []).filter((e) => e.status === "published" && !hasResults(e));
  const hall = (events ?? []).filter(hasResults);
  const past = (events ?? []).filter((e) => e.status === "ended" && !hasResults(e));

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
          {hall.length > 0 && (
            <section className="mb-6">
              <h2 className="font-pixel font-bold mb-2">🏆 길드 명예의 전당</h2>
              <p className="mb-3 text-sm text-dim">투표가 끝난 이벤트입니다. 제목을 누르면 전체 결과를 볼 수 있어요.</p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">{hall.map((e) => <EventCard key={e.key} e={e} />)}</div>
            </section>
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
