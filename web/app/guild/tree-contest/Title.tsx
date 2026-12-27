"use client";

import { useEffect, useState } from "react";
import { TITLE_MAX } from "@/lib/treeContest";

/** 작품 제목 표시 — 제목이 없거나 아직 볼 수 없으면 아무것도 그리지 않는다 */
export function WorkTitle({ title, className = "text-sm text-maple" }: { title?: string; className?: string }) {
  if (!title) return null;
  return <span className={`block ${className} [overflow-wrap:anywhere]`}>「{title}」</span>;
}

/** 팀장 제목 칸의 상태. 저장된 값이 바뀌면(저장 · 새로고침) 칸도 맞춘다 */
export function useTitleDraft(saved = "") {
  const [draft, setDraft] = useState(saved);
  useEffect(() => { setDraft(saved); }, [saved]);
  return { draft, setDraft, saved, changed: draft.trim() !== saved };
}

export function TitleField({ title, label, note, save }: {
  title: ReturnType<typeof useTitleDraft>;
  label: string;
  note?: string;
  save: (value: string) => Promise<unknown>;
}) {
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    if (busy || !title.changed) return;
    setBusy(true);
    try { await save(title.draft.trim()); } finally { setBusy(false); }
  };
  return (
    <div className="min-w-0 w-full">
      <label className="block">
        <span className="block text-xs text-dim mb-1">{label}</span>
        <span className="flex gap-2">
          <input
            value={title.draft}
            onChange={(e) => title.setDraft(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && submit()}
            maxLength={TITLE_MAX}
            placeholder="비워 두면 팀 이름만 보여요"
            className="pixel-input px-3 py-2 text-sm flex-1 min-w-0"
          />
          <button type="button" onClick={submit} disabled={busy || !title.changed} className="pixel-btn px-3 py-2 text-sm shrink-0 disabled:opacity-50">
            {busy ? "저장 중…" : !title.changed && title.saved ? "저장됨" : "제목 저장"}
          </button>
        </span>
      </label>
      {note && <p className="text-xs text-dim mt-1">{note}</p>}
    </div>
  );
}

/** 관리자 화면 — 마감 뒤에도 고칠 수 있다 */
export function AdminTitle({ saved, save }: { saved?: string; save: (value: string) => Promise<unknown> }) {
  const title = useTitleDraft(saved);
  return <TitleField title={title} label="작품 제목" save={save} />;
}
