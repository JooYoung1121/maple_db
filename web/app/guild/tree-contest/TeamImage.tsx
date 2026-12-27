"use client";

import { useEffect, useRef, useState } from "react";
import { shrinkImage } from "@/lib/treeContest";

export function TeamImage({ src, alt }: { src: string; alt: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [failed, setFailed] = useState(false);
  if (failed) return (
    <button type="button" className="pixel-card px-4 min-h-11 text-sm" onClick={() => setFailed(false)}>
      사진 다시 불러오기
    </button>
  );
  return (
    <>
      <button type="button" aria-label={`${alt} 크게 보기`} onClick={() => dialog.current?.showModal()}
        className="relative block w-full bg-surface2 border border-edge">
        <img src={src} alt={alt} onError={() => setFailed(true)} className="mx-auto max-h-80 object-contain" />
        <span className="absolute bottom-2 right-2 bg-black/70 text-white text-xs px-2 py-1">⤢ 확대</span>
      </button>
      <dialog ref={dialog} aria-label={alt} className="m-auto w-[96vw] max-w-6xl bg-surface p-3 text-ink backdrop:bg-black/80"
        onClick={(e) => { if (e.currentTarget === e.target) dialog.current?.close(); }}>
        <div className="mb-2 flex items-center justify-between gap-2">
          <strong>{alt}</strong>
          <button type="button" className="pixel-btn min-h-11 px-3" onClick={() => dialog.current?.close()}>닫기</button>
        </div>
        <img src={src} alt={alt} className="w-full max-h-[74dvh] object-contain" />
      </dialog>
    </>
  );
}

export function ImageSubmission({ enough, minimum, submit }: {
  enough: boolean;
  minimum: number;
  submit: (image: Blob) => Promise<boolean>;
}) {
  const [preview, setPreview] = useState<{ url: string; blob: Blob } | null>(null);
  const [busy, setBusy] = useState<"reading" | "sending" | null>(null);
  const [error, setError] = useState("");
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview.url); }, [preview]);

  async function pick(file?: File) {
    if (!file || busy) return;
    setError("");
    setBusy("reading");
    setPreview(null);
    try {
      const blob = await shrinkImage(file);
      setPreview({ url: URL.createObjectURL(blob), blob });
    } catch {
      setError("이미지를 읽지 못했습니다. PNG, JPG 또는 WebP 사진을 다시 골라주세요.");
    } finally {
      setBusy(null);
    }
  }

  async function upload() {
    if (!preview || busy || !enough) return;
    if (!window.confirm("이 사진으로 제출할까요? 팀당 한 장만 제출할 수 있고 제출 후에는 사진과 팀 구성을 바꿀 수 없어요.")) return;
    setBusy("sending");
    setError("");
    try {
      if (await submit(preview.blob)) setPreview(null);
      else setError("제출 완료를 확인하지 못했어요. 위의 안내를 확인하세요. 선택한 사진은 유지됩니다.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-3">
      <label className="pixel-btn inline-flex items-center min-h-11 px-3 text-sm cursor-pointer focus-within:outline-2">
        {busy === "reading" ? "사진 준비 중…" : preview ? "다른 스크린샷 고르기" : "📷 스크린샷 고르기"}
        <input type="file" accept="image/png,image/jpeg,image/webp" disabled={!!busy}
          onChange={(e) => { void pick(e.target.files?.[0]); e.target.value = ""; }} className="sr-only" />
      </label>
      {!preview && !busy && <p className="text-xs text-dim">사진을 고른 뒤 미리보기에서 확인하고 제출하세요.</p>}
      {preview && <>
        <TeamImage key={preview.url} src={preview.url} alt="제출 전 미리보기" />
        <div className="flex flex-wrap gap-3">
          <button type="button" onClick={upload} disabled={!!busy || !enough} className="pixel-btn px-3 min-h-11 text-sm disabled:opacity-60">
            {busy === "sending" ? "올리는 중…" : enough ? "이 이미지로 제출 (1회)" : `${minimum}명 이상 모이면 제출할 수 있어요`}
          </button>
          <button type="button" disabled={!!busy} onClick={() => { setPreview(null); setError(""); }} className="text-sm text-dim underline min-h-11">선택 취소</button>
        </div>
      </>}
      {error && <p role="alert" className="text-sm text-mush">{error}</p>}
    </div>
  );
}
