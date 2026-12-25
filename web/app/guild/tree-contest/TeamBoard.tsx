"use client";

import { POST_MAX } from "@/lib/treeContest";
import { useCallback, useEffect, useState } from "react";
import type { TeamBoard as Board } from "@/lib/treeContest";
import { PhotoPickerRow, PhotoStrip, usePhotoPicker } from "./Photos";

type BoardApi = {
  teamPosts: () => Promise<Board>;
  addTeamPost: (body: string, photoIds?: number[]) => Promise<Board>;
  deleteTeamPost: (id: number) => Promise<Board>;
  uploadPhoto: (scope: "board" | "team", blob: Blob) => Promise<{ id: number }>;
  photoUrl: (id: number) => string;
};

const POLL_MS = 30_000; // 팀원이 쓴 글을 새로고침 없이 보도록

/** 우리 팀원만 보는 게시판 — 꾸밀 계획 · 역할 · 모일 시간을 정하는 곳 */
export function TeamBoard({ api, compact = false }: { api: BoardApi; compact?: boolean }) {
  const [board, setBoard] = useState<Board | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null); // 자동 새로고침 오류 — 다음에 성공하면 사라진다
  const upload = useCallback((blob: Blob) => api.uploadPhoto("team", blob), [api]);
  const picker = usePhotoPicker(upload);

  const load = useCallback(() => {
    api.teamPosts()
      .then((b) => { setBoard(b); setLoadError(null); })
      .catch((e) => setLoadError(String(e.message)));
  }, [api]);
  useEffect(() => {
    load();
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [load]);

  const run = async (fn: () => Promise<Board>) => {
    setBusy(true);
    setError(null);
    try {
      setBoard(await fn());
      return true;
    } catch (e) {
      setError(String((e as Error).message));
      return false;
    } finally {
      setBusy(false);
    }
  };
  const submit = async () => {
    const body = text.trim();
    if ((!body && picker.ids.length === 0) || busy || picker.busy) return;
    if (await run(() => api.addTeamPost(body, picker.ids))) {
      setText("");
      picker.reset();
    }
  };

  return (
    <div className="pixel-panel p-4">
      <h2 className="font-pixel font-bold mb-1">🔒 팀 게시판</h2>
      <p className="text-xs text-dim mb-3">
        {board ? <span className="text-ink font-semibold [overflow-wrap:anywhere]">{board.team}</span> : "우리 팀"} 팀원만 보고 쓸 수 있어요. 어떻게 꾸밀지, 누가 무엇을 사 올지, 언제 모일지 정해 보세요.
      </p>
      <div className="flex flex-col gap-2 mb-3">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value.slice(0, POST_MAX))}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && !e.nativeEvent.isComposing) submit();
          }}
          rows={compact ? 2 : 3}
          placeholder="예: 꼭대기에 별, 왼쪽엔 양말 3개! 밤 10시에 크리스마스의 언덕 2채널"
          className="pixel-input px-3 py-2 text-sm"
        />
        <PhotoPickerRow picker={picker} url={api.photoUrl} />
        <div className="flex items-center gap-2">
          <button
            onClick={submit}
            disabled={busy || picker.busy || (!text.trim() && picker.ids.length === 0)}
            className="pixel-btn px-4 py-1.5 text-sm disabled:opacity-50"
          >
            쓰기
          </button>
          <span className="text-[11px] text-dim">Ctrl/⌘ + Enter로도 올라가요 · 사진은 우리 팀만 봐요</span>
        </div>
      </div>
      {(error || loadError) && <p className="text-sm text-red-500 mb-2">{error || loadError}</p>}
      {!board ? (
        <p className="text-sm text-dim">불러오는 중…</p>
      ) : board.posts.length === 0 ? (
        <p className="text-sm text-dim">아직 글이 없어요. 첫 계획을 남겨 보세요.</p>
      ) : (
        <ul className={`space-y-2 ${compact ? "max-h-72 overflow-y-auto pr-1" : ""}`}>
          {board.posts.map((p) => (
            <li key={p.id} className="text-sm border-t border-edge/40 pt-2">
              <span className="text-ink font-semibold mr-2">{p.nickname}</span>
              <span className="text-xs text-dim mr-2">{p.created_at.slice(5, 16)}</span>
              {p.mine && (
                <button
                  onClick={() => window.confirm("이 글을 지울까요?") && run(() => api.deleteTeamPost(p.id))}
                  className="text-xs text-dim hover:text-red-500"
                >
                  삭제
                </button>
              )}
              {p.body && <p className="text-ink whitespace-pre-line break-words mt-0.5">{p.body}</p>}
              <PhotoStrip ids={p.photos ?? []} url={api.photoUrl} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
