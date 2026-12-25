/** 메랜 도감에 없는 원작 아이템 표시 */
export default function OriginalBadge({ className = "" }: { className?: string }) {
  return (
    <span title="메랜 도감에 없는 원작 아이템" className={`inline-block shrink-0 rounded border border-edge bg-surface2 px-1 text-[10px] font-semibold leading-4 text-dim ${className}`}>
      원작
    </span>
  );
}
