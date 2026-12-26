"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { TEAM_NAME_MAX,
  eventsApi,
  fmtKst,
  shrinkImage,
  type ContestMe,
  type ContestTeam,
  type EventOverview,
  type ParticipantSpace,
} from "@/lib/treeContest";
import { AuthGate, ErrorText, NoticeBox } from "../../tree-contest/Shared";
import { EventRules, EventSchedule, EventsHeader, StatusBadge } from "../EventParts";
import { TitleField, useTitleDraft, WorkTitle } from "../../tree-contest/Title";
import { TeamBoard } from "../../tree-contest/TeamBoard";

type Api = ReturnType<typeof eventsApi.of>;
type Act = (fn: () => Promise<unknown>) => Promise<boolean>;

export default function GuildEventPage() {
  const { slug } = useParams<{ slug: string }>();
  const api = useMemo(() => eventsApi.of(slug), [slug]);
  const [data, setData] = useState<EventOverview | null>(null);
  const [space, setSpace] = useState<ParticipantSpace | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);

  const load = useCallback(async () => {
    try {
      const ov = await api.overview();
      setData(ov);
      setSpace(ov.me.team ? await api.space() : null);
    } catch (e) {
      if ((e as { status?: number }).status === 404) setNotFound(true);
      else setError(String((e as Error).message));
    }
  }, [api]);
  useEffect(() => { load(); }, [load]);

  const act: Act = useCallback(async (fn) => {
    setError(null);
    try {
      await fn();
      await load();
      return true;
    } catch (e) {
      // 그사이 마감·팀 변경이 있었을 수 있어 화면도 최신으로 맞춘다
      if ((e as { status?: number }).status === 409) await load();
      setError(String((e as Error).message));
      return false;
    }
  }, [load]);

  if (notFound) {
    return (
      <div className="max-w-5xl mx-auto">
        <EventsHeader title="이벤트를 찾을 수 없어요" sub="주소가 바뀌었거나 아직 발행되지 않은 이벤트입니다." />
      </div>
    );
  }
  if (!data) {
    return (
      <div className="max-w-5xl mx-auto">
        <EventsHeader title="길드 이벤트" />
        {error ? <ErrorText text={error} /> : <p className="text-sm text-dim">불러오는 중…</p>}
      </div>
    );
  }

  const { event, settings, phase, me } = data;
  const f = settings.features ?? { teams: false, image: false, vote: false, fee: false };
  const live = event.status === "published";
  const ready = !!me.logged_in && !!me.guild_member;
  const needsLogin = live && (f.teams || f.vote);

  return (
    <div className="max-w-5xl mx-auto">
      <EventsHeader title={`${event.emoji} ${event.title}`} sub={event.summary || undefined} />
      <div className="mb-4 flex flex-wrap items-center gap-2 text-xs text-dim">
        <StatusBadge status={event.status} />
        {settings.host_label && <span>주최 {settings.host_label}</span>}
        {event.status === "ended" && <span>끝난 이벤트예요. 기록만 볼 수 있습니다.</span>}
      </div>
      <NoticeBox settings={settings} photos={data.notice_photos} photoUrl={api.photoUrl} />
      <EventSchedule settings={settings} />
      <EventRules settings={settings} />
      {needsLogin && <AuthGate me={me} next={`/guild/contests/${slug}`} />}
      <ErrorText text={error} />

      {live && ready && f.teams && (
        me.organizer ? (
          <div className="pixel-panel p-4 mb-4 text-sm text-dim">
            운영진으로 등록된 닉네임이라 참가할 수 없어요.{f.vote ? " 투표는 아래에서 할 수 있습니다." : ""}
          </div>
        ) : me.team && space ? (
          <>
            <TeamPanel api={api} space={space} me={me} act={act} />
            <div className="mb-4"><TeamBoard api={api} /></div>
          </>
        ) : (
          <JoinPanel api={api} me={me} teamOpen={!!(phase.team_open ?? phase.submit_open)} submitOpen={phase.submit_open} act={act} />
        )
      )}

      {f.teams && f.image && <Gallery api={api} data={data} act={act} />}
    </div>
  );
}

function JoinPanel({ api, me, teamOpen, submitOpen, act }: { api: Api; me: ContestMe; teamOpen: boolean; submitOpen: boolean; act: Act }) {
  const [nickname, setNickname] = useState(me.nickname || me.suggested_nickname || "");
  const [editing, setEditing] = useState(!me.nickname);
  const [teamName, setTeamName] = useState("");
  const [code, setCode] = useState("");
  const saveNick = () => act(async () => { await api.registerNickname(nickname.trim()); setEditing(false); });

  return (
    <div className="space-y-4 mb-4">
      <div className="pixel-panel p-4">
        <h2 className="font-pixel font-bold mb-1">1. 게임 닉네임 연결</h2>
        <p className="text-xs text-dim mb-3">디스코드 계정에 게임 닉네임을 묶어요. 팀에 들어간 뒤에는 바꿀 수 없어요.</p>
        {editing ? (
          <div className="flex flex-wrap gap-2">
            <input
              value={nickname}
              onChange={(e) => setNickname(e.target.value.slice(0, 12))}
              onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && saveNick()}
              placeholder="게임 닉네임"
              className="pixel-input px-3 py-2 text-sm w-48"
            />
            <button onClick={saveNick} className="pixel-btn px-4 py-2 text-sm">연결</button>
          </div>
        ) : (
          <div className="flex items-center gap-3 text-sm">
            <span className="text-ink font-semibold">{me.nickname}</span>
            <button onClick={() => setEditing(true)} className="text-xs text-dim hover:text-maple underline">바꾸기</button>
          </div>
        )}
      </div>
      {me.nickname && (teamOpen ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="pixel-panel p-4">
            <h2 className="font-pixel font-bold mb-1">2-A. 팀 만들기</h2>
            <p className="text-xs text-dim mb-3">만든 사람이 팀장이 되고, 초대 코드를 팀원에게 알려 주면 됩니다.</p>
            <div className="flex flex-wrap gap-2">
              <input
                value={teamName}
                onChange={(e) => setTeamName(e.target.value.slice(0, TEAM_NAME_MAX))}
                onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && act(() => api.createTeam(teamName.trim()))}
                placeholder="팀 이름"
                className="pixel-input px-3 py-2 text-sm flex-1 min-w-[140px]"
              />
              <button onClick={() => act(() => api.createTeam(teamName.trim()))} className="pixel-btn px-4 py-2 text-sm">만들기</button>
            </div>
          </div>
          <div className="pixel-panel p-4">
            <h2 className="font-pixel font-bold mb-1">2-B. 초대 코드로 들어가기</h2>
            <p className="text-xs text-dim mb-3">팀장에게 받은 6자리 코드를 넣어 주세요.</p>
            <div className="flex flex-wrap gap-2">
              <input
                value={code}
                onChange={(e) => setCode(e.target.value.toUpperCase().slice(0, 6))}
                onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && act(() => api.joinTeam(code.trim()))}
                placeholder="예: 3FA9C1"
                className="pixel-input px-3 py-2 text-sm w-36 font-mono"
              />
              <button onClick={() => act(() => api.joinTeam(code.trim()))} className="pixel-btn px-4 py-2 text-sm">들어가기</button>
            </div>
          </div>
        </div>
      ) : (
        <div className="pixel-panel p-4 text-sm text-dim">
          {submitOpen ? "팀 신청 기간이 끝나 새 팀을 만들거나 들어갈 수 없어요." : "팀 구성 기간이 끝났습니다."}
        </div>
      ))}
    </div>
  );
}

function TeamPanel({ api, space, me, act }: { api: Api; space: ParticipantSpace; me: ContestMe; act: Act }) {
  const team = me.team!;
  const { settings, phase, prize } = space;
  const f = settings.features ?? { teams: true, image: false, vote: false, fee: false };
  const [preview, setPreview] = useState<{ url: string; blob: Blob } | null>(null);
  const [uploading, setUploading] = useState(false);
  const [copied, setCopied] = useState(false);
  const title = useTitleDraft(team.title);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview.url); }, [preview]);

  const pick = async (file: File | undefined) => {
    if (!file) return;
    try {
      const blob = await shrinkImage(file);
      setPreview({ url: URL.createObjectURL(blob), blob });
    } catch (e) {
      window.alert(String((e as Error).message));
    }
  };
  const upload = async () => {
    if (!preview || !window.confirm("팀당 이미지는 1장만 낼 수 있고, 제출하면 바꿀 수 없어요. 제출할까요?")) return;
    setUploading(true);
    const ok = await act(async () => {
      if (title.changed) await api.setTitle(title.draft.trim()); // 저장을 안 누르고 바로 제출해도 제목이 남게
      await api.uploadImage(preview.blob);
    });
    setUploading(false);
    if (ok) setPreview(null); // 실패하면 고른 사진을 그대로 두어 바로 다시 낼 수 있게
  };
  const copyCode = () => {
    navigator.clipboard?.writeText(team.invite_code).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    }).catch(() => {});
  };

  return (
    <div className="pixel-panel p-4 mb-4">
      <div className="flex flex-wrap items-baseline gap-2 mb-3">
        <h2 className="font-pixel font-bold text-lg min-w-0 [overflow-wrap:anywhere]">👥 {team.name}</h2>
        {team.is_leader && <span className="pixel-badge px-1.5 text-[10px]">팀장</span>}
        <span className="text-xs text-dim">나: {me.nickname}</span>
      </div>
      {!team.locked && (
        <div className="flex flex-wrap items-center gap-2 mb-3 text-sm">
          <span className="text-dim">초대 코드</span>
          <code className="font-mono text-ink text-base tracking-widest">{team.invite_code}</code>
          <button onClick={copyCode} className="pixel-btn px-2 py-1 text-xs">{copied ? "복사됨" : "복사"}</button>
          <span className="text-xs text-dim">팀원에게만 알려 주세요</span>
        </div>
      )}
      <div className="text-xs text-dim mb-1">
        구성원 {team.size}명{team.enough_members ? "" : ` · ${settings.team_min}명 이상이어야 해요`}
      </div>
      <ul className="flex flex-wrap gap-2 mb-3">
        {team.members.map((m) => (
          <li key={m} className="pixel-card px-2 py-1 text-sm flex items-center gap-1">
            {m === team.leader && "👑 "}{m}
            {team.is_leader && !team.locked && m !== me.nickname && (
              <button
                onClick={() => window.confirm(`${m}님을 팀에서 뺄까요?`) && act(() => api.kick(m))}
                className="text-xs text-dim hover:text-red-500 ml-1"
                aria-label={`${m} 내보내기`}
              >
                ✕
              </button>
            )}
          </li>
        ))}
      </ul>
      {f.fee && (
        <p className="text-xs text-dim mb-3 leading-relaxed">
          💰 참가비 {team.fee_paid ? "확인됨 ✅" : "확인 전"}{team.is_leader && settings.fee_note ? ` — ${settings.fee_note}` : ""}
          {prize.pool > 0 && ` · 지금까지 모인 참가비 ${prize.pool}개`}
        </p>
      )}

      {f.image && (
        <div className="border-t border-edge/60 pt-3">
          {team.is_leader && phase.submit_open ? (
            <div className="mb-3">
              <TitleField title={title} label="작품 제목 (선택)" save={(v) => act(() => api.setTitle(v))}
                note={`이미지를 낸 뒤에도 ${fmtKst(settings.submit_deadline)}까지 고칠 수 있어요. 다른 팀에는 투표가 시작되면 보여요.`} />
            </div>
          ) : <WorkTitle title={team.title} className="text-sm text-maple mb-2" />}
          <div className="text-xs text-dim mb-2">팀 이미지 (팀당 1장 · {fmtKst(settings.submit_deadline)}까지)</div>
          {team.has_image ? (
            <div>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={api.imageUrl(team.id, team.image_at)} alt="우리 팀 이미지" className="max-h-80 rounded border border-edge" />
              <p className="text-xs text-maple mt-1">✅ 제출 완료 — 바꿀 수 없어요. 문제가 있으면 운영진에게 말해 주세요.</p>
            </div>
          ) : !phase.submit_open ? (
            <p className="text-sm text-dim">제출 기간이 끝났습니다.</p>
          ) : team.is_leader ? (
            <div className="space-y-2">
              <label className="pixel-btn inline-flex px-4 py-2 text-sm cursor-pointer">
                📷 {preview ? "다른 스크린샷 고르기" : "스크린샷 고르기"}
                <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => pick(e.target.files?.[0])} className="sr-only" />
              </label>
              {preview && (
                <div>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={preview.url} alt="제출 전 미리보기" className="max-h-80 rounded border border-edge" />
                  <button onClick={upload} disabled={uploading || !team.enough_members} className="pixel-btn px-4 py-2 text-sm mt-2 disabled:opacity-50">
                    {uploading ? "올리는 중…" : team.enough_members ? "이 이미지로 제출 (1회)" : `${settings.team_min}명 이상 모이면 제출할 수 있어요`}
                  </button>
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-dim">팀장({team.leader})이 제출합니다.</p>
          )}
        </div>
      )}

      {!team.locked && phase.submit_open && (
        <button
          onClick={() => window.confirm("팀에서 나갈까요?") && act(() => api.leaveTeam())}
          className="text-xs text-dim hover:text-red-500 underline mt-3"
        >
          팀 나가기
        </button>
      )}
    </div>
  );
}

function Gallery({ api, data, act }: { api: Api; data: EventOverview; act: Act }) {
  const { teams, results, phase, settings, me } = data;
  const f = settings.features ?? { teams: true, image: true, vote: false, fee: false };
  const canSee = !!me.logged_in && !!me.guild_member;
  const votedId = me.voted_team_id ?? null;
  const live = data.event.status === "published";
  const [zoom, setZoom] = useState<ContestTeam | null>(null);

  const vote = (t: ContestTeam) => {
    if (!window.confirm(`'${t.name}' 팀에 투표할까요?\n투표는 1인 1회이고, 바꿀 수 없습니다.`)) return;
    act(() => api.vote(t.id));
  };

  return (
    <>
      {f.vote && (
        <div className="pixel-panel p-4 mb-4 text-sm flex flex-wrap items-center gap-x-4 gap-y-1">
          <span className="font-pixel font-bold">
            {phase.vote_ended ? "🏁 투표 마감" : phase.vote_open ? "🗳️ 투표 진행 중" : `⏳ 투표는 ${fmtKst(settings.vote_open)}부터`}
          </span>
          <span className="text-dim">지금까지 {data.total_votes}표</span>
          {votedId !== null && <span className="text-maple">✅ 투표 완료</span>}
        </div>
      )}
      {f.vote && results && (
        <div className="pixel-panel p-4 mb-4">
          <h2 className="font-pixel font-bold mb-3">🏆 결과</h2>
          {results.length === 0 ? (
            <p className="text-sm text-dim">제출된 작품이 없습니다.</p>
          ) : (
            <ol className="space-y-2">
              {results.map((r) => (
                <li key={r.team_id} className="flex items-center gap-3 text-sm">
                  <span className="font-pixel w-10 shrink-0">{r.rank === 1 ? "🥇" : r.rank === 2 ? "🥈" : r.rank === 3 ? "🥉" : `${r.rank}위`}</span>
                  <span className="text-ink font-semibold min-w-0 [overflow-wrap:anywhere]">{r.name}<WorkTitle title={teams.find((t) => t.id === r.team_id)?.title} className="text-xs text-maple font-normal" /></span>
                  <span className="text-dim truncate">{r.members.join(", ")}</span>
                  <span className="ml-auto font-pixel text-maple shrink-0">{r.votes}표</span>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
      <h2 className="font-pixel font-bold mb-3">🖼️ 출품작 {teams.length}팀</h2>
      {teams.length === 0 ? (
        <p className="text-sm text-dim pixel-panel p-4">아직 이미지를 낸 팀이 없습니다.</p>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {teams.map((t) => {
            const own = t.id === me.team?.id;
            return (
              <div key={t.id} className="pixel-card overflow-hidden flex flex-col">
                {canSee && !own && phase.images_open === false ? (
                  <div className="bg-surface aspect-[4/3] flex items-center justify-center text-xs text-dim p-4 text-center">
                    🔒 제출 완료<br />{fmtKst(settings.vote_open)} 투표가 시작되면 공개돼요
                  </div>
                ) : canSee ? (
                  <button type="button" onClick={() => setZoom(t)} className="block bg-surface aspect-[4/3] overflow-hidden">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={api.imageUrl(t.id, t.image_at)} alt={`${t.name} 팀 작품`} className="w-full h-full object-contain" loading="lazy" />
                  </button>
                ) : (
                  <div className="bg-surface aspect-[4/3] flex items-center justify-center text-xs text-dim p-4 text-center">길드원 로그인 후 볼 수 있어요</div>
                )}
                <div className="p-3 flex-1 flex flex-col gap-1">
                  <div className="font-semibold text-ink [overflow-wrap:anywhere]">{t.name}{own && <span className="pixel-badge ml-2 px-1.5 text-[10px]">우리 팀</span>}</div>
                  <WorkTitle title={t.title} />
                  <div className="text-xs text-dim">{t.members.join(", ")}</div>
                  {f.vote && live && canSee && phase.vote_open && votedId === null && (
                    <button onClick={() => vote(t)} disabled={own} className="pixel-btn px-3 py-1.5 text-sm mt-2 disabled:opacity-50">
                      {own ? "자기 팀에는 투표할 수 없어요" : "이 작품에 투표"}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
      {zoom && (
        <div className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4" onClick={() => setZoom(null)} role="dialog" aria-label={`${zoom.name} 팀 작품 크게 보기`}>
          <div className="max-w-5xl w-full" onClick={(e) => e.stopPropagation()}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={api.imageUrl(zoom.id, zoom.image_at)} alt={`${zoom.name} 팀 작품`} className="w-full max-h-[80vh] object-contain" />
            <div className="flex items-center justify-between mt-2 text-sm text-white">
              <span className="min-w-0 [overflow-wrap:anywhere]">{zoom.name}{zoom.title && ` 「${zoom.title}」`} · {zoom.members.join(", ")}</span>
              <button onClick={() => setZoom(null)} className="pixel-btn px-3 py-1 text-sm">닫기</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
