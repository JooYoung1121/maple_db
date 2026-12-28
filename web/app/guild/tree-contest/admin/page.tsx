"use client";

import { useCallback, useEffect, useState } from "react";
import { contestApi, fmtKst, type AdminView } from "@/lib/treeContest";
import { ContestHeader, ErrorText } from "../Shared";
import { AdminTeamImage, NoticePhotoAdmin } from "../Photos";
import { AdminTitle } from "../Title";
import { AdminBoard } from "../AdminBoard";
import { AdminTally } from "../AdminTally";
import { DateTimeField, ScheduleWarnings, scheduleWarnings } from "../DateTimeField";

const DATE_FIELDS = [
  ["team_deadline", "팀 신청 마감 (팀 만들기·들어가기)", "이 시각까지 새 팀을 만들거나 팀에 들어갈 수 있어요."],
  ["submit_deadline", "이미지 제출·팀 구성 마감", "이 시각까지 팀장이 트리 이미지를 올려요. 팀 나가기·빼기도 이때까지."],
  ["vote_open", "투표 시작", "이 시각부터 길드원이 투표할 수 있어요."],
  ["vote_close", "투표 마감 (이 시각 포함)", "이 시각이 지나면 득표수와 순위가 모두에게 공개돼요."],
] as const;

const PW_KEY = "tree_contest_admin_pw";

export default function TreeContestAdminPage() {
  const [pw, setPw] = useState("");
  const [data, setData] = useState<AdminView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ team_deadline: "", submit_deadline: "", vote_open: "", vote_close: "", team_min: "3", first_prize: "", organizers: "", host_label: "", fee_note: "", notice: "" });

  // 팀·참가비 버튼을 눌러도 저장 전에 쓰던 설정은 그대로 둔다
  const load = useCallback(async (password: string, resetForm = true) => {
    setError(null);
    try {
      const d = await contestApi.admin.view(password);
      setData(d);
      if (resetForm) setForm({
        team_deadline: d.settings.team_deadline,
        submit_deadline: d.settings.submit_deadline,
        vote_open: d.settings.vote_open,
        vote_close: d.settings.vote_close,
        team_min: String(d.settings.team_min),
        first_prize: d.settings.first_prize,
        organizers: (d.settings.organizers ?? []).join(", "),
        host_label: d.settings.host_label ?? "",
        fee_note: d.settings.fee_note ?? "",
        notice: d.settings.notice ?? "",
      });
      try { sessionStorage.setItem(PW_KEY, password); } catch { /* 저장 불가 환경 */ }
    } catch (e) {
      setData(null);
      setError(String((e as Error).message));
    }
  }, []);

  useEffect(() => {
    let saved = "";
    try { saved = sessionStorage.getItem(PW_KEY) || ""; } catch { /* 저장 불가 환경 */ }
    if (saved) { setPw(saved); load(saved); }
  }, [load]);

  const run = async (fn: () => Promise<unknown>, resetForm = false) => {
    setError(null);
    try {
      await fn();
      await load(pw, resetForm);
    } catch (e) {
      setError(String((e as Error).message));
    }
  };

  const saveSettings = () =>
    run(() =>
      contestApi.admin.settings(pw, {
        team_deadline: form.team_deadline.trim(),
        submit_deadline: form.submit_deadline.trim(),
        vote_open: form.vote_open.trim(),
        vote_close: form.vote_close.trim(),
        team_min: Number(form.team_min),
        first_prize: form.first_prize.trim(),
        organizers: form.organizers.split(/[,\n]/).map((s) => s.trim()).filter(Boolean),
        host_label: form.host_label.trim(),
        fee_note: form.fee_note.trim(),
        notice: form.notice.trim(),
      }),
      true,
    );

  return (
    <div className="max-w-5xl mx-auto">
      <ContestHeader active="admin" />

      <div className="pixel-panel p-4 mb-4 flex flex-wrap items-center gap-2">
        <input
          type="password"
          value={pw}
          onChange={(e) => setPw(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && load(pw)}
          aria-label="관리자 비밀번호" autoComplete="current-password" placeholder="관리자 비밀번호"
          className="pixel-input px-3 py-2 text-base sm:text-sm min-h-11 min-w-0 flex-1 sm:flex-none sm:w-56"
        />
        <button onClick={() => load(pw)} className="pixel-btn px-3 min-h-11 text-sm">확인</button>
        <ErrorText text={error} />
      </div>

      {data && (
        <div className="space-y-4">
          <div className="pixel-panel p-4 text-sm flex flex-wrap gap-x-5 gap-y-1">
            <span>현재 {fmtKst(data.phase.now)}</span>
            <span>제출 {data.phase.submit_open ? "열림" : "마감"}</span>
            <span>투표 {data.phase.vote_ended ? "마감" : data.phase.vote_open ? "진행 중" : "시작 전"}</span>
            <span>총 {data.total_votes}표</span>
            <span className="text-dim">길드원에게는 투표가 끝난 뒤 공개됩니다.</span>
          </div>

          <AdminTally tally={data.tally} total={data.total_votes} onRefresh={() => load(pw, false)} />

          <div className="pixel-panel p-4">
            <h2 className="font-pixel font-bold mb-1">⚙️ 설정</h2>
            <p className="text-xs text-dim mb-3">📅 일정은 달력에서 날짜를, 옆에서 시·분을 고르면 돼요. 모든 시각은 한국 시간입니다.</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm mb-3">
              {DATE_FIELDS.map(([key, label, hint]) => (
                <DateTimeField key={key} label={label} hint={hint} value={form[key]} onChange={(v) => setForm((f) => ({ ...f, [key]: v }))} />
              ))}
            </div>
            <div className="mb-3"><ScheduleWarnings items={scheduleWarnings(form)} /></div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
              {([
                ["first_prize", "1등 상품"],
                ["team_min", "팀 최소 인원"],
                ["host_label", "운영진 이름 (규칙 · 상금 문구)"],
              ] as const).map(([key, label]) => (
                <label key={key} className="flex flex-col gap-1">
                  <span className="text-xs text-dim">{label}</span>
                  <input
                    value={form[key]}
                    onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                    className="pixel-input px-3 py-2 text-sm"
                  />
                </label>
              ))}
              <label className="flex flex-col gap-1 sm:col-span-2">
                <span className="text-xs text-dim">운영진(참가 불가) 게임 닉네임 — 쉼표로 구분</span>
                <textarea
                  value={form.organizers}
                  onChange={(e) => setForm({ ...form, organizers: e.target.value })}
                  rows={2}
                  className="pixel-input px-3 py-2 text-sm"
                />
              </label>
            </div>
            <div className="grid gap-3 mt-3 text-sm">
              <label className="flex flex-col gap-1 sm:col-span-2">
                <span className="text-xs text-dim">참가비 내는 방법 (규칙 · 참가 방법 · 팀장 화면에 표시, 300자)</span>
                <textarea
                  value={form.fee_note}
                  onChange={(e) => setForm({ ...form, fee_note: e.target.value })}
                  rows={2}
                  maxLength={300}
                  className="pixel-input px-3 py-2 text-sm"
                />
              </label>
              <label className="flex flex-col gap-1 sm:col-span-2">
                <span className="text-xs text-dim">
                  공지 본문 (투표 · 참가 방법 페이지 맨 위에 그대로 보이고, &lsquo;안내 글 복사&rsquo;도 이 글을 복사해요. 비우면 숨김, 3000자)
                </span>
                <textarea
                  value={form.notice}
                  onChange={(e) => setForm({ ...form, notice: e.target.value })}
                  rows={10}
                  maxLength={3000}
                  className="pixel-input px-3 py-2 text-sm"
                />
              </label>
            </div>
            <p className="text-xs text-dim mt-2">&lsquo;설정 저장&rsquo;을 눌러야 반영돼요. 저장하면 배포 없이 바로 사이트에 보입니다.</p>
            <button onClick={saveSettings} className="pixel-btn px-4 py-2 text-sm mt-3">설정 저장</button>
          </div>

          <div className="pixel-panel p-4">
            <h2 className="font-pixel font-bold mb-1">🖼️ 공지 사진</h2>
            <p className="text-xs text-dim mb-3">포스터나 진행 상황 사진을 올리면 투표 · 참가 방법 페이지의 공지 아래에 보여요. 로그인하지 않은 사람도 볼 수 있습니다.</p>
            <NoticePhotoAdmin
              photos={data.notice_photos ?? []}
              url={contestApi.photoUrl}
              add={(blob, caption) => contestApi.admin.addNoticePhoto(pw, blob, caption)}
              update={(id, caption) => contestApi.admin.updateNoticePhoto(pw, id, caption)}
              remove={(id) => contestApi.admin.removeNoticePhoto(pw, id)}
            />
          </div>

          <div className="pixel-panel p-4">
            <h2 className="font-pixel font-bold mb-1">👥 팀 ({data.teams.length})</h2>
            <p className="text-xs text-dim mb-3">
              모인 참가비 시조 {data.prize.pool}개 → 2등 {data.prize.second}개 · 3등 {data.prize.third}개. 이미지 초기화는 그 팀이 받은 표도 지웁니다(투표한 사람은 다시 투표할 수 있음).
            </p>
            <div className="space-y-2">
              {data.teams.map((t) => (
                <div key={t.id} className="pixel-card p-3 text-sm flex flex-wrap items-center gap-x-4 gap-y-2">
                  <span className="text-ink font-semibold min-w-0 [overflow-wrap:anywhere]">{t.name}</span>
                  <span className="text-dim">{t.members.join(", ")} ({t.size}명)</span>
                  <code className="font-mono text-xs text-dim">{t.invite_code}</code>
                  <label className="flex items-center gap-1 text-xs">
                    <input
                      type="checkbox"
                      checked={!!t.fee_paid}
                      onChange={(e) => run(() => contestApi.admin.team(pw, t.id, "fee_paid", e.target.checked))}
                    />
                    참가비 받음
                  </label>
                  {t.has_image ? (
                    <>
                      <AdminTeamImage base="/api/tree-contest/admin" pw={pw} teamId={t.id} name={t.name} />
                      <button
                        onClick={() => window.confirm(`${t.name} 팀 이미지를 초기화할까요? 받은 표도 지워집니다.`) && run(() => contestApi.admin.team(pw, t.id, "reset_image"))}
                        className="text-xs text-dim hover:text-red-500 underline"
                      >
                        이미지 초기화
                      </button>
                    </>
                  ) : (
                    <span className="text-xs text-dim">이미지 없음</span>
                  )}
                  <button
                    onClick={() => window.confirm(`${t.name} 팀을 삭제할까요?`) && run(() => contestApi.admin.team(pw, t.id, "delete"))}
                    className="text-xs text-red-500 hover:underline ml-auto"
                  >
                    팀 삭제
                  </button>
                  <AdminTitle saved={t.title} save={(v) => run(() => contestApi.admin.team(pw, t.id, "title", v))} />
                </div>
              ))}
            </div>
          </div>

          <div className="pixel-panel p-4">
            <h2 className="font-pixel font-bold mb-1">🔗 닉네임 연결 ({data.people.length})</h2>
            <p className="text-xs text-dim mb-3">참가자가 디스코드로 로그인한 뒤 참가자 공간의 &lsquo;1. 게임 닉네임 연결&rsquo;을 하면 여기에 생겨요. 게임 닉네임 · 디스코드 이름 · 소속 팀 순서로 보이고, 팀을 만들거나 들어가면 &lsquo;팀 없음&rsquo;이 팀 이름으로 바뀝니다.</p>
            {data.people.length === 0 && <p className="text-sm text-dim">아직 닉네임을 등록한 사람이 없어요.</p>}
            <ul className="space-y-1 text-sm">
              {data.people.map((p) => (
                <li key={p.user_id} className="flex flex-wrap items-center gap-3">
                  <span className="text-ink font-semibold">{p.nickname}</span>
                  <span className="text-xs text-dim">디스코드 {p.global_name || p.username || p.user_id}</span>
                  <span className="text-xs text-dim">{p.team_id ? data.teams.find((t) => t.id === p.team_id)?.name : "팀 없음"}</span>
                  <button
                    onClick={() => window.confirm(`${p.nickname} 연결을 해제할까요? 팀에서도 빠집니다.`) && run(() => contestApi.admin.removePerson(pw, p.user_id))}
                    className="text-xs text-dim hover:text-red-500 underline ml-auto"
                  >
                    연결 해제
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <AdminBoard posts={data.posts} base="/api/tree-contest/admin" pw={pw} onChanged={() => load(pw, false)} />

          {data.results && (
            <div className="pixel-panel p-4">
              <h2 className="font-pixel font-bold mb-3">🏆 결과</h2>
              <ol className="space-y-1 text-sm">
                {data.results.map((r) => (
                  <li key={r.team_id}>{r.rank}위 · {r.name} · {r.votes}표</li>
                ))}
              </ol>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
