import type { ContestResult } from "@/lib/treeContest";

/** 투표 중 관리자만 보는 팀별 득표수 — 화면을 같이 보는 사람에게 바로 드러나지 않게 접어 둔다 */
export function AdminTally({ tally, total, onRefresh }: {
  tally?: ContestResult[] | null;
  total: number;
  onRefresh: () => void;
}) {
  if (!tally) return null;
  return (
    <details className="pixel-panel p-4">
      <summary className="cursor-pointer min-h-11 flex items-center font-pixel font-bold">📊 중간 득표 보기</summary>
      <p className="text-xs text-dim mb-3">관리자 페이지에서만 보여요. 투표가 끝나기 전까지 순위는 바뀔 수 있습니다. 누가 투표했는지는 여기에도 나오지 않아요.</p>
      <ol className="space-y-2 text-sm">
        {tally.map((r) => (
          <li key={r.team_id} className="flex items-baseline gap-3">
            <span className="shrink-0 w-10 text-dim">{r.rank}위</span>
            <span className="min-w-0 flex-1 text-ink [overflow-wrap:anywhere]">{r.name}</span>
            <span className="shrink-0 font-pixel text-maple">{r.votes}표</span>
          </li>
        ))}
      </ol>
      <div className="mt-3 flex items-center gap-3 text-sm">
        <span className="text-dim">총 {total}표</span>
        <button onClick={onRefresh} className="pixel-btn px-3 min-h-11 text-sm">새로고침</button>
      </div>
    </details>
  );
}
