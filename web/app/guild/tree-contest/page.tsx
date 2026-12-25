"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { contestApi, fmtKst, type ContestOverview, type ContestTeam } from "@/lib/treeContest";
import { AuthGate, ContestHeader, ErrorText, GuideHint, NoticeBox, RulesBox, ScheduleBox } from "./Shared";

export default function TreeContestVotePage() {
  const [data, setData] = useState<ContestOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [zoom, setZoom] = useState<ContestTeam | null>(null);

  const load = useCallback(() => {
    contestApi.overview().then(setData).catch((e) => setError(String(e.message)));
  }, []);
  useEffect(() => { load(); }, [load]);

  const me = data?.me ?? null;
  const canSee = !!me?.logged_in && !!me.guild_member;
  const myTeamId = me?.team?.id ?? null;
  const votedId = me?.voted_team_id ?? null;

  const vote = async (team: ContestTeam) => {
    if (!window.confirm(`'${team.name}' 팀에 투표할까요?\n투표는 1인 1회이고, 바꿀 수 없습니다.`)) return;
    setBusy(true);
    setError(null);
    try {
      await contestApi.vote(team.id);
      load();
    } catch (e) {
      load(); // 마감됐거나 이미 투표했을 수 있어 화면도 최신으로
      setError(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  };

  if (!data) {
    return (
      <div className="max-w-5xl mx-auto">
        <ContestHeader active="vote" />
        {error ? <ErrorText text={error} /> : <p className="text-sm text-dim">불러오는 중…</p>}
      </div>
    );
  }

  const { phase, settings, teams, results } = data;
  const votedTeam = teams.find((t) => t.id === votedId);

  return (
    <div className="max-w-5xl mx-auto">
      <ContestHeader active="vote" />
      <GuideHint />
      <NoticeBox settings={settings} photos={data.notice_photos} photoUrl={contestApi.photoUrl} />
      <ScheduleBox settings={settings} />
      <RulesBox settings={settings} />
      <AuthGate me={me} next="/guild/tree-contest" />

      {canSee && !me?.team && phase.submit_open && !me?.organizer && (
        <div className="pixel-panel p-4 mb-4 flex items-center justify-between gap-3 flex-wrap">
          <p className="text-sm text-dim">팀을 만들거나 초대 코드로 팀에 들어가려면 참가자 공간으로 가세요.</p>
          <Link href="/guild/tree-contest/team" className="pixel-btn px-4 py-2 text-sm">🎄 참가 신청</Link>
        </div>
      )}

      {/* 투표 상태 */}
      <div className="pixel-panel p-4 mb-4 text-sm flex flex-wrap items-center gap-x-4 gap-y-1">
        <span className="font-pixel font-bold">
          {phase.vote_ended ? "🏁 투표 마감" : phase.vote_open ? "🗳️ 투표 진행 중" : `⏳ 투표는 ${fmtKst(settings.vote_open)}부터`}
        </span>
        <span className="text-dim">지금까지 {data.total_votes}표</span>
        {votedTeam && (
          <span className="text-maple">✅ 투표 완료 — 내 선택: {votedTeam.name} <span className="text-dim">(나에게만 보입니다)</span></span>
        )}
        {votedId !== null && !votedTeam && <span className="text-maple">✅ 투표 완료</span>}
      </div>
      <ErrorText text={error} />

      {/* 결과 */}
      {results && (
        <div className="pixel-panel p-4 mb-4">
          <h2 className="font-pixel font-bold mb-3">🏆 결과</h2>
          {results.length === 0 ? (
            <p className="text-sm text-dim">제출된 트리가 없습니다.</p>
          ) : (
            <ol className="space-y-2">
              {results.map((r) => (
                <li key={r.team_id} className="flex items-center gap-3 text-sm">
                  <span className="font-pixel w-10 shrink-0">{r.rank === 1 ? "🥇" : r.rank === 2 ? "🥈" : r.rank === 3 ? "🥉" : `${r.rank}위`}</span>
                  <span className="text-ink font-semibold min-w-0 [overflow-wrap:anywhere]">{r.name}</span>
                  <span className="text-dim truncate">{r.members.join(", ")}</span>
                  <span className="ml-auto font-pixel text-maple shrink-0">{r.votes}표</span>
                </li>
              ))}
            </ol>
          )}
          <p className="text-xs text-dim mt-3">동점이면 같은 순위로 표시합니다. 상품 지급은 운영진이 확인한 뒤 진행합니다.</p>
        </div>
      )}

      {/* 출품작 */}
      <h2 className="font-pixel font-bold mb-3">🎄 출품작 {teams.length}팀</h2>
      {teams.length === 0 ? (
        <p className="text-sm text-dim pixel-panel p-4">아직 트리 이미지를 낸 팀이 없습니다.</p>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {teams.map((t) => {
            const own = t.id === myTeamId;
            return (
              <div key={t.id} className="pixel-card overflow-hidden flex flex-col">
                {canSee && !own && phase.images_open === false ? (
                  <div className="bg-surface aspect-[4/3] flex items-center justify-center text-xs text-dim p-4 text-center">
                    🔒 제출 완료<br />{fmtKst(settings.vote_open)} 투표가 시작되면 공개돼요
                  </div>
                ) : canSee ? (
                  <button type="button" onClick={() => setZoom(t)} className="block bg-surface aspect-[4/3] overflow-hidden">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={contestApi.imageUrl(t.id, t.image_at)} alt={`${t.name} 팀 트리`} className="w-full h-full object-contain" loading="lazy" />
                  </button>
                ) : (
                  <div className="bg-surface aspect-[4/3] flex items-center justify-center text-xs text-dim p-4 text-center">
                    길드원 로그인 후 볼 수 있어요
                  </div>
                )}
                <div className="p-3 flex-1 flex flex-col gap-1">
                  <div className="font-semibold text-ink [overflow-wrap:anywhere]">{t.name}{own && <span className="pixel-badge ml-2 px-1.5 text-[10px]">우리 팀</span>}</div>
                  <div className="text-xs text-dim">{t.members.join(", ")}</div>
                  {canSee && phase.vote_open && votedId === null && (
                    <button
                      onClick={() => vote(t)}
                      disabled={busy || own}
                      className="pixel-btn px-3 py-1.5 text-sm mt-2 disabled:opacity-50"
                    >
                      {own ? "자기 팀에는 투표할 수 없어요" : "이 트리에 투표"}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {zoom && (
        <div
          className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4"
          onClick={() => setZoom(null)}
          role="dialog"
          aria-label={`${zoom.name} 팀 트리 크게 보기`}
        >
          <div className="max-w-5xl w-full" onClick={(e) => e.stopPropagation()}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={contestApi.imageUrl(zoom.id, zoom.image_at)} alt={`${zoom.name} 팀 트리`} className="w-full max-h-[80vh] object-contain" />
            <div className="flex items-center justify-between mt-2 text-sm text-white">
              <span>{zoom.name} · {zoom.members.join(", ")}</span>
              <button onClick={() => setZoom(null)} className="pixel-btn px-3 py-1 text-sm">닫기</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
