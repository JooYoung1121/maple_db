import { fmt, HuntSummary as Summary } from "@/lib/huntLedger";

export default function HuntSummary({ value: s }: { value: Summary }) {
  const bars = [
    { label: "직접 획득 메소", value: s.meso, color: "bg-slime" },
    { label: "전리품 판매대금", value: s.sales, color: "bg-skill" },
    { label: "물약 소비 원가", value: 0 - s.potion_cost, color: "bg-mush" },
    { label: "수수료·기타 비용", value: 0 - (s.fees + s.other_cost), color: "bg-mush" },
  ];
  const max = Math.max(1, ...bars.map(b => Math.abs(b.value)));
  return <section className="pixel-panel space-y-5 p-5" aria-label="사냥 정산 결과">
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <h3 className="font-pixel text-lg">이번 사냥의 정산</h3>
      <span className="text-xs text-dim">직접 획득 + 판매대금 − 소비 원가 − 수수료 − 기타 비용</span>
    </div>
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {[
        ["경험치 증감", s.exp, "EXP"], ["시간당 경험치", s.exp_per_hour, "EXP/h"],
        ["미판매 제외 순수익", s.net, "메소"], ["시간당 순수익", s.net_per_hour, "메소/h"],
      ].map(([label, amount, unit]) => <div key={String(label)} className="bg-surface2 p-3">
        <p className="text-xs text-dim">{label}</p>
        <p className={`mt-1 break-all font-mono text-lg font-bold ${Number(amount) < 0 ? "text-mush" : "text-maple"}`}>{fmt(Number(amount))}</p>
        <p className="text-xs text-dim">{unit}</p>
      </div>)}
    </div>
    <div className="space-y-3" role="img" aria-label={bars.map(b => `${b.label} ${fmt(b.value)} 메소`).join(", ")}>
      {bars.map(b => <div key={b.label}>
        <div className="mb-1 flex justify-between gap-2 text-xs"><span>{b.label}</span><span className="font-mono">{b.value > 0 ? "+" : ""}{fmt(b.value)}</span></div>
        <div className="h-3 bg-surface2"><div className={`h-full ${b.color}`} style={{ width: `${Math.abs(b.value) / max * 100}%` }} /></div>
      </div>)}
    </div>
    <div className="grid gap-3 border-t border-edge pt-4 text-sm sm:grid-cols-3">
      <div><p className="text-dim">미판매 전리품 상점 가치</p><b>{fmt(s.remaining_npc)} 메소</b></div>
      <div><p className="text-dim">남은 전리품 처분 시 예상</p><b className="text-maple">{fmt(s.total_with_npc)} 메소</b></div>
      <div><p className="text-dim">전량 상점 판매 비교 기준</p><b>{fmt(s.npc_baseline)} 메소</b></div>
    </div>
    <p className="text-xs leading-relaxed text-dim">미판매 가치는 현금 수익에 포함하지 않습니다. 상점가는 DB 참고값이므로 게임 내 가격과 다르면 수정해 주세요. {s.unknown_npc > 0 && `상점가 미확인 ${fmt(s.unknown_npc)}개는 예상 가치에서 제외했습니다.`} {s.exp < 0 && "경험치가 감소했습니다. 사망 또는 입력값을 확인하세요."}</p>
  </section>;
}
