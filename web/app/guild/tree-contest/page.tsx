"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { contestApi, fmtKst, type ContestOverview, type ContestTeam } from "@/lib/treeContest";
import { WorkTitle } from "./Title";
import { AuthGate, ContestHeader, ErrorText, GuideHint, NoticeBox, RulesBox, ScheduleBox } from "./Shared";

export default function TreeContestVotePage() {
  const [data, setData] = useState<ContestOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [zoomId, setZoomId] = useState<number | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);

  const load = useCallback(() => {
    contestApi.overview().then(setData).catch((e) => setError(String(e.message)));
  }, []);
  useEffect(() => { load(); }, [load]);

  const me = data?.me ?? null;
  const canSee = !!me?.logged_in && !!me.guild_member;
  const myTeamId = me?.team?.id ?? null;
  const votedId = me?.voted_team_id ?? null;

  const visible = canSee ? (data?.teams ?? []).filter(
    (team) => team.id === myTeamId || data?.phase.images_open !== false
  ) : [];
  const index = visible.findIndex((team) => team.id === zoomId);
  const zoom = visible[index];
  function move(step: number) {
    setZoomId(visible[(index + step + visible.length) % visible.length].id);
  }
  const showing = !!zoom;
  useEffect(() => {
    if (!showing) {
      setZoomId(null);
      return;
    }
    if (!dialog.current) return;
    const element = dialog.current;
    element.showModal();
    return () => element.close();
  }, [showing]);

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
        {!phase.vote_ended && (
          <Countdown key={phase.now} now={phase.now} until={phase.vote_open ? settings.vote_close : settings.vote_open}
            label={phase.vote_open ? "마감" : "시작"} refresh={load} />
        )}
        <span className="text-dim">지금까지 {data.total_votes}표</span>
        {votedTeam && (
          <span className="text-maple">✅ 투표 완료 — 내 선택: {votedTeam.name} <span className="text-dim">(나에게만 보입니다)</span></span>
        )}
        {votedId !== null && !votedTeam && <span className="text-maple">✅ 투표 완료</span>}
      </div>
      <ErrorText text={error} />

      <details key={phase.vote_open || phase.vote_ended ? "gallery" : "entry"}
        open={!phase.vote_open && !phase.vote_ended} className="mb-5">
        <summary className="cursor-pointer py-3 font-semibold text-sm text-maple">
          참가 방법 · 공지 · 일정 및 상품
        </summary>
        <GuideHint />
        <NoticeBox settings={settings} photos={data.notice_photos} photoUrl={contestApi.photoUrl} />
        <ScheduleBox settings={settings} />
        <RulesBox settings={settings} />
      </details>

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
                  <span className="text-ink font-semibold min-w-0 [overflow-wrap:anywhere]">{r.name}<span className="block sm:hidden text-xs font-normal text-dim">{r.members.join(", ")}</span><WorkTitle title={teams.find((t) => t.id === r.team_id)?.title} className="text-xs text-maple font-normal" /></span>
                  <span className="hidden sm:block text-dim truncate">{r.members.join(", ")}</span>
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
                  <button type="button" onClick={() => setZoomId(t.id)}
                    aria-label={`${t.name} 팀 트리 크게 보기`}
                    className="relative grid place-items-center bg-surface aspect-[4/3] overflow-hidden">
                    <TreeImage team={t} />
                    <span className="absolute bottom-2 right-2 rounded bg-black/70 px-2 py-1 text-xs text-white">⤢ 확대</span>
                  </button>
                ) : (
                  <div className="bg-surface aspect-[4/3] flex items-center justify-center text-xs text-dim p-4 text-center">
                    길드원 로그인 후 볼 수 있어요
                  </div>
                )}
                <div className="p-3 flex-1 flex flex-col gap-2">
                  <div className="font-semibold text-ink [overflow-wrap:anywhere]">{t.name}{own && <span className="pixel-badge ml-2 px-1.5 text-[10px]">우리 팀</span>}</div>
                  <WorkTitle title={t.title} />
                  <div className="text-xs text-dim [overflow-wrap:anywhere]">{t.members.join(", ")}</div>
                  {canSee && phase.vote_open && votedId === null && (
                    <button
                      onClick={() => vote(t)}
                      disabled={busy || own}
                      className="pixel-btn min-h-11 px-3 py-1.5 text-sm mt-auto disabled:opacity-50"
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
        <dialog ref={dialog} aria-label="트리 크게 보기"
          className="m-auto w-[94vw] max-w-5xl bg-surface text-ink rounded-lg backdrop:bg-black/80"
          onCancel={() => setZoomId(null)}
          onClick={(e) => { if (e.target === e.currentTarget) setZoomId(null); }}
          onKeyDown={(e) => {
            if (e.key === "ArrowLeft") move(-1);
            if (e.key === "ArrowRight") move(1);
          }}>
          <div className="p-3">
            <div className="flex items-center justify-between gap-2 mb-3">
              <div aria-live="polite" className="min-w-0 [overflow-wrap:anywhere]">
                <strong>{zoom.name}</strong>
                <WorkTitle title={zoom.title} />
                <p className="text-xs text-dim">{zoom.members.join(", ")}</p>
              </div>
              <button onClick={() => setZoomId(null)} className="pixel-btn shrink-0 px-3 min-h-11 text-sm">닫기</button>
            </div>
            <TreeImage team={zoom} large />
            {visible.length > 1 && (
              <div className="flex justify-between items-center mt-3 text-sm">
                <button className="pixel-btn px-3 min-h-11" onClick={() => move(-1)}>← 이전</button>
                <span>{index + 1} / {visible.length}</span>
                <button className="pixel-btn px-3 min-h-11" onClick={() => move(1)}>다음 →</button>
              </div>
            )}
          </div>
        </dialog>
      )}
    </div>
  );
}

function TreeImage({ team, large = false }: { team: ContestTeam; large?: boolean }) {
  const src = contestApi.imageUrl(team.id, team.image_at);
  const [failed, setFailed] = useState<string>();
  if (failed === src) return <span className="block p-5 text-center text-sm text-dim">사진을 불러오지 못했습니다.</span>;
  return (
    <img src={src} alt={`${team.name} 팀 트리`} loading={large ? "eager" : "lazy"}
      onError={() => setFailed(src)}
      className={large ? "w-full max-h-[68dvh] object-contain" : "absolute inset-0 w-full h-full object-contain"} />
  );
}

// 서버가 보낸 한국 시각 두 개의 차이를 기준으로 기기 시간대와 무관하게 표시한다.
function Countdown({ now, until, label, refresh }: {
  now: string; until: string; label: string; refresh: () => void;
}) {
  const duration = Date.parse(until.slice(0, 19) + "Z") - Date.parse(now.slice(0, 19) + "Z");
  const [remaining, setRemaining] = useState(duration);
  useEffect(() => {
    if (!(duration >= 0)) return;
    const end = Date.now() + duration;
    const timer = window.setInterval(() => {
      const left = end - Date.now();
      setRemaining(left);
      if (left <= 0) {
        window.clearInterval(timer);
        refresh();
      }
    }, 1000);
    return () => window.clearInterval(timer);
  }, [duration, refresh]);
  if (!(remaining > 0)) return null;
  const minutes = Math.ceil(remaining / 60000);
  return <span className="text-maple tabular-nums">{label}까지 {Math.floor(minutes / 60)}시간 {minutes % 60}분</span>;
}
