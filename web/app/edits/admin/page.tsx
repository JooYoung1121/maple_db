"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import ProposalCard, { EditLines } from "@/components/ProposalCard";
import { editsApi, type AdminAction, type AdminFilter, type AdminProposal } from "@/lib/dataEdits";

const PW_KEY = "data_edits_admin_pw";
const FILTERS: [AdminFilter, string][] = [["pending", "검토 중"], ["conflict", "원본과 다름"], ["approved", "반영됨"], ["rejected", "거절"], ["reverted", "되돌림"], ["all", "전체"]];
const EMPTY: Partial<Record<AdminFilter, string>> = { pending: "검토할 제안이 없습니다.", conflict: "원본과 달라진 수정이 없습니다." };

export default function EditsAdminPage() {
  const [pw, setPw] = useState("");
  const [authed, setAuthed] = useState(false);
  const [filter, setFilter] = useState<AdminFilter>("pending");
  const [rows, setRows] = useState<AdminProposal[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [error, setError] = useState("");
  const latest = useRef(0);

  const load = useCallback(async (password: string, status: AdminFilter) => {
    const turn = ++latest.current;
    setError("");
    try {
      const d = await editsApi.admin.list(password, status);
      if (turn !== latest.current) return;
      setRows(d.proposals); setCounts(d.counts); setAuthed(true); setFilter(status);
      try { sessionStorage.setItem(PW_KEY, password); } catch { /* 저장 불가 환경 */ }
    } catch (e) {
      if (turn === latest.current) setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    let saved = "";
    try { saved = sessionStorage.getItem(PW_KEY) || ""; } catch { /* 저장 불가 환경 */ }
    if (saved) { setPw(saved); load(saved, "pending"); }
  }, [load]);

  return (
    <div className="max-w-3xl mx-auto space-y-4">
      <header>
        <Link href="/edits" className="text-sm text-maple underline">← 데이터 수정 제안</Link>
        <h1 className="mt-2 font-pixel text-2xl font-bold text-ink">✅ 수정 제안 승인</h1>
      </header>
      <div className="pixel-panel p-4 flex flex-wrap items-center gap-2">
        <input type="password" value={pw} onChange={(e) => setPw(e.target.value)} onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && load(pw, filter)}
          aria-label="관리자 비밀번호" autoComplete="current-password" placeholder="관리자 비밀번호" className="pixel-input px-3 text-base sm:text-sm min-h-11 min-w-0 flex-1 sm:flex-none sm:w-56" />
        <button type="button" onClick={() => load(pw, filter)} className="pixel-btn px-4 min-h-11 text-sm">확인</button>
      </div>
      {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {authed && (
        <>
          <div className="flex flex-wrap gap-2" role="group" aria-label="제안 상태">
            {FILTERS.map(([key, label]) => (
              <button key={key} type="button" aria-pressed={filter === key} onClick={() => load(pw, key)}
                className={`pixel-card px-3 min-h-11 text-sm ${filter === key ? "text-maple font-semibold" : "text-dim"}`}>
                {label}{counts[key] ? ` ${counts[key]}` : ""}
              </button>
            ))}
          </div>
          {rows.length === 0 && <p className="text-sm text-dim">{EMPTY[filter] ?? "해당하는 제안이 없습니다."}</p>}
          {rows.map((p) => <Review key={p.id} p={p} pw={pw} onDone={() => load(pw, filter)} />)}
        </>
      )}
    </div>
  );
}

function Review({ p, pw, onDone }: { p: AdminProposal; pw: string; onDone: () => Promise<void> }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const act = async (action: AdminAction, ask?: string) => {
    if (ask && !window.confirm(ask)) return;
    setBusy(true); setError("");
    try { await editsApi.admin.decide(pw, p.id, action, note); await onDone(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };
  const warnings = [...p.warnings, ...(p.stale ? ["제안한 뒤 사이트 값이 바뀌어 승인할 수 없습니다. 거절하고 다시 제안받아 주세요."] : [])];

  return (
    <ProposalCard p={p} by={p.client_name ? `${p.author} (${p.client_name})` : p.author}>
      {p.status === "pending" && warnings.length > 0 && (
        <ul className="list-disc space-y-1 pl-5 text-sm text-red-700 dark:text-red-300">{warnings.map((w) => <li key={w}>{w}</li>)}</ul>
      )}
      {p.has_image && <AdminImage id={p.id} pw={pw} />}
      {p.conflict && (
        <div className="space-y-2 text-sm">
          <p>승인한 뒤 배포에서 원본 값이 바뀌었습니다. 지금은 원본이 보입니다.</p>
          <EditLines lines={p.conflict_lines ?? []} />
        </div>
      )}
      {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {(p.status === "pending" || p.status === "approved") && (
        <div className="flex flex-wrap items-center gap-2">
          {p.status === "pending" ? (
            <>
              <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={300} aria-label="제안한 사람에게 남길 말" placeholder="남길 말 (선택)" className="pixel-input min-w-0 flex-1 basis-full sm:basis-40 px-3 min-h-11 text-base sm:text-sm" />
              <button type="button" disabled={busy || p.stale} onClick={() => act("approve")} className="pixel-btn px-5 min-h-11 text-sm disabled:opacity-50">승인하고 반영</button>
              <button type="button" disabled={busy} onClick={() => act("reject")} className="pixel-card px-4 min-h-11 text-sm">거절</button>
            </>
          ) : (
            <>
              {p.conflict && <button type="button" disabled={busy} onClick={() => act("reapply", "원본 대신 이 제안의 값을 다시 보일까요?")} className="pixel-btn px-4 min-h-11 text-sm">제안 값으로 다시 반영</button>}
              <button type="button" disabled={busy} onClick={() => act("revert", p.conflict ? "이 제안을 버리고 원본 값을 쓸까요?" : "이 수정을 되돌릴까요?")} className="pixel-card px-4 min-h-11 text-sm">{p.conflict ? "원본 값 쓰기" : "되돌리기"}</button>
            </>
          )}
        </div>
      )}
    </ProposalCard>
  );
}

function AdminImage({ id, pw }: { id: number; pw: string }) {
  const [src, setSrc] = useState("");
  const [error, setError] = useState("");
  useEffect(() => () => { if (src) URL.revokeObjectURL(src); }, [src]);
  if (src) {
    // eslint-disable-next-line @next/next/no-img-element
    return <a href={src} target="_blank" rel="noreferrer"><img src={src} alt="근거 사진" className="max-h-[70vh] max-w-full object-contain" /></a>;
  }
  return (
    <div className="text-sm">
      <button type="button" onClick={() => editsApi.admin.image(pw, id).then((b) => setSrc(URL.createObjectURL(b))).catch((e) => setError((e as Error).message))} className="min-h-11 text-maple underline">근거 사진 보기</button>
      {error && <span role="alert" className="ml-2 text-red-600 dark:text-red-400">{error}</span>}
    </div>
  );
}
