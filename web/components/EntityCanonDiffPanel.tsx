import CanonDiffInfo from "@/components/CanonDiffInfo";
import type { CanonDiffEntry } from "@/lib/canonDiffs";

export default function EntityCanonDiffPanel({ entries }: { entries: CanonDiffEntry[] }) {
  if (entries.length === 0) return null;
  // 아란처럼 메이플랜드 수치가 아직 공개되지 않은 항목은 교정됐다고 쓰지 않는다
  const pending = entries.every((entry) => entry.pending);

  return (
    <div className="mt-4 border border-amber-400/60 bg-amber-50/70 dark:bg-amber-950/20 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-pixel text-xs text-amber-700 dark:text-amber-300">{pending ? "원작 참고값" : "원작 비교 확인됨"}</span>
        {entries.map((entry) => <CanonDiffInfo key={entry.id} entry={entry} align="left" />)}
      </div>
      <p className="mt-1.5 text-xs text-dim leading-relaxed">
        {pending
          ? "메이플랜드 수치가 아직 공개되지 않아 원작 값을 보여줍니다. ⓘ를 누르면 출처를 볼 수 있습니다."
          : "이 페이지는 메이플랜드 현재값으로 교정했습니다. ⓘ를 누르면 원작 판본별 값과 근거를 볼 수 있습니다."}
      </p>
    </div>
  );
}
