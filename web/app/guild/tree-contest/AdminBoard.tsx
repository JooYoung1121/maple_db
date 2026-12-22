"use client";

import { useState } from "react";
import { deleteAdminPost, fetchAdminBoardPhoto, type AdminPost } from "@/lib/treeContest";

/** 관리자: 참가자 게시판 글 확인 · 삭제. 팀 게시판은 팀원만 보는 곳이라 여기에 나오지 않는다. */
export function AdminBoard({ posts, base, pw, onChanged }: { posts?: AdminPost[]; base: string; pw: string; onChanged: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [photo, setPhoto] = useState<string | null>(null);
  const list = posts ?? [];

  const remove = async (id: number) => {
    if (!window.confirm("이 글과 붙은 사진을 지울까요? 되돌릴 수 없습니다.")) return;
    setBusy(true);
    setError(null);
    try {
      await deleteAdminPost(base, pw, id);
      onChanged();
    } catch (e) {
      setError(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  };
  const open = async (id: number) => {
    setError(null);
    try {
      setPhoto(URL.createObjectURL(await fetchAdminBoardPhoto(base, pw, id)));
    } catch (e) {
      setError(String((e as Error).message));
    }
  };
  const close = () => {
    if (photo) URL.revokeObjectURL(photo);
    setPhoto(null);
  };

  return (
    <div className="pixel-panel p-4">
      <h2 className="font-pixel font-bold mb-1">💬 참가자 게시판 ({list.length})</h2>
      <p className="text-xs text-dim mb-3">문제가 되는 글을 지울 수 있어요. 팀 게시판은 팀원만 볼 수 있어 여기에 나오지 않습니다.</p>
      {error && <p className="text-sm text-red-500 mb-2">{error}</p>}
      {list.length === 0 ? <p className="text-sm text-dim">아직 글이 없어요.</p> : (
        <ul className="space-y-2 max-h-96 overflow-y-auto">
          {list.map((p) => (
            <li key={p.id} className="pixel-card p-3 text-sm">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-dim">
                <span className="text-ink font-semibold">{p.nickname}</span>
                <span>{p.created_at.slice(5, 16)}</span>
                {(p.photos ?? []).map((id, i) => (
                  <button key={id} onClick={() => open(id)} className="text-maple underline">사진 {i + 1}</button>
                ))}
                <button onClick={() => remove(p.id)} disabled={busy} className="text-red-500 hover:underline ml-auto disabled:opacity-50">삭제</button>
              </div>
              {p.body && <p className="mt-1 whitespace-pre-wrap break-words">{p.body}</p>}
            </li>
          ))}
        </ul>
      )}
      {photo && (
        <div role="dialog" aria-modal="true" onClick={close} className="fixed inset-0 z-50 bg-black/80 flex flex-col items-center justify-center p-3 cursor-zoom-out">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={photo} alt="게시판 사진" className="max-w-full max-h-[85vh] object-contain" />
          <p className="text-xs text-white/70 mt-2">화면을 누르면 닫혀요</p>
        </div>
      )}
    </div>
  );
}
