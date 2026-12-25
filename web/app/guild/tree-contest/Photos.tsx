"use client";

import { useEffect, useState } from "react";
import { CAPTION_MAX, fetchAdminTeamImage, shrinkImage, type NoticePhoto } from "@/lib/treeContest";

export const POST_PHOTO_MAX = 3; // 글 하나에 붙이는 사진 (서버 tc.POST_PHOTO_MAX와 같게)

/** 사진 썸네일 줄 — 누르면 크게 본다 */
export function PhotoStrip({ ids, url, captions, big = false }: {
  ids: number[];
  url: (id: number) => string;
  captions?: Record<number, string>;
  big?: boolean;
}) {
  const [open, setOpen] = useState<number | null>(null);
  useEffect(() => {
    if (open === null) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);
  if (ids.length === 0) return null;
  // 공지 사진이 1장이면 크게(포스터), 여러 장이면 바둑판 — 누르면 원본 비율로 크게 본다
  const single = big && ids.length === 1;
  const grid = single ? "grid-cols-1" : big ? "grid-cols-2 sm:grid-cols-3" : "grid-cols-3 max-w-md";
  const imgCls = single ? "max-h-[60vh] object-contain bg-surface" : big ? "aspect-[3/4] object-cover" : "aspect-square object-cover";
  return (
    <>
      <div className={`grid gap-2 mt-2 ${grid}`}>
        {ids.map((id) => (
          <figure key={id} className="min-w-0">
            <button onClick={() => setOpen(id)} className="block w-full pixel-card overflow-hidden" aria-label="사진 크게 보기">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={url(id)}
                alt={captions?.[id] || "첨부 사진"}
                loading="lazy"
                className={`w-full ${imgCls}`}
              />
            </button>
            {captions?.[id] && <figcaption className="text-xs text-dim mt-1 break-words">{captions[id]}</figcaption>}
          </figure>
        ))}
      </div>
      {open !== null && (
        <div
          role="dialog"
          aria-modal="true"
          onClick={() => setOpen(null)}
          className="fixed inset-0 z-50 bg-black/80 flex flex-col items-center justify-center p-3 cursor-zoom-out"
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={url(open)} alt={captions?.[open] || "첨부 사진"} className="max-w-full max-h-[85vh] object-contain" />
          {captions?.[open] && <p className="text-sm text-white mt-2 text-center">{captions[open]}</p>}
          <p className="text-xs text-white/70 mt-2">화면을 누르면 닫혀요</p>
        </div>
      )}
    </>
  );
}

/** 공지 사진 갤러리(포스터 · 진행 사진) */
export function NoticePhotos({ photos, url }: { photos?: NoticePhoto[]; url: (id: number) => string }) {
  if (!photos?.length) return null;
  const captions = Object.fromEntries(photos.map((p) => [p.id, p.caption]));
  return <PhotoStrip ids={photos.map((p) => p.id)} url={url} captions={captions} big />;
}

/** 글쓰기 칸 아래 사진 고르기 — 고르면 바로 줄여서 올리고 번호를 모은다 */
export function usePhotoPicker(upload: (blob: Blob) => Promise<{ id: number }>) {
  const [ids, setIds] = useState<number[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const add = async (files: FileList | null) => {
    if (!files?.length) return;
    setError(null);
    const room = POST_PHOTO_MAX - ids.length;
    const list = Array.from(files).slice(0, Math.max(0, room));
    if (files.length > room) setError(`사진은 글 하나에 ${POST_PHOTO_MAX}장까지예요.`);
    setBusy(true);
    try {
      for (const f of list) {
        const blob = await shrinkImage(f, 1600, 0.85);
        const { id } = await upload(blob);
        setIds((prev) => [...prev, id]);
      }
    } catch (e) {
      setError(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  };
  return {
    ids,
    busy,
    error,
    add,
    remove: (id: number) => setIds((prev) => prev.filter((x) => x !== id)),
    reset: () => { setIds([]); setError(null); },
  };
}

export type PhotoPicker = ReturnType<typeof usePhotoPicker>;

export function PhotoPickerRow({ picker, url }: { picker: PhotoPicker; url: (id: number) => string }) {
  const full = picker.ids.length >= POST_PHOTO_MAX;
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        {picker.ids.map((id) => (
          <div key={id} className="relative w-14 h-14 pixel-card overflow-hidden">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={url(id)} alt="고른 사진" className="w-full h-full object-cover" />
            <button
              onClick={() => picker.remove(id)}
              className="absolute top-0 right-0 bg-black/70 text-white text-[11px] leading-none px-1.5 py-1"
              aria-label="사진 빼기"
            >
              ×
            </button>
          </div>
        ))}
        <label className={`pixel-btn px-3 py-1.5 text-xs ${full || picker.busy ? "opacity-50 pointer-events-none" : "cursor-pointer"}`}>
          {picker.busy ? "올리는 중…" : `📷 사진 (${picker.ids.length}/${POST_PHOTO_MAX})`}
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            multiple
            disabled={full || picker.busy}
            onChange={(e) => { picker.add(e.target.files); e.target.value = ""; }}
            className="sr-only"
          />
        </label>
      </div>
      {picker.error && <p className="text-xs text-red-500 mt-1">{picker.error}</p>}
    </div>
  );
}

/** 관리자: 공지 사진 올리기 · 설명 고치기 · 지우기 */
export function NoticePhotoAdmin({ photos, url, add, update, remove }: {
  photos: NoticePhoto[];
  url: (id: number) => string;
  add: (blob: Blob, caption: string) => Promise<NoticePhoto[]>;
  update: (id: number, caption: string) => Promise<NoticePhoto[]>;
  remove: (id: number) => Promise<NoticePhoto[]>;
}) {
  const [list, setList] = useState(photos);
  const [caption, setCaption] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => setList(photos), [photos]);

  const run = async (fn: () => Promise<NoticePhoto[]>) => {
    setBusy(true);
    setError(null);
    try {
      setList(await fn());
      return true;
    } catch (e) {
      setError(String((e as Error).message));
      return false;
    } finally {
      setBusy(false);
    }
  };
  const pick = async (files: FileList | null) => {
    if (!files?.length) return;
    for (const f of Array.from(files)) {
      // 포스터는 글씨가 보이도록 조금 크게 둔다
      const ok = await run(async () => add(await shrinkImage(f, 2400, 0.9), caption.trim()));
      if (!ok) return;
    }
    setCaption("");
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-col sm:flex-row gap-2">
        <input
          value={caption}
          onChange={(e) => setCaption(e.target.value.slice(0, CAPTION_MAX))}
          placeholder="사진 설명 (선택) 예: 공식 포스터 · 1일차 진행 상황"
          className="pixel-input px-3 py-2 text-sm flex-1"
        />
        <label className={`pixel-btn px-4 py-2 text-sm text-center ${busy ? "opacity-50 pointer-events-none" : "cursor-pointer"}`}>
          {busy ? "올리는 중…" : "📷 사진 올리기"}
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            multiple
            disabled={busy}
            onChange={(e) => { pick(e.target.files); e.target.value = ""; }}
            className="sr-only"
          />
        </label>
      </div>
      <p className="text-xs text-dim">올리면 바로 공지 아래에 보여요(최대 20장). 큰 사진은 자동으로 줄여서 올립니다.</p>
      {error && <p className="text-sm text-red-500">{error}</p>}
      {list.length > 0 && (
        <ul className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {list.map((p) => (
            <li key={p.id} className="pixel-card p-2 space-y-1.5">
              <a href={url(p.id)} target="_blank" rel="noreferrer" className="block">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={url(p.id)} alt={p.caption || "공지 사진"} className="w-full aspect-square object-cover" />
              </a>
              <CaptionEdit
                value={p.caption}
                disabled={busy}
                onSave={(v) => run(() => update(p.id, v))}
              />
              <button
                onClick={() => window.confirm("이 사진을 공지에서 지울까요?") && run(() => remove(p.id))}
                disabled={busy}
                className="text-xs text-dim hover:text-red-500"
              >
                삭제
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function CaptionEdit({ value, disabled, onSave }: { value: string; disabled: boolean; onSave: (v: string) => void }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  const dirty = text.trim() !== value;
  return (
    <div className="flex gap-1">
      <input
        value={text}
        onChange={(e) => setText(e.target.value.slice(0, CAPTION_MAX))}
        onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && dirty && onSave(text.trim())}
        placeholder="설명"
        className="pixel-input px-2 py-1 text-xs flex-1 min-w-0"
      />
      {dirty && (
        <button onClick={() => onSave(text.trim())} disabled={disabled} className="pixel-btn px-2 py-1 text-xs">저장</button>
      )}
    </div>
  );
}

/** 관리자: 팀이 낸 이미지 보기(투표 시작 전에도 가능) */
export function AdminTeamImage({ base, pw, teamId, name }: { base: string; pw: string; teamId: number; name: string }) {
  const [url, setUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  const open = async () => {
    setBusy(true);
    try {
      setUrl(URL.createObjectURL(await fetchAdminTeamImage(base, pw, teamId)));
    } catch (e) {
      window.alert(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <button onClick={open} disabled={busy} className="text-xs text-maple underline disabled:opacity-50">
        {busy ? "여는 중…" : "이미지 보기"}
      </button>
      {url && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`${name} 팀 이미지`}
          onClick={() => setUrl(null)}
          className="fixed inset-0 z-50 bg-black/80 flex flex-col items-center justify-center p-3 cursor-zoom-out"
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={url} alt={`${name} 팀 이미지`} className="max-w-full max-h-[85vh] object-contain" />
          <p className="text-xs text-white/70 mt-2">화면을 누르면 닫혀요</p>
        </div>
      )}
    </>
  );
}
