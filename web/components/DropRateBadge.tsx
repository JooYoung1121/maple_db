/**
 * 드랍률 출처 배지 — 수치 옆에 출처 신뢰도를 표기한다.
 * - official:  공식 패치노트에 드랍 몹으로 명시 (확률은 미공개)
 * - community: 커뮤니티 실측 검증 (몬스터북·툴팁 스크린샷)
 * - mapledb:   메랜DB(mapledb.kr) 2024 스냅샷 동기화 값
 * - matip:     메팁 옛날 메이플 DB(matip.kr/com/db) 드롭 테이블 값 (2026-10 수집)
 * - itshim:    메랜닷컴(maple-land.itshim.dev) 드롭 목록 — 드롭 정보가 없던 몹에만 채움 (2026-12 수집)
 * - maplekibun: 옛메 블로그 참고값 (메랜 실측 아님 — 상이할 수 있음)
 * - event:     2026 크리스마스 이벤트 기간에만 드롭 (유저 제보 정리 영상 · 확률 미공개)
 */
const SOURCE_META: Record<string, { label: string; title: string; className: string }> = {
  official: {
    label: "공식",
    title: "공식 패치노트에 드랍 몬스터로 명시됨 — 드랍 확률은 미공개",
    className: "border-sky-600/60 text-sky-700 dark:text-sky-300",
  },
  community: {
    label: "실측",
    title: "커뮤니티 실측 검증 (몬스터북·툴팁 스크린샷)",
    className: "border-emerald-600/60 text-emerald-700 dark:text-emerald-300",
  },
  event: {
    label: "이벤트 ~1/7",
    title: "크리스마스 이벤트(2026-12-10 ~ 2027-01-07 0시) 기간에만 드롭 — 유저 제보를 모은 영상 기준, 확률은 미공개",
    className: "border-red-600/60 text-red-700 dark:text-red-300",
  },
  mapledb: {
    label: "메랜DB",
    title: "메랜DB(mapledb.kr) 2024 스냅샷 기준 드랍률",
    className: "border-maple/60 text-amber-900 dark:text-maple",
  },
  matip: {
    label: "메팁DB",
    title: "메팁 옛날 메이플 DB(matip.kr/com/db) 드롭 테이블 기준 드랍률 — 2026-10 수집",
    className: "border-maple/60 text-amber-900 dark:text-maple",
  },
  itshim: {
    label: "메랜닷컴",
    title: "메랜닷컴(maple-land.itshim.dev) 드롭 목록 기준 — 원작(GMS) 덤프 기반이라 메이플랜드 실제 값과 다를 수 있습니다 (2026-12 수집)",
    className: "border-edge text-dim",
  },
  maplekibun: {
    label: "참고",
    title: "옛메이플 커뮤니티 정리 기반 참고값 — 메이플랜드 실측치가 아닙니다",
    className: "border-edge text-dim",
  },
};

export function DropRateGuide({ sources }: { sources: (string | null | undefined)[] }) {
  const keys = Object.keys(SOURCE_META).filter((key) => sources.includes(key));
  if (!keys.length) return null;
  return (
    <details className="mb-2 text-xs text-dim">
      <summary className="cursor-pointer py-3 text-maple">드롭 정보 출처와 확률 읽는 법</summary>
      <div className="space-y-2 bg-surface2 p-3 leading-relaxed">
        <p>확률이 없는 항목은 0%를 뜻하지 않습니다. ‘미확인’은 해당 몬스터가 아이템을 드롭하는지 추가 확인이 필요하다는 뜻입니다.</p>
        {keys.map((key) => <p key={key}><DropRateBadge source={key} /> {SOURCE_META[key].title}</p>)}
      </div>
    </details>
  );
}

export default function DropRateBadge({ source }: { source: string | null | undefined }) {
  if (!source) return null;
  const meta = SOURCE_META[source];
  if (!meta) return null;
  return (
    <span
      title={meta.title}
      className={`ml-1 inline-flex border px-1 py-0.5 align-middle text-[10px] leading-none ${meta.className}`}
    >
      {meta.label}
    </span>
  );
}

/** 표시 확률과 다른 출처 값이 다를 때 "메팁 x%" · "메이플기분 x%" 를 덧붙인다 (같거나 값이 없으면 생략).
 *  2026-10-17 척도 통일: 메랜DB·메팁 척도가 기본값이고 메이플기분 블로그 값은 참고로만 보인다. */
export function AltRateHint({ rate, source, matipRate, kibunRate }: {
  rate: number | null | undefined;
  source?: string | null;
  matipRate?: number | null;
  kibunRate?: number | null;
}) {
  if (source === "event") return null; // 원작 표의 확률은 이벤트 드롭과 무관하다
  const parts: { label: string; value: number; title: string }[] = [];
  const differs = (v: number | null | undefined) => v != null && (rate == null || Math.abs(rate - v) >= 1e-9);
  if (source !== "matip" && differs(matipRate)) {
    parts.push({ label: "메팁", value: matipRate as number, title: "메팁 옛날 메이플 DB 드롭 테이블 값 — 표시값과 다릅니다" });
  }
  if (source !== "maplekibun" && differs(kibunRate)) {
    parts.push({ label: "메이플기분", value: kibunRate as number, title: "메이플기분 블로그(/892) 값 — 메랜DB·메팁과 척도가 달라 참고용" });
  }
  if (parts.length === 0) return null;
  return (
    <>
      {parts.map((p) => (
        <span key={p.label} className="ml-1 text-[10px] text-dim" title={p.title}>
          {p.label} {formatDropRate(p.value)}
        </span>
      ))}
    </>
  );
}

/** 메팁 드롭 테이블에만 있는 연결 표시 — 메랜DB·블로그·실측 어느 쪽도 확인하지 않은 행 */
export function UnverifiedBadge({ unverified }: { unverified?: number | boolean | null }) {
  if (!unverified) return null;
  return (
    <span
      title="메팁 드롭 테이블(사설 서버 SQL 출신)에만 있는 연결 — 메랜DB 2024·블로그·실측 어디에도 없어 미확인으로 둡니다"
      className="ml-1 inline-flex border border-dashed border-edge px-1 py-0.5 align-middle text-[10px] leading-none text-dim"
    >
      미확인
    </span>
  );
}

// 수량 등 다른 단위일 수 있는 원본 값은 확률로 단정하지 않는다.
export function formatDropRate(rate: number) {
  return rate >= 0 && rate <= 1 ? `${(rate * 100).toFixed(2)}%` : "단위 확인 필요";
}
