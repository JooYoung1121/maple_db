"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { TEAM_NAME_MAX, POST_MAX,
  contestApi,
  fmtKst,
  shrinkImage,
  type ContestMe,
  type ContestSettings,
  type ParticipantSpace,
} from "@/lib/treeContest";
import { AuthGate, ContestHeader, ErrorText, GuideHint, RulesBox, ScheduleBox } from "../Shared";
import { TitleField, useTitleDraft, WorkTitle } from "../Title";
import { TeamBoard } from "../TeamBoard";
import { PhotoPickerRow, PhotoStrip, usePhotoPicker } from "../Photos";

const uploadBoardPhoto = (blob: Blob) => contestApi.uploadPhoto("board", blob);

export default function TreeContestTeamPage() {
  const [me, setMe] = useState<ContestMe | null>(null);
  const [settings, setSettings] = useState<ContestSettings | null>(null);
  const [submitOpen, setSubmitOpen] = useState(true);
  const [teamOpen, setTeamOpen] = useState(true);
  const [space, setSpace] = useState<ParticipantSpace | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const ov = await contestApi.overview();
      setMe(ov.me);
      setSettings(ov.settings);
      setSubmitOpen(ov.phase.submit_open);
      setTeamOpen(ov.phase.team_open ?? ov.phase.submit_open);
      if (ov.me.team) {
        setSpace(await contestApi.space());
      } else {
        setSpace(null);
      }
    } catch (e) {
      setError(String((e as Error).message));
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const act = useCallback(
    async (fn: () => Promise<unknown>) => {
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
    },
    [load],
  );

  const ready = !!me?.logged_in && !!me.guild_member;

  return (
    <div className="max-w-5xl mx-auto">
      <ContestHeader active="team" />
      {!me?.team && <GuideHint />}
      {settings && <ScheduleBox settings={settings} />}
      {settings && !me?.team && <RulesBox settings={settings} />}
      <AuthGate me={me} next="/guild/tree-contest/team" />
      {!me && !error && <p className="text-sm text-dim">불러오는 중…</p>}
      <ErrorText text={error} />

      {ready && me?.organizer && (
        <div className="pixel-panel p-4 mb-4 text-sm text-dim">
          🎅 운영진(안산사람들)으로 등록된 닉네임이라 참가할 수 없어요. 투표는 투표 페이지에서 할 수 있습니다.
        </div>
      )}

      {ready && me && !me.organizer && !me.team && (
        <JoinPanel me={me} submitOpen={submitOpen} teamOpen={teamOpen} act={act} />
      )}

      {ready && me?.team && space && <Space space={space} me={me} act={act} />}
    </div>
  );
}

type Act = (fn: () => Promise<unknown>) => Promise<boolean>;

function JoinPanel({ me, submitOpen, teamOpen, act }: { me: ContestMe; submitOpen: boolean; teamOpen: boolean; act: Act }) {
  const [nickname, setNickname] = useState(me.nickname || me.suggested_nickname || "");
  const [editing, setEditing] = useState(!me.nickname);
  const [teamName, setTeamName] = useState("");
  const [code, setCode] = useState("");

  const saveNick = () => act(async () => { await contestApi.registerNickname(nickname.trim()); setEditing(false); });

  return (
    <div className="space-y-4">
      <div className="pixel-panel p-4">
        <h2 className="font-pixel font-bold mb-1">1. 게임 닉네임 연결</h2>
        <p className="text-xs text-dim mb-3">
          디스코드 계정에 게임 닉네임을 묶어요. 팀 구성원과 투표 화면에 이 닉네임이 보입니다. 팀에 들어간 뒤에는 바꿀 수 없어요.
        </p>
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

      {me.nickname && (
        submitOpen && teamOpen ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="pixel-panel p-4">
              <h2 className="font-pixel font-bold mb-1">2-A. 팀 만들기</h2>
              <p className="text-xs text-dim mb-3">만든 사람이 팀장이 되고, 초대 코드를 팀원에게 알려 주면 됩니다.</p>
              <div className="flex flex-wrap gap-2">
                <input
                  value={teamName}
                  onChange={(e) => setTeamName(e.target.value.slice(0, TEAM_NAME_MAX))}
                  onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && act(() => contestApi.createTeam(teamName.trim()))}
                  placeholder="팀 이름"
                  className="pixel-input px-3 py-2 text-sm flex-1 min-w-[140px]"
                />
                <button onClick={() => act(() => contestApi.createTeam(teamName.trim()))} className="pixel-btn px-4 py-2 text-sm">만들기</button>
              </div>
            </div>
            <div className="pixel-panel p-4">
              <h2 className="font-pixel font-bold mb-1">2-B. 초대 코드로 들어가기</h2>
              <p className="text-xs text-dim mb-3">팀장에게 받은 6자리 코드를 넣어 주세요.</p>
              <div className="flex flex-wrap gap-2">
                <input
                  value={code}
                  onChange={(e) => setCode(e.target.value.toUpperCase().slice(0, 6))}
                  onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && act(() => contestApi.joinTeam(code.trim()))}
                  placeholder="예: 3FA9C1"
                  className="pixel-input px-3 py-2 text-sm w-36 font-mono"
                />
                <button onClick={() => act(() => contestApi.joinTeam(code.trim()))} className="pixel-btn px-4 py-2 text-sm">들어가기</button>
              </div>
            </div>
          </div>
        ) : (
          <div className="pixel-panel p-4 text-sm text-dim">
            {submitOpen ? "팀 신청 기간이 끝나 새 팀을 만들거나 들어갈 수 없습니다. 투표는 할 수 있어요." : "팀 구성·제출 기간이 끝났습니다."}
          </div>
        )
      )}
    </div>
  );
}

function Space({ space, me, act }: { space: ParticipantSpace; me: ContestMe; act: Act }) {
  const team = me.team!;
  const { prize, settings, phase } = space;
  const [preview, setPreview] = useState<{ url: string; blob: Blob } | null>(null);
  const [uploading, setUploading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [postText, setPostText] = useState("");
  const picker = usePhotoPicker(uploadBoardPhoto);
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
    if (!preview) return;
    if (!window.confirm("팀당 이미지는 1장만 낼 수 있고, 제출하면 바꿀 수 없어요. 이 이미지로 제출할까요?\n제출하면 팀 구성원도 더 바꿀 수 없습니다.")) return;
    setUploading(true);
    const ok = await act(async () => {
      if (title.changed) await contestApi.setTitle(title.draft.trim()); // 저장을 안 누르고 바로 제출해도 제목이 남게
      await contestApi.uploadImage(preview.blob);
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

  const submitPost = () => {
    const text = postText.trim();
    if ((!text && picker.ids.length === 0) || picker.busy) return;
    act(async () => { await contestApi.addPost(text, picker.ids); setPostText(""); picker.reset(); });
  };

  return (
    <div className="space-y-4">
      {/* 우리 팀 */}
      <div className="pixel-panel p-4">
        <div className="flex flex-wrap items-baseline gap-2 mb-3">
          <h2 className="font-pixel font-bold text-lg min-w-0 [overflow-wrap:anywhere]">🎄 {team.name}</h2>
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

        <div className="text-sm mb-3">
          <div className="text-xs text-dim mb-1">
            구성원 {team.size}명 {team.enough_members ? "" : `· ${settings.team_min}명 이상이어야 제출할 수 있어요`}
          </div>
          <ul className="flex flex-wrap gap-2">
            {team.members.map((m) => (
              <li key={m} className="pixel-card px-2 py-1 text-sm flex items-center gap-1">
                {m === team.leader && "👑 "}{m}
                {team.is_leader && !team.locked && m !== me.nickname && (
                  <button
                    onClick={() => window.confirm(`${m}님을 팀에서 뺄까요?`) && act(() => contestApi.kick(m))}
                    className="text-xs text-dim hover:text-red-500 ml-1"
                    aria-label={`${m} 내보내기`}
                  >
                    ✕
                  </button>
                )}
              </li>
            ))}
          </ul>
          {team.is_leader && settings.fee_note && (
            <p className="text-xs text-dim mt-2 leading-relaxed">💰 {settings.fee_note}</p>
          )}
        </div>

        {/* 이미지 */}
        <div className="border-t border-edge/60 pt-3">
          {team.is_leader && phase.submit_open ? (
            <div className="mb-3">
              <TitleField title={title} label="트리 제목 (선택)" save={(v) => act(() => contestApi.setTitle(v))}
                note={`이미지를 낸 뒤에도 ${fmtKst(settings.submit_deadline)}까지 고칠 수 있어요. 다른 팀에는 투표가 시작되면 보여요.`} />
            </div>
          ) : <WorkTitle title={team.title} className="text-sm text-maple mb-2" />}
          <div className="text-xs text-dim mb-2">트리 이미지 (팀당 1장 · {fmtKst(settings.submit_deadline)}까지)</div>
          {team.has_image ? (
            <div>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={contestApi.imageUrl(team.id, team.image_at)} alt="우리 팀 트리" className="max-h-80 rounded border border-edge" />
              <p className="text-xs text-maple mt-1">✅ 제출 완료 ({team.image_at && fmtKst(team.image_at)}) — 바꿀 수 없어요. 문제가 있으면 운영진에게 말해 주세요.</p>
            </div>
          ) : !phase.submit_open ? (
            <p className="text-sm text-dim">제출 기간이 끝났고, 이미지를 내지 않아 투표 대상에서 빠졌습니다.</p>
          ) : team.is_leader ? (
            <div className="space-y-2">
              <label className="pixel-btn inline-flex px-4 py-2 text-sm cursor-pointer">
                📷 {preview ? "다른 스크린샷 고르기" : "트리 스크린샷 고르기"}
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={(e) => pick(e.target.files?.[0])}
                  className="sr-only"
                />
              </label>
              {!preview && <p className="text-xs text-dim">고르면 먼저 미리보기가 나와요. 제출 버튼을 눌러야 올라갑니다.</p>}
              {preview && (
                <div>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={preview.url} alt="제출 전 미리보기" className="max-h-80 rounded border border-edge" />
                  <button
                    onClick={upload}
                    disabled={uploading || !team.enough_members}
                    className="pixel-btn px-4 py-2 text-sm mt-2 disabled:opacity-50"
                  >
                    {uploading ? "올리는 중…" : team.enough_members ? "이 이미지로 제출 (1회)" : `${settings.team_min}명 이상 모이면 제출할 수 있어요`}
                  </button>
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-dim">팀장({team.leader})이 제출합니다.</p>
          )}
        </div>

        {!team.locked && phase.submit_open && (
          <button
            onClick={() => window.confirm("팀에서 나갈까요?" + (team.is_leader && team.size > 1 ? "\n팀장은 다음 구성원에게 넘어갑니다." : "")) && act(() => contestApi.leaveTeam())}
            className="text-xs text-dim hover:text-red-500 underline mt-3"
          >
            팀 나가기
          </button>
        )}
      </div>

      {/* 우리 팀만 보는 게시판 */}
      <TeamBoard api={contestApi} />

      {/* 트리 배치 미리보기 */}
      <Link href="/guild/tree-contest/preview" className="pixel-panel p-4 flex items-center justify-between gap-3 hover:text-maple">
        <span>
          <span className="font-pixel font-bold block">🎨 트리 배치 미리보기</span>
          <span className="text-xs text-dim">드롭하기 전에 장식 위치를 맞춰 보고, 팀원끼리 배치를 저장 · 불러오기 해요.</span>
        </span>
        <span aria-hidden="true">→</span>
      </Link>

      {/* 참가비 · 상금 */}
      <div className="pixel-panel p-4">
        <h2 className="font-pixel font-bold mb-3">💰 참가비 · 상금</h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
          <Stat label="참가 팀" value={`${prize.teams_registered}팀`} sub={`참가비 확인 ${prize.teams_paid}팀`} />
          <Stat label="모인 참가비" value={`시조 ${prize.pool}개`} sub={`팀당 ${prize.entry_fee}개 × 확인 ${prize.teams_paid}팀`} />
          <Stat label="🥈 2등 (60%)" value={`시조 ${prize.second}개`} sub={`정확히 ${prize.second_exact}개`} />
          <Stat label="🥉 3등 (40%)" value={`시조 ${prize.third}개`} sub={`정확히 ${prize.third_exact}개`} />
        </div>
        <p className="text-xs text-dim mt-3">
          🥇 1등은 {prize.first_prize}({settings?.host_label || "운영진"} 준비)입니다. 참가비는 운영진이 받았다고 확인한 팀만 셉니다. 시조는 나눌 수 없어서 2등 몫을 반올림하고 남는 개수를 3등에게 줍니다.
        </p>
      </div>

      {/* 전체 팀 */}
      <div className="pixel-panel p-4">
        <h2 className="font-pixel font-bold mb-3">👥 참가 팀 현황</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs text-dim text-left">
                <th className="py-1 pr-3">팀</th>
                <th className="py-1 pr-3 hidden sm:table-cell">구성원</th>
                <th className="py-1 pr-3 whitespace-nowrap">이미지</th>
                <th className="py-1 whitespace-nowrap">참가비</th>
              </tr>
            </thead>
            <tbody>
              {space.teams.map((t) => (
                <tr key={t.id} className="border-t border-edge/40">
                  <td className="py-1.5 pr-3">
                    <div className="text-ink font-semibold break-keep [overflow-wrap:anywhere]">{t.name}</div>
                    <WorkTitle title={t.title} className="text-xs text-maple" />
                    {/* 모바일: 구성원 칸 대신 팀 이름 아래에 */}
                    <div className="text-xs text-dim sm:hidden">{t.members.join(", ")} ({t.size}명)</div>
                  </td>
                  <td className="py-1.5 pr-3 text-dim hidden sm:table-cell">{t.members.join(", ")} <span className="text-xs">({t.size}명)</span></td>
                  <td className="py-1.5 pr-3 whitespace-nowrap">{t.has_image ? "✅ 제출" : "—"}</td>
                  <td className="py-1.5 whitespace-nowrap">{t.fee_paid ? "✅" : "미확인"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 참가자 게시판 */}
      <div className="pixel-panel p-4">
        <h2 className="font-pixel font-bold mb-1">💬 참가자 게시판</h2>
        <p className="text-xs text-dim mb-3">모든 참가 팀이 같이 보는 곳이에요. 우리 팀 작전은 위 🔒 팀 게시판에 써 주세요.</p>
        <div className="flex items-end gap-2 mb-2">
          <textarea
            value={postText}
            onChange={(e) => setPostText(e.target.value.slice(0, POST_MAX))}
            onKeyDown={(e) => e.key === "Enter" && (e.ctrlKey || e.metaKey) && !e.nativeEvent.isComposing && submitPost()}
            rows={2}
            placeholder="한마디 남기기 (Ctrl/⌘ + Enter로도 올라가요)"
            className="pixel-input px-3 py-2 text-sm flex-1 min-w-0"
          />
          <button onClick={submitPost} disabled={picker.busy} className="pixel-btn px-4 py-2 text-sm disabled:opacity-50">쓰기</button>
        </div>
        <div className="mb-3"><PhotoPickerRow picker={picker} url={contestApi.photoUrl} /></div>
        {space.posts.length === 0 ? (
          <p className="text-sm text-dim">아직 글이 없습니다.</p>
        ) : (
          <ul className="space-y-2">
            {space.posts.map((p) => (
              <li key={p.id} className="text-sm border-t border-edge/40 pt-2">
                <span className="text-ink font-semibold mr-2">{p.nickname}</span>
                <span className="text-xs text-dim mr-2">{p.created_at.slice(5, 16)}</span>
                {p.mine && (
                  <button onClick={() => window.confirm("이 글을 지울까요?") && act(() => contestApi.deletePost(p.id))} className="text-xs text-dim hover:text-red-500">삭제</button>
                )}
                {p.body && <p className="text-ink whitespace-pre-line break-words mt-0.5">{p.body}</p>}
                <PhotoStrip ids={p.photos ?? []} url={contestApi.photoUrl} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

function Stat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="pixel-card p-3">
      <div className="text-xs text-dim">{label}</div>
      <div className="text-ink font-semibold font-pixel">{value}</div>
      {sub && <div className="text-[11px] text-dim">{sub}</div>}
    </div>
  );
}
