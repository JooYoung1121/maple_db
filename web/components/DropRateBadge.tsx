/**
 * 드랍률 출처 배지 — 수치 옆에 출처 신뢰도를 표기한다.
 * - official:  공식 패치노트에 드랍 몹으로 명시 (확률은 미공개)
 * - community: 커뮤니티 실측 검증 (몬스터북·툴팁 스크린샷)
 * - mapledb:   메랜DB(mapledb.kr) 2024 스냅샷 동기화 값
 * - matip:     메팁 옛날 메이플 DB(matip.kr/com/db) 드롭 테이블 값 (2026-10 수집)
 * - itshim:    메랜닷컴(maple-land.itshim.dev) 드롭 목록 — 드롭 정보가 없던 몹에만 채움 (2026-12 수집)
 * - maplekibun: 옛메 블로그 드롭 목록 — 확률은 다른 자료보다 수십 배 높아 표시하지 않음 (2026-12-27)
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
    title: "옛메이플 블로그의 드롭 목록 — 적힌 확률이 다른 자료보다 수십 배 높아 숫자는 표시하지 않습니다",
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
        <p>메이플랜드는 드롭 확률을 공개하지 않습니다. 모든 숫자는 외부 자료의 참고값이며, 두 자료가 2배 넘게 다르면 범위로 적습니다.</p>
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

export interface DropRateInfo {
  drop_rate: number | null;
  drop_rate_source?: string | null;
  matip_rate?: number | null;
  /** 메랜DB와 메팁 값이 2배 넘게 다를 때만 채워진다 */
  rate_min?: number | null;
  rate_max?: number | null;
  /** 공식 패치로 드롭률이 바뀌었지만 새 수치가 공개되지 않은 항목 */
  patch_note?: { date: string; text: string; url: string } | null;
}

export function dropRateText(info: DropRateInfo) {
  if (info.rate_min != null && info.rate_max != null) return `${formatDropRate(info.rate_min)} ~ ${formatDropRate(info.rate_max)}`;
  return info.drop_rate != null ? formatDropRate(info.drop_rate) : "확률 미상";
}

/** 확률 · 출처 · 패치 변경 표시를 한 번에 그린다 */
export function DropRateValue({ info }: { info: DropRateInfo }) {
  const ranged = info.rate_min != null;
  const { drop_rate: rate, drop_rate_source: source, matip_rate: matip, patch_note: note } = info;
  return (
    <>
      <span>{dropRateText(info)}</span>
      <DropRateBadge source={source} />
      {ranged && <DropRateBadge source="matip" />}
      {!ranged && source === "mapledb" && rate != null && matip != null && Math.abs(rate - matip) >= 1e-9 && (
        <span className="ml-1 text-[10px] text-dim" title="메팁 옛날 메이플 DB 드롭 테이블 값 — 표시값과 다릅니다">메팁 {formatDropRate(matip)}</span>
      )}
      {note && (
        <span title={`${note.date} 패치: ${note.text} — 현재 수치 미공개`} className="ml-1 inline-flex border border-red-600/60 px-1 py-0.5 align-middle text-[10px] leading-none text-red-700 dark:text-red-300">
          패치로 변경됨
        </span>
      )}
    </>
  );
}

/** 목록 위에 한 번만 보여주는 패치 변경 안내 (휴대폰에서는 배지 설명을 볼 수 없다) */
export function DropPatchNotes({ rows }: { rows: Pick<DropRateInfo, "patch_note">[] }) {
  const notes = [...new Map(rows.flatMap((r) => (r.patch_note ? [[r.patch_note.text, r.patch_note] as const] : []))).values()];
  if (!notes.length) return null;
  return (
    <div className="mb-2 text-[11px] leading-relaxed text-dim">
      <p>※ 「패치로 변경됨」 항목의 숫자는 패치 전 자료입니다. 현재 수치는 공개되지 않았습니다.</p>
      <ul>
        {notes.map((n) => (
          <li key={n.text}>· {n.date} <a href={n.url} target="_blank" rel="noreferrer" className="text-maple underline">{n.text}</a></li>
        ))}
      </ul>
    </div>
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
  if (!(rate >= 0 && rate <= 1)) return "단위 확인 필요";
  const percent = rate * 100;
  // 0.0002% 가 0.00% 로 보이지 않게 1% 미만은 유효숫자 3자리로 적는다
  return `${percent >= 1 ? Number(percent.toFixed(2)) : Number(percent.toPrecision(3))}%`;
}
