"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  eventsApi,
  fmtKst,
  STATUS_LABEL,
  type ContestFeatures,
  type EventAdminView,
  type EventStatus,
  type EventSummary,
} from "@/lib/treeContest";
import { ErrorText } from "../../tree-contest/Shared";
import { EventsHeader, StatusBadge } from "../EventParts";
import { AdminTeamImage, NoticePhotoAdmin } from "../../tree-contest/Photos";
import { DateTimeField, ScheduleWarnings, scheduleWarnings } from "../../tree-contest/DateTimeField";
import { AdminTitle } from "../../tree-contest/Title";
import { AdminBoard } from "../../tree-contest/AdminBoard";
import { AdminTally } from "../../tree-contest/AdminTally";

const PW_KEY = "guild_contests_admin_pw";
const TREE_KEY = "xmas-tree-2026";

const FEATURE_LABEL: Record<keyof ContestFeatures, string> = {
  teams: "팀 참가 (닉네임 연결 · 팀 만들기 · 초대 코드)",
  image: "팀 이미지 제출 (팀장 1장)",
  vote: "길드원 투표 (1인 1회 · 마감 뒤 결과 공개)",
  fee: "참가비 확인 (관리자가 팀별로 체크)",
};

/** 이미지·참가비는 팀이, 투표는 이미지가 있어야 한다(서버 set_settings와 같은 규칙) */
const cleanFeatures = (f: ContestFeatures): ContestFeatures => {
  const image = f.image && f.teams;
  return { ...f, image, vote: f.vote && image, fee: f.fee && f.teams };
};
const featureBlocked = (f: ContestFeatures, k: keyof ContestFeatures) =>
  k === "vote" ? !f.image : k !== "teams" && !f.teams;

type Form = {
  title: string; summary: string; emoji: string;
  team_deadline: string; submit_deadline: string; vote_open: string; vote_close: string;
  team_min: string; first_prize: string; entry_fee: string; host_label: string;
  organizers: string; fee_note: string; notice: string; rules: string;
  features: ContestFeatures;
};

function toForm(d: EventAdminView): Form {
  const s = d.settings;
  return {
    title: d.event.title, summary: d.event.summary, emoji: d.event.emoji,
    team_deadline: s.team_deadline, submit_deadline: s.submit_deadline, vote_open: s.vote_open, vote_close: s.vote_close,
    team_min: String(s.team_min), first_prize: s.first_prize ?? "", entry_fee: String(s.entry_fee ?? 0),
    host_label: s.host_label ?? "", organizers: (s.organizers ?? []).join(", "),
    fee_note: s.fee_note ?? "", notice: s.notice ?? "", rules: s.rules ?? "",
    features: s.features ?? { teams: true, image: true, vote: true, fee: false },
  };
}

/** 오늘부터 2주짜리 기본 일정 */
function defaultDates() {
  const d = new Date(Date.now() + 9 * 3600_000); // KST
  const day = (n: number) => new Date(d.getTime() + n * 86400_000).toISOString().slice(0, 10);
  return {
    team_deadline: `${day(3)}T23:59:59`,
    submit_deadline: `${day(7)}T23:00:00`,
    vote_open: `${day(0)}T00:00:00`,
    vote_close: `${day(10)}T23:59:59`,
  };
}

export default function GuildContestsAdminPage() {
  const [pw, setPw] = useState("");
  const [authed, setAuthed] = useState(false);
  const [events, setEvents] = useState<EventSummary[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async (password: string) => {
    setError(null);
    try {
      const d = await eventsApi.admin.list(password);
      setEvents(d.events);
      setAuthed(true);
      try { sessionStorage.setItem(PW_KEY, password); } catch { /* 저장 불가 환경 */ }
    } catch (e) {
      setAuthed(false);
      setError(String((e as Error).message));
    }
  }, []);

  useEffect(() => {
    let saved = "";
    try { saved = sessionStorage.getItem(PW_KEY) || ""; } catch { /* 저장 불가 환경 */ }
    if (saved) { setPw(saved); loadList(saved); }
  }, [loadList]);

  return (
    <div className="max-w-5xl mx-auto">
      <EventsHeader title="⚙️ 길드 이벤트 관리" sub="이벤트를 만들고 · 고치고 · 발행하고 · 종료해요. 저장하면 배포 없이 바로 반영됩니다." />

      <div className="pixel-panel p-4 mb-4 flex flex-wrap items-center gap-2">
        <input
          type="password"
          value={pw}
          onChange={(e) => setPw(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && loadList(pw)}
          aria-label="관리자 비밀번호" autoComplete="current-password" placeholder="관리자 비밀번호"
          className="pixel-input px-3 py-2 text-base sm:text-sm min-h-11 min-w-0 flex-1 sm:flex-none sm:w-56"
        />
        <button onClick={() => loadList(pw)} className="pixel-btn px-3 min-h-11 text-sm">확인</button>
        <ErrorText text={error} />
      </div>

      {authed && (
        <div className="space-y-4">
          <div className="pixel-panel p-4">
            <h2 className="font-pixel font-bold mb-3">📋 이벤트 ({events.length})</h2>
            <ul className="space-y-2">
              {events.map((e) => (
                <li key={e.key}>
                  <button
                    onClick={() => setSelected(e.key)}
                    className={`pixel-card w-full p-3 text-left text-sm flex flex-wrap items-center gap-2 ${selected === e.key ? "text-maple" : ""}`}
                  >
                    <span aria-hidden="true">{e.emoji}</span>
                    <span className="font-semibold">{e.title}</span>
                    <StatusBadge status={e.status} />
                    <code className="text-xs text-dim font-mono ml-auto">/{e.key}</code>
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <CreatePanel pw={pw} onCreated={async (key) => { await loadList(pw); setSelected(key); }} />

          {selected === TREE_KEY && (
            <div className="pixel-panel p-4 text-sm">
              🎄 크리스마스 트리 콘테스트는 전용 관리 화면에서 고쳐요 →{" "}
              <Link href="/guild/tree-contest/admin" className="text-maple underline">트리 콘테스트 관리</Link>
            </div>
          )}
          {selected && selected !== TREE_KEY && (
            <Editor key={selected} pw={pw} eventKey={selected} onChanged={() => loadList(pw)} onDeleted={() => { setSelected(null); loadList(pw); }} />
          )}
        </div>
      )}
    </div>
  );
}

function CreatePanel({ pw, onCreated }: { pw: string; onCreated: (key: string) => void }) {
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState("");
  const [title, setTitle] = useState("");
  const [error, setError] = useState<string | null>(null);

  const create = async () => {
    setError(null);
    try {
      await eventsApi.admin.create(pw, { key: key.trim(), title: title.trim(), settings: defaultDates() });
      setKey(""); setTitle(""); setOpen(false);
      onCreated(key.trim());
    } catch (e) {
      setError(String((e as Error).message));
    }
  };

  if (!open) {
    return <button onClick={() => setOpen(true)} className="pixel-btn px-4 py-2 text-sm">➕ 새 이벤트 만들기</button>;
  }
  return (
    <div className="pixel-panel p-4">
      <h2 className="font-pixel font-bold mb-1">➕ 새 이벤트</h2>
      <p className="text-xs text-dim mb-3">처음에는 &lsquo;임시 저장&rsquo; 상태라 관리자만 봐요. 내용을 채운 뒤 &lsquo;발행&rsquo;을 누르면 목록에 나옵니다.</p>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
        <label className="flex flex-col gap-1">
          <span className="text-xs text-dim">제목</span>
          <input value={title} onChange={(e) => setTitle(e.target.value.slice(0, 60))} placeholder="예: 새해 단체 스샷 콘테스트" className="pixel-input px-3 py-2 text-sm" />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-dim">주소 이름 (영문 소문자·숫자·하이픈, 나중에 못 바꿔요)</span>
          <input
            value={key}
            onChange={(e) => setKey(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "").slice(0, 40))}
            onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && create()}
            placeholder="newyear-2027"
            className="pixel-input px-3 py-2 text-sm font-mono"
          />
        </label>
      </div>
      <ErrorText text={error} />
      <div className="flex gap-2 mt-3">
        <button onClick={create} className="pixel-btn px-4 py-2 text-sm">만들기</button>
        <button onClick={() => setOpen(false)} className="text-xs text-dim underline">취소</button>
      </div>
    </div>
  );
}

function Editor({ pw, eventKey, onChanged, onDeleted }: { pw: string; eventKey: string; onChanged: () => void; onDeleted: () => void }) {
  const [data, setData] = useState<EventAdminView | null>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  // 팀·참가비 같은 버튼을 눌러도 저장 전에 쓰던 내용은 그대로 둔다(form은 처음 열 때와 저장했을 때만 다시 채운다)
  const load = useCallback(async (resetForm = true) => {
    try {
      const d = await eventsApi.admin.view(pw, eventKey);
      setData(d);
      setForm((prev) => (resetForm || !prev ? toForm(d) : prev));
    } catch (e) {
      setError(String((e as Error).message));
    }
  }, [pw, eventKey]);
  useEffect(() => { load(); }, [load]);

  const run = async (fn: () => Promise<unknown>, after?: () => void, resetForm = false) => {
    setError(null);
    setSaved(false);
    try {
      await fn();
      await load(resetForm);
      onChanged();
      after?.();
    } catch (e) {
      setError(String((e as Error).message));
    }
  };

  if (!data || !form) return <div className="pixel-panel p-4 text-sm text-dim">{error ?? "불러오는 중…"}</div>;

  const set = <K extends keyof Form>(k: K, v: Form[K]) => setForm((prev) => (prev ? { ...prev, [k]: v } : prev));
  const save = (status?: EventStatus) =>
    run(() => eventsApi.admin.update(pw, eventKey, {
      title: form.title.trim(),
      summary: form.summary.trim(),
      emoji: form.emoji.trim(),
      ...(status ? { status } : {}),
      settings: {
        team_deadline: form.team_deadline.trim(),
        submit_deadline: form.submit_deadline.trim(),
        vote_open: form.vote_open.trim(),
        vote_close: form.vote_close.trim(),
        team_min: Number(form.team_min),
        first_prize: form.first_prize.trim(),
        entry_fee: Number(form.entry_fee),
        host_label: form.host_label.trim(),
        organizers: form.organizers.split(/[,\n]/).map((s) => s.trim()).filter(Boolean),
        fee_note: form.fee_note.trim(),
        notice: form.notice.trim(),
        rules: form.rules.trim(),
        features: form.features,
      },
    }), () => setSaved(true), true);

  // 지운 이벤트는 다시 불러올 수 없으므로 run()을 거치지 않는다
  const removeEvent = async () => {
    setError(null);
    try {
      await eventsApi.admin.remove(pw, eventKey);
      onDeleted();
    } catch (e) {
      setError(String((e as Error).message));
    }
  };

  const status = data.event.status;
  const f = form.features;

  return (
    <div className="space-y-4">
      <div className="pixel-panel p-4 text-sm flex flex-wrap items-center gap-x-4 gap-y-2">
        <StatusBadge status={status} />
        {status === "draft" ? (
          <span className="text-dim">발행하면 /guild/contests/{eventKey} 에 보여요</span>
        ) : (
          <Link href={`/guild/contests/${eventKey}`} className="text-maple underline">이벤트 페이지 열기</Link>
        )}
        <span className="text-dim">현재 {fmtKst(data.phase.now)}</span>
        {f.vote && <span className="text-dim">총 {data.total_votes}표 (길드원에게는 마감 뒤 공개)</span>}
        <div className="flex flex-wrap gap-2 ml-auto">
          {status !== "published" && (
            <button onClick={() => window.confirm("발행하면 길드원 모두에게 보이고 참가를 받습니다. 발행할까요?") && save("published")} className="pixel-btn px-3 py-1.5 text-sm">🚀 저장하고 발행</button>
          )}
          {status === "published" && (
            <button onClick={() => window.confirm("종료하면 참가·투표가 바로 막히고, 투표 결과가 공개되고, '지난 이벤트'로 옮겨집니다. 받은 표가 있으면 결과가 공개된 뒤라 투표를 다시 열 수 없습니다. 종료할까요?") && save("ended")} className="pixel-btn px-3 py-1.5 text-sm">🏁 종료</button>
          )}
          {status === "published" && (
            <button onClick={() => window.confirm("임시 저장으로 돌리면 목록에서 숨겨집니다. 계속할까요?") && save("draft")} className="text-xs text-dim underline">발행 취소</button>
          )}
          {status === "draft" && (
            <button
              onClick={() => window.confirm("이 임시 저장 이벤트를 지울까요? 되돌릴 수 없습니다.") && removeEvent()}
              className="text-xs text-red-500 hover:underline"
            >
              삭제
            </button>
          )}
        </div>
      </div>

      {f.vote && <AdminTally tally={data.tally} total={data.total_votes} onRefresh={() => load(false)} />}

      <div className="pixel-panel p-4">
        <h2 className="font-pixel font-bold mb-3">📝 기본 정보</h2>
        <div className="grid grid-cols-1 sm:grid-cols-[80px_1fr] gap-3 text-sm">
          <label className="flex flex-col gap-1">
            <span className="text-xs text-dim">아이콘</span>
            <input value={form.emoji} onChange={(e) => set("emoji", e.target.value.slice(0, 8))} className="pixel-input px-3 py-2 text-sm text-center" />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-xs text-dim">제목</span>
            <input value={form.title} onChange={(e) => set("title", e.target.value.slice(0, 60))} className="pixel-input px-3 py-2 text-sm" />
          </label>
          <label className="flex flex-col gap-1 sm:col-span-2">
            <span className="text-xs text-dim">한 줄 소개 (목록 카드에 표시, 200자)</span>
            <input value={form.summary} onChange={(e) => set("summary", e.target.value.slice(0, 200))} className="pixel-input px-3 py-2 text-sm" />
          </label>
          <label className="flex flex-col gap-1 sm:col-span-2">
            <span className="text-xs text-dim">공지 본문 (이벤트 페이지 맨 위에 그대로 보여요. 단톡 공지를 붙여 넣어도 돼요, 3000자)</span>
            <textarea value={form.notice} onChange={(e) => set("notice", e.target.value)} rows={8} maxLength={3000} className="pixel-input px-3 py-2 text-sm" />
          </label>
          <label className="flex flex-col gap-1 sm:col-span-2">
            <span className="text-xs text-dim">규칙 (한 줄에 하나. 켠 기능의 기본 규칙은 자동으로 뒤에 붙어요)</span>
            <textarea value={form.rules} onChange={(e) => set("rules", e.target.value)} rows={5} maxLength={3000} className="pixel-input px-3 py-2 text-sm" />
          </label>
        </div>
      </div>

      <div className="pixel-panel p-4">
        <h2 className="font-pixel font-bold mb-1">🖼️ 공지 사진</h2>
        <p className="text-xs text-dim mb-3">포스터나 진행 상황 사진을 올리면 이벤트 페이지 공지 아래에 보여요. 올리면 바로 저장됩니다(아래 &lsquo;💾 저장&rsquo; 버튼과 따로).</p>
        <NoticePhotoAdmin
          photos={data.notice_photos ?? []}
          url={eventsApi.of(eventKey).photoUrl}
          add={(blob, caption) => eventsApi.admin.photos(eventKey).addNoticePhoto(pw, blob, caption)}
          update={(id, caption) => eventsApi.admin.photos(eventKey).updateNoticePhoto(pw, id, caption)}
          remove={(id) => eventsApi.admin.photos(eventKey).removeNoticePhoto(pw, id)}
        />
      </div>

      <div className="pixel-panel p-4">
        <h2 className="font-pixel font-bold mb-1">🧩 기능</h2>
        <p className="text-xs text-dim mb-3">이미지 제출과 참가비는 팀 참가가, 투표는 이미지 제출이 켜져 있어야 고를 수 있어요. 모두 끄면 공지만 있는 이벤트 페이지가 됩니다.</p>
        <div className="grid gap-2 text-sm">
          {(Object.keys(FEATURE_LABEL) as (keyof ContestFeatures)[]).map((k) => (
            <label key={k} className={`flex items-center gap-2 ${featureBlocked(f, k) ? "opacity-50" : ""}`}>
              <input
                type="checkbox"
                checked={f[k]}
                disabled={featureBlocked(f, k)}
                onChange={(e) => set("features", cleanFeatures({ ...f, [k]: e.target.checked }))}
              />
              {FEATURE_LABEL[k]}
            </label>
          ))}
        </div>
      </div>

      <div className="pixel-panel p-4">
        <h2 className="font-pixel font-bold mb-1">📅 일정 · 상품</h2>
        <p className="text-xs text-dim mb-3">일정은 달력에서 날짜를, 옆에서 시·분을 고르면 돼요. 모든 시각은 한국 시간입니다.</p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm mb-3">
          {([
            ["team_deadline", "팀 신청 마감", "이 시각까지 새 팀을 만들거나 팀에 들어갈 수 있어요.", f.teams],
            ["submit_deadline", "이미지 제출 · 팀 구성 마감", "이 시각까지 팀장이 이미지를 올려요.", f.teams],
            ["vote_open", "투표 시작", "이 시각부터 길드원이 투표할 수 있어요.", f.vote],
            ["vote_close", "투표 마감 (이 시각 포함)", "이 시각이 지나면 득표수와 순위가 모두에게 공개돼요.", f.vote],
          ] as const).filter(([, , , on]) => on).map(([k, label, hint]) => (
            <DateTimeField key={k} label={label} hint={hint} value={form[k]} onChange={(v) => set(k, v)} />
          ))}
        </div>
        <div className="mb-3"><ScheduleWarnings items={scheduleWarnings(form, { teams: f.teams, vote: f.vote })} /></div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
          {([
            ["team_min", "팀 최소 인원", f.teams],
            ["first_prize", "1등 상품 (비우면 숨김)", true],
            ["entry_fee", "팀당 참가비 개수 (2등 60% · 3등 40%로 나눔)", f.fee],
            ["host_label", "주최 · 운영진 이름", true],
          ] as const).filter(([, , on]) => on).map(([k, label]) => (
            <label key={k} className="flex flex-col gap-1">
              <span className="text-xs text-dim">{label}</span>
              <input value={form[k]} onChange={(e) => set(k, e.target.value)} className="pixel-input px-3 py-2 text-sm" />
            </label>
          ))}
          {f.teams && (
            <label className="flex flex-col gap-1 sm:col-span-2">
              <span className="text-xs text-dim">운영진(참가 불가) 게임 닉네임 — 쉼표로 구분</span>
              <input value={form.organizers} onChange={(e) => set("organizers", e.target.value)} className="pixel-input px-3 py-2 text-sm" />
            </label>
          )}
          {f.fee && (
            <label className="flex flex-col gap-1 sm:col-span-2">
              <span className="text-xs text-dim">참가비 내는 방법 (규칙 · 팀장 화면에 표시, 300자)</span>
              <textarea value={form.fee_note} onChange={(e) => set("fee_note", e.target.value)} rows={2} maxLength={300} className="pixel-input px-3 py-2 text-sm" />
            </label>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button onClick={() => save()} className="pixel-btn px-4 py-2 text-sm">💾 저장</button>
        {saved && <span className="text-sm text-maple">저장했어요 — {STATUS_LABEL[status]} 상태{status === "published" ? "라 바로 보입니다" : ""}.</span>}
        <ErrorText text={error} />
      </div>

      {f.teams && (
        <div className="pixel-panel p-4">
          <h2 className="font-pixel font-bold mb-1">👥 팀 ({data.teams.length})</h2>
          {f.fee && <p className="text-xs text-dim mb-3">모인 참가비 {data.prize.pool}개 → 2등 {data.prize.second}개 · 3등 {data.prize.third}개</p>}
          {data.teams.length === 0 ? <p className="text-sm text-dim">아직 팀이 없어요.</p> : (
            <div className="space-y-2">
              {data.teams.map((t) => (
                <div key={t.id} className="pixel-card p-3 text-sm flex flex-wrap items-center gap-x-4 gap-y-2">
                  <span className="text-ink font-semibold">{t.name}</span>
                  <span className="text-dim">{t.members.join(", ")} ({t.size}명)</span>
                  <code className="font-mono text-xs text-dim">{t.invite_code}</code>
                  {f.fee && (
                    <label className="flex items-center gap-1 text-xs">
                      <input type="checkbox" checked={!!t.fee_paid} onChange={(e) => run(() => eventsApi.admin.team(pw, eventKey, t.id, "fee_paid", e.target.checked))} />
                      참가비 받음
                    </label>
                  )}
                  {f.image && (t.has_image ? (
                    <>
                      <AdminTeamImage base={`/api/guild-contests/admin/${encodeURIComponent(eventKey)}`} pw={pw} teamId={t.id} name={t.name} />
                      <button
                        onClick={() => window.confirm(`${t.name} 팀 이미지를 초기화할까요? 받은 표도 지워집니다.`) && run(() => eventsApi.admin.team(pw, eventKey, t.id, "reset_image"))}
                        className="text-xs text-dim hover:text-red-500 underline"
                      >
                        이미지 초기화
                      </button>
                    </>
                  ) : <span className="text-xs text-dim">이미지 없음</span>)}
                  <button
                    onClick={() => window.confirm(`${t.name} 팀을 삭제할까요?`) && run(() => eventsApi.admin.team(pw, eventKey, t.id, "delete"))}
                    className="text-xs text-red-500 hover:underline ml-auto"
                  >
                    팀 삭제
                  </button>
                  {f.image && <AdminTitle saved={t.title} save={(v) => run(() => eventsApi.admin.team(pw, eventKey, t.id, "title", v))} />}
                </div>
              ))}
            </div>
          )}
          {f.teams && (
            <>
              <h3 className="font-pixel font-bold mt-4 mb-1 text-sm">🔗 닉네임 연결 ({data.people.length})</h3>
              <p className="text-xs text-dim mb-2">참가자가 디스코드로 로그인한 뒤 참가자 공간의 &lsquo;1. 게임 닉네임 연결&rsquo;을 하면 여기에 생겨요. 게임 닉네임 · 디스코드 이름 · 소속 팀 순서로 보이고, 팀을 만들거나 들어가면 &lsquo;팀 없음&rsquo;이 팀 이름으로 바뀝니다.</p>
              {data.people.length === 0 && <p className="text-sm text-dim">아직 닉네임을 등록한 사람이 없어요.</p>}
              <ul className="space-y-1 text-sm">
                {data.people.map((p) => (
                  <li key={p.user_id} className="flex flex-wrap items-center gap-3">
                    <span className="text-ink font-semibold">{p.nickname}</span>
                    <span className="text-xs text-dim">디스코드 {p.global_name || p.username || p.user_id}</span>
                    <span className="text-xs text-dim">{p.team_id ? data.teams.find((t) => t.id === p.team_id)?.name : "팀 없음"}</span>
                    <button
                      onClick={() => window.confirm(`${p.nickname} 연결을 해제할까요? 팀에서도 빠집니다.`) && run(() => eventsApi.admin.removePerson(pw, eventKey, p.user_id))}
                      className="text-xs text-dim hover:text-red-500 underline ml-auto"
                    >
                      연결 해제
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}

      {f.teams && (
        <AdminBoard posts={data.posts} base={`/api/guild-contests/admin/${encodeURIComponent(eventKey)}`} pw={pw} onChanged={() => load(false)} />
      )}

      {data.results && f.vote && (
        <div className="pixel-panel p-4">
          <h2 className="font-pixel font-bold mb-3">🏆 결과</h2>
          <ol className="space-y-1 text-sm">
            {data.results.map((r) => <li key={r.team_id}>{r.rank}위 · {r.name} · {r.votes}표</li>)}
          </ol>
        </div>
      )}
    </div>
  );
}
