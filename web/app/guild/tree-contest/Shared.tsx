"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { fmtKst, LOGIN_URL, type ContestMe, type ContestSettings, type NoticePhoto } from "@/lib/treeContest";
import { NoticePhotos } from "./Photos";

export function ContestHeader({ active }: { active: "vote" | "team" | "preview" | "guide" | "admin" }) {
  const tabs = [
    { key: "guide", href: "/guild/tree-contest/guide", label: "📖 참가 방법" },
    { key: "vote", href: "/guild/tree-contest", label: "🗳️ 투표 · 결과" },
    { key: "team", href: "/guild/tree-contest/team", label: "🎄 참가자 공간" },
    { key: "preview", href: "/guild/tree-contest/preview", label: "🎨 트리 미리보기" },
  ] as const;
  return (
    <div className="mb-5">
      <p className="text-xs text-dim font-pixel">추억길드 내부 이벤트 · FEAT 안산사람들</p>
      <h1 className="text-2xl font-bold font-pixel mb-3">🎅 크리수마쑤 E벤트 — 트리 꾸미기 콘테스트</h1>
      <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
        {tabs.map((t) => (
          <Link
            key={t.key}
            href={t.href}
            aria-current={active === t.key ? "page" : undefined}
            className={`flex min-h-11 items-center justify-center px-1.5 py-2 text-center text-xs sm:px-3 sm:text-sm ${active === t.key ? "pixel-btn" : "pixel-card font-pixel text-ink hover:text-maple"}`}
          >
            {t.label}
          </Link>
        ))}
        {active === "admin" && <span className="pixel-badge px-2 py-1 text-xs self-center">운영진 관리</span>}
      </div>
    </div>
  );
}

export function ScheduleBox({ settings }: { settings: ContestSettings }) {
  return (
    <div className="pixel-panel p-4 mb-4 grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
      <div>
        <div className="text-xs text-dim">팀 신청</div>
        <div className="text-ink font-semibold">~ {fmtKst(settings.team_deadline)}</div>
      </div>
      <div>
        <div className="text-xs text-dim">트리 이미지 제출</div>
        <div className="text-ink font-semibold">~ {fmtKst(settings.submit_deadline)}</div>
      </div>
      <div>
        <div className="text-xs text-dim">투표</div>
        <div className="text-ink font-semibold">{fmtKst(settings.vote_open)} ~ {fmtKst(settings.vote_close)}</div>
      </div>
      <div>
        <div className="text-xs text-dim">1등 상품</div>
        <div className="text-maple font-semibold">{settings.first_prize}</div>
      </div>
    </div>
  );
}

const host = (s: ContestSettings) => s.host_label || "운영진";

/** 관리자가 적은 공지 본문 + 공지 사진(포스터 · 진행 사진). 둘 다 비어 있으면 숨김. */
export function NoticeBox({ settings, photos, photoUrl }: {
  settings: ContestSettings;
  photos?: NoticePhoto[];
  photoUrl?: (id: number) => string;
}) {
  const text = settings.notice?.trim();
  const hasPhotos = !!(photos?.length && photoUrl);
  if (!text && !hasPhotos) return null;
  return (
    <div className="pixel-panel p-4 mb-4 text-sm">
      <div className="text-xs text-maple font-semibold mb-2">📣 공지</div>
      {text && <p className="whitespace-pre-wrap leading-relaxed text-ink">{settings.notice}</p>}
      {hasPhotos && <NoticePhotos photos={photos} url={photoUrl!} />}
    </div>
  );
}

export function RulesBox({ settings }: { settings: ContestSettings }) {
  return (
    <details className="pixel-panel p-4 mb-4 text-sm">
      <summary className="cursor-pointer font-pixel font-bold">📜 이벤트 규칙</summary>
      <ol className="list-decimal pl-5 mt-3 space-y-1 text-ink">
        <li>1등 상품 {settings.first_prize}는 {host(settings)}가 준비합니다.</li>
        <li>팀전으로만 진행합니다. 팀은 {settings.team_min}명 이상이고, 참가비는 팀당 시조 1개입니다. 모인 참가비는 2등 60%, 3등 40%로 나눕니다.</li>
        <li>팀 신청은 {fmtKst(settings.team_deadline)}까지입니다. {settings.fee_note}</li>
        <li>행복한 마을 트리를 꾸미고 {fmtKst(settings.submit_deadline)}까지 팀이 꾸민 트리 이미지 1장을 올립니다. 추가로 올리거나 바꿀 수 없습니다. 다른 팀 이미지는 투표가 시작되면 공개됩니다.</li>
        <li>{host(settings)}는 이벤트에 참가하지 않습니다.</li>
        <li>투표는 길드원 모두 1인 1회입니다. 자기 팀에는 투표할 수 없습니다.</li>
        <li>투표는 이 페이지에서 받습니다. 디스코드 로그인한 길드원만 투표할 수 있습니다.</li>
        <li>팀 이름과 구성원은 공개합니다.</li>
        <li>누가 어느 팀에 투표했는지는 공개하지 않습니다. 득표수는 투표가 끝난 뒤에 공개하고, 투표 중에는 운영진만 볼 수 있습니다.</li>
      </ol>
    </details>
  );
}

/** 로그인 · 길드 멤버 확인. 통과하면 null. */
export function AuthGate({ me, next }: { me: ContestMe | null; next: string }) {
  const [loginEnabled, setLoginEnabled] = useState(true);
  useEffect(() => {
    fetch("/api/auth/config")
      .then((r) => r.json())
      .then((d) => setLoginEnabled(!!d.enabled))
      .catch(() => {});
  }, []);
  if (!me) return null;
  if (!me.logged_in) {
    return (
      <div className="pixel-panel p-4 mb-4 flex items-center justify-between gap-3 flex-wrap">
        <p className="text-sm text-dim">
          🔐 참가와 투표는 <span className="text-ink font-semibold">디스코드로 길드원 확인</span>을 한 뒤에 할 수 있어요.
        </p>
        {loginEnabled ? (
          <a href={LOGIN_URL(next)} className="pixel-btn px-4 py-2 text-sm shrink-0">디스코드 로그인</a>
        ) : (
          <span className="text-xs text-dim">디스코드 로그인이 아직 설정되지 않았습니다.</span>
        )}
      </div>
    );
  }
  if (!me.guild_member) {
    return (
      <div className="pixel-panel p-4 mb-4">
        <p className="text-sm text-dim">😢 추억길드 디스코드 서버 멤버만 참가·투표할 수 있어요. 길드 디스코드에 먼저 들어와 주세요.</p>
      </div>
    );
  }
  return null;
}

/** 처음 온 사람에게 참가 방법 안내로 가는 한 줄 */
export function GuideHint() {
  return (
    <Link
      href="/guild/tree-contest/guide"
      className="pixel-panel p-3 mb-4 flex items-center justify-between gap-3 text-sm hover:text-maple"
    >
      <span>📖 처음이세요? 어디를 눌러야 하는지 <span className="font-semibold text-maple">화면으로 보는 참가 방법</span></span>
      <span aria-hidden="true">→</span>
    </Link>
  );
}

export function ErrorText({ text }: { text: string | null }) {
  if (!text) return null;
  return <p className="text-sm text-red-500 mt-2">{text}</p>;
}
