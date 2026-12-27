"use client";

import { useEffect, useRef, useState } from "react";
import type { ContestTeam } from "@/lib/treeContest";
import { WorkTitle } from "./Title";

type Display = {
  imageUrl: (teamId: number, stamp?: string | null) => string;
  label: string;
};

export function Artwork({ team, large = false, imageUrl, label }: Display & { team: ContestTeam; large?: boolean }) {
  const src = imageUrl(team.id, team.image_at);
  const [failed, setFailed] = useState<string>();
  if (failed === src) return <span className="block p-5 text-center text-sm text-dim">사진을 불러오지 못했습니다.</span>;
  return (
    <img src={src} alt={`${team.name} 팀 ${label}`} loading={large ? "eager" : "lazy"}
      onError={() => setFailed(src)}
      className={large ? "w-full max-h-[68dvh] object-contain" : "absolute inset-0 w-full h-full object-contain"} />
  );
}

// 호출 화면에서 열람 가능한 팀만 넘겨야 한다. 공개 범위가 바뀌면 열린 작품도 닫는다.
export function ArtworkViewer({ visible, zoomId, setZoomId, imageUrl, label }: Display & {
  visible: ContestTeam[];
  zoomId: number | null;
  setZoomId: (id: number | null) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const index = visible.findIndex((team) => team.id === zoomId);
  const zoom = visible[index];
  function move(step: number) {
    setZoomId(visible[(index + step + visible.length) % visible.length].id);
  }
  const showing = !!zoom;
  useEffect(() => {
    if (!showing) {
      setZoomId(null);
      return;
    }
    if (!dialog.current) return;
    const element = dialog.current;
    element.showModal();
    return () => element.close();
  }, [showing]);

  if (!zoom) return null;
  return (
    <dialog ref={dialog} aria-label={`${label} 크게 보기`}
      className="m-auto w-[94vw] max-w-5xl bg-surface text-ink rounded-lg backdrop:bg-black/80"
      onCancel={() => setZoomId(null)}
      onClick={(e) => { if (e.target === e.currentTarget) setZoomId(null); }}
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") move(-1);
        if (e.key === "ArrowRight") move(1);
      }}>
      <div className="p-3">
        <div className="flex items-center justify-between gap-2 mb-3">
          <div aria-live="polite" className="min-w-0 [overflow-wrap:anywhere]">
            <strong>{zoom.name}</strong>
            <WorkTitle title={zoom.title} />
            <p className="text-xs text-dim">{zoom.members.join(", ")}</p>
          </div>
          <button onClick={() => setZoomId(null)} className="pixel-btn shrink-0 px-3 min-h-11 text-sm">닫기</button>
        </div>
        <Artwork team={zoom} imageUrl={imageUrl} label={label} large />
        {visible.length > 1 && (
          <div className="flex justify-between items-center mt-3 text-sm">
            <button className="pixel-btn px-3 min-h-11" onClick={() => move(-1)}>← 이전</button>
            <span>{index + 1} / {visible.length}</span>
            <button className="pixel-btn px-3 min-h-11" onClick={() => move(1)}>다음 →</button>
          </div>
        )}
      </div>
    </dialog>
  );
}
