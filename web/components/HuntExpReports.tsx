"use client";
import { useState } from "react";
import { HUNT_EXP_REPORTS, formatReportExp } from "@/data/huntExpReports";

export default function HuntExpReports() {
  const [map, setMap] = useState("전체");
  const [mode, setMode] = useState("all");
  const [query, setQuery] = useState("");
  const maps = [...new Set(HUNT_EXP_REPORTS.map(r => r.map))];
  const rows = HUNT_EXP_REPORTS.filter(r => (map === "전체" || r.map === map) && (mode === "all" || r.mode === mode) && `${r.map} ${r.job}`.replace(/\s/g, "").includes(query.replace(/\s/g, "")));
  return <section id="exp-reports" className="pixel-panel p-4 sm:p-6 mb-6 space-y-4" aria-labelledby="exp-reports-title">
    <div><h2 id="exp-reports-title" className="font-pixel text-lg text-ink">인기 사냥터 · 솔플·파사 경험치 제보</h2>
      <p className="text-xs text-dim mt-2">원문 확인 2026-12-01 (황금사원 12-26) · {maps.length}개 사냥터 · {HUNT_EXP_REPORTS.length}개 기록</p></div>
    <p className="text-sm leading-6 text-dim">커뮤니티에서 보고한 개인 획득 경험치입니다. 공식 수치나 검증된 평균이 아니며, 아래 추천 목록의 예상 경험치와 별개입니다. 직업·레벨·버프가 다른 기록끼리는 직접 비교하지 마세요.</p>
    <div className="grid sm:grid-cols-3 gap-3">
      <label className="text-xs text-dim">사냥터<select aria-label="사냥터" className="pixel-input w-full mt-1 p-2" value={map} onChange={e => setMap(e.target.value)}><option>전체</option>{maps.map(m => <option key={m}>{m}</option>)}</select></label>
      <label className="text-xs text-dim">사냥 방식<select aria-label="사냥 방식" className="pixel-input w-full mt-1 p-2" value={mode} onChange={e => setMode(e.target.value)}><option value="all">전체</option><option value="solo">솔플</option><option value="party">파티 사냥</option></select></label>
      <label className="text-xs text-dim">사냥터·직업 검색<input className="pixel-input w-full mt-1 p-2" value={query} onChange={e => setQuery(e.target.value)} placeholder="황금사원, 판타지, 아란" /></label>
    </div>
    <p className="text-xs text-dim">이 영역의 필터는 아래 추천 레벨·직업 필터와 독립적입니다. 이용자 조사의 레벨은 작성자가 권한 구간이며 실제 측정자 전원의 레벨은 아닙니다.</p>
    {rows.length === 0 ? <p role="status" className="pixel-card p-4 text-sm">해당 조건의 경험치 제보가 없습니다. 경험치를 얻을 수 없다는 뜻은 아닙니다.</p> : <div className="grid md:grid-cols-2 gap-3">{rows.map(r => <article key={r.id} className="pixel-card p-4 space-y-2 text-sm">
      <h3 className="font-bold text-ink">{r.map} · {r.mode === "solo" ? "솔플" : "파사"}</h3>
      <p className="text-maple font-bold">분당 {formatReportExp(r)} EXP</p>
      <p className="text-xs text-dim">시간당 환산 {formatReportExp(r, 60)} EXP · 1시간 실측 아님</p>
      <dl className="text-xs leading-6"><div><dt className="inline text-dim">직업·레벨: </dt><dd className="inline">{r.job} · {r.level}</dd></div><div><dt className="inline text-dim">인원·자리: </dt><dd className="inline">{r.party}</dd></div><div><dt className="inline text-dim">버프: </dt><dd className="inline">{r.buffs}</dd></div><div><dt className="inline text-dim">스펙: </dt><dd className="inline">{r.equipment}</dd></div></dl>
      <p className="text-xs text-dim">{r.measured ? `측정 ${r.measured}` : "측정 시간 미기재"} · {r.evidence} · 게시 {r.published}</p>
      <a href={r.source} target="_blank" rel="noreferrer" className="inline-block text-xs text-maple underline">원문과 조건 확인 ↗</a>
    </article>)}</div>}
    <p className="text-xs leading-5 text-dim">이용자 조사 글은 작성자가 5명 이상에게 물어봤다고 설명하지만 사냥터별 표본 수·측정 시간·증빙은 공개하지 않았습니다. 같은 글의 파티 범위와 홀리 심볼 3인 범위는 중복될 수 있습니다. 황금사원은 2027년 1월 31일까지 열리는 이벤트 던전입니다. 버프를 임의로 제거하거나 제보들을 평균내지 않습니다.</p>
  </section>;
}
