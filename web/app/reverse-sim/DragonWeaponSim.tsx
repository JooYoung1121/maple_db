"use client";

/* 드래곤 무기(리프레 모스) 제작 시뮬 — 재료 계산 · 목표 옵션까지 기대 제작 횟수 · 직접 굴려보기.
 * 레시피는 메이플랜드 아이템 도감 기준(data/dragon_weapons.json), 촉진제 규칙과 편차 모델은 가정(dragonCraft.ts). */

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { getDragonWeapons } from "@/lib/api";
import { STAT_LABEL, orderedStatEntries, gemIconUrl } from "@/lib/enhanceSim";
import {
  type DragonWeapon, type DragonWeaponData, type CraftResult,
  deviationDist, hitChance, mainStat, rollCraft,
} from "@/lib/dragonCraft";

const JOBS = ["전사", "마법사", "궁수", "도적", "해적"];

function pct(p: number): string {
  if (p <= 0) return "0%";
  if (p >= 0.9995) return "100%";
  return `${(p * 100).toLocaleString("ko-KR", { maximumFractionDigits: p < 0.01 ? 3 : 1 })}%`;
}

export default function DragonWeaponSim() {
  const [data, setData] = useState<DragonWeaponData | null>(null);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let active = true;
    setError(false);
    getDragonWeapons()
      .then((d) => { if (active) { setData(d); setError(!d.weapons?.length); } })
      .catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [retry]);
  if (error) return <div className="pixel-panel p-4 text-sm">레시피를 불러오지 못했습니다. <button className="text-maple underline" onClick={() => setRetry((v) => v + 1)}>다시 시도</button></div>;
  if (!data) return <p className="text-dim py-8 text-center">드래곤 무기 레시피를 불러오는 중…</p>;
  return <Simulator data={data} />;
}

function Simulator({ data }: { data: DragonWeaponData }) {
  const [job, setJob] = useState("전사");
  const [weaponId, setWeaponId] = useState(data.weapons[0].id);
  const weapon = data.weapons.find((w) => w.id === weaponId) ?? data.weapons[0];
  const [count, setCount] = useState(1);
  const [useStim, setUseStim] = useState(true);
  const [blockNegative, setBlockNegative] = useState(false);
  const key = mainStat(weapon);
  const base = weapon.stats[key] ?? 0;
  const [target, setTarget] = useState(base + 3);
  const [log, setLog] = useState<CraftResult[]>([]);
  const fail = data.stimulator_fail_rate;

  const pick = (w: DragonWeapon) => {
    setWeaponId(w.id);
    const b = w.stats[mainStat(w)] ?? 0;
    setTarget(b + 3);
    setLog([]);
  };

  const dist = useMemo(
    () => [...deviationDist(base, blockNegative)].sort((a, b) => a[0] - b[0]),
    [base, blockNegative],
  );
  const p = hitChance(base, target, useStim, blockNegative, fail);
  const expectedCrafts = p > 0 ? 1 / p : Infinity;

  const totals = useMemo(() => {
    const n = Math.max(1, count);
    const rows = weapon.materials.map((m) => ({ ...m, total: m.count * n }));
    if (useStim) rows.push({ ...weapon.stimulator, count: 1, total: n });
    return { rows, meso: weapon.meso * n };
  }, [weapon, count, useStim]);

  const roll = () => setLog((prev) => [rollCraft(weapon, useStim, blockNegative, fail), ...prev].slice(0, 30));
  const made = log.filter((r) => !r.failed);
  const best = made.reduce((m, r) => Math.max(m, r.stats[key] ?? 0), 0);

  return (
    <div className="space-y-4">
      <div className="pixel-panel p-4 text-sm leading-6">
        <p>
          <b className="text-ink">리프레 {data.npc}</b>({data.location})에게 100제 무기와 <b>드래곤의 영혼·드래곤의 비늘</b>, 크리스탈, 메소를 가져가면 110제 드래곤 무기로 바꿔 줍니다.
          재료 몬스터는 <Link href="/items/4000244" className="text-maple underline">드래곤의 영혼</Link> · <Link href="/items/4000245" className="text-maple underline">드래곤의 비늘</Link> 도감에서 확인하세요.
        </p>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {JOBS.map((j) => (
          <button key={j} type="button" onClick={() => { setJob(j); const first = data.weapons.find((w) => w.job === j); if (first) pick(first); }}
            className={`border-2 px-3 py-1 text-sm font-pixel ${job === j ? "border-maple text-maple" : "border-edge text-dim hover:text-ink"}`}>
            {j}
          </button>
        ))}
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {data.weapons.filter((w) => w.job === job).map((w) => (
          <button key={w.id} type="button" onClick={() => pick(w)}
            className={`pixel-card p-2 text-left text-sm flex items-center gap-2 ${w.id === weapon.id ? "border-maple" : ""}`}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={gemIconUrl(w.id)} alt="" className="w-8 h-8 object-contain" loading="lazy" />
            <span className="min-w-0">
              <span className={`block truncate ${w.id === weapon.id ? "text-maple" : "text-ink"}`}>{w.name}</span>
              <span className="block text-[11px] text-dim">{w.kind} · {STAT_LABEL[mainStat(w)]} {w.stats[mainStat(w)]}</span>
            </span>
          </button>
        ))}
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <section className="pixel-panel p-4 space-y-3">
          <h3 className="font-pixel text-sm text-maple">재료 계산</h3>
          <p className="text-xs text-dim">
            완성품 <Link href={`/items/${weapon.id}`} className="text-ink underline">{weapon.name}</Link> · Lv.{weapon.level} ·{" "}
            {orderedStatEntries(weapon.stats).map(([k, v]) => `${STAT_LABEL[k]} ${v}`).join(" · ")} · 요구 {Object.entries(weapon.req).map(([k, v]) => `${k} ${v}`).join(" · ")}
          </p>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <label className="flex items-center gap-2">제작 개수
              <input type="number" min={1} max={99} value={count} onChange={(e) => setCount(Math.min(99, Math.max(1, Number(e.target.value) || 1)))} className="pixel-input w-16 px-2 py-1" />
            </label>
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={useStim} onChange={(e) => { setUseStim(e.target.checked); setLog([]); }} />
              촉진제 사용
            </label>
          </div>
          <ul className="space-y-1.5 text-sm">
            {totals.rows.map((m) => (
              <li key={m.id} className="flex items-center gap-2">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={gemIconUrl(m.id)} alt="" className="w-6 h-6 object-contain" loading="lazy" />
                <Link href={`/items/${m.id}`} className="flex-1 text-ink hover:text-maple">{m.name}</Link>
                <b className="font-pixel">×{m.total.toLocaleString()}</b>
              </li>
            ))}
            <li className="flex items-center gap-2 border-t-2 border-edge pt-1.5">
              <span className="w-6 text-center">💰</span><span className="flex-1">제작비</span>
              <b className="font-pixel">{totals.meso.toLocaleString()} 메소</b>
            </li>
          </ul>
          {useStim && <p className="text-[11px] text-dim">촉진제를 넣으면 {pct(fail)} 확률로 실패해 위 재료가 모두 사라집니다. 실패 없이 {count}개를 얻으려면 평균 {(count / (1 - fail)).toLocaleString("ko-KR", { maximumFractionDigits: 1 })}번 분량이 필요합니다.</p>}
        </section>

        <section className="pixel-panel p-4 space-y-3">
          <h3 className="font-pixel text-sm text-maple">목표 {STAT_LABEL[key]}까지 몇 번?</h3>
          {!useStim ? (
            <p className="text-sm">촉진제 없이 만들면 항상 기본 옵션 <b className="text-ink">{STAT_LABEL[key]} {base}</b>로 나옵니다. 옵션을 노리려면 촉진제를 켜세요.</p>
          ) : (
            <>
              <label className="flex items-center gap-2 text-sm">목표 {STAT_LABEL[key]}
                <input type="number" value={target} onChange={(e) => setTarget(Number(e.target.value) || 0)} className="pixel-input w-20 px-2 py-1" />
                <span className="text-xs text-dim">기본 {base}</span>
              </label>
              <label className="flex items-center gap-1.5 text-xs text-dim">
                <input type="checkbox" checked={blockNegative} onChange={(e) => setBlockNegative(e.target.checked)} />
                하옵이 나오지 않는다고 가정 (메이커 제작과 같은 규칙)
              </label>
              <div className="grid grid-cols-2 gap-2 text-sm">
                <div className="pixel-card p-2"><div className="text-[11px] text-dim">1회 제작 성공 확률</div><b className="font-pixel text-ink">{pct(p)}</b></div>
                <div className="pixel-card p-2"><div className="text-[11px] text-dim">평균 제작 횟수</div><b className="font-pixel text-ink">{Number.isFinite(expectedCrafts) ? `${expectedCrafts.toLocaleString("ko-KR", { maximumFractionDigits: 1 })}회` : "불가능"}</b></div>
              </div>
              {Number.isFinite(expectedCrafts) && (
                <p className="text-xs text-dim">평균 재료: 드래곤의 영혼 {Math.ceil(20 * expectedCrafts).toLocaleString()} · 비늘 {Math.ceil(25 * expectedCrafts).toLocaleString()} · 기본 무기 {Math.ceil(expectedCrafts).toLocaleString()}자루 · {Math.ceil(weapon.meso * expectedCrafts).toLocaleString()} 메소</p>
              )}
              <div className="flex items-end gap-1 h-20" aria-label={`${STAT_LABEL[key]} 분포`}>
                {dist.map(([d, q]) => (
                  <div key={d} className="flex-1 flex flex-col items-center justify-end h-full">
                    <div className={`w-full ${base + d >= target ? "bg-maple" : "bg-edge"}`} style={{ height: `${Math.max(2, q * 100 / Math.max(...dist.map((x) => x[1])))}%` }} title={`${base + d}: ${pct(q * (1 - fail))}`} />
                    <span className="text-[10px] text-dim mt-0.5">{base + d}</span>
                  </div>
                ))}
              </div>
              <p className="text-[11px] text-dim">막대 = 성공했을 때 {STAT_LABEL[key]} 분포 (실패 {pct(fail)} 별도)</p>
            </>
          )}
        </section>
      </div>

      <section className="pixel-panel p-4 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="font-pixel text-sm text-maple flex-1">직접 만들어 보기</h3>
          <button type="button" onClick={roll} className="pixel-btn px-4 py-1.5 text-sm">모스에게 제작 맡기기</button>
          {log.length > 0 && <button type="button" onClick={() => setLog([])} className="border-2 border-edge px-3 py-1 text-xs text-dim hover:text-ink">초기화</button>}
        </div>
        {log.length > 0 && (
          <p className="text-xs text-dim">{log.length}번 제작 · 실패 {log.length - made.length}번 · 최고 {STAT_LABEL[key]} {best || "-"} · 쓴 메소 {(weapon.meso * log.length).toLocaleString()}</p>
        )}
        <ul className="space-y-1 text-sm max-h-64 overflow-y-auto">
          {log.map((r, i) => (
            <li key={log.length - i} className="pixel-card px-3 py-1.5">
              {r.failed ? <span className="text-mush">💥 제작 실패 — 재료가 사라졌습니다</span> : (
                <span>
                  {weapon.name}{" "}
                  {orderedStatEntries(r.stats).map(([k, v]) => {
                    const d = r.deviation[k] ?? 0;
                    return <span key={k} className="mr-2">{STAT_LABEL[k]} <b className={d > 0 ? "text-slime" : d < 0 ? "text-mush" : "text-ink"}>{v}</b>{d ? <span className="text-[11px] text-dim">({d > 0 ? "+" : ""}{d})</span> : null}</span>;
                  })}
                </span>
              )}
            </li>
          ))}
        </ul>
      </section>

      <details className="pixel-panel p-4 text-xs text-dim">
        <summary className="cursor-pointer font-bold text-sm text-ink">계산 기준과 출처</summary>
        <ul className="list-disc pl-5 mt-3 space-y-1.5">
          {data.notes.map((n) => <li key={n}>{n}</li>)}
          <li>편차 폭 = min(⌊기본 수치/10⌋+1, 5). 메이커 시뮬과 같은 모델입니다.</li>
        </ul>
        <p className="mt-3 space-x-3">{data.sources.map((s) => <a key={s.url} href={s.url} target="_blank" rel="noreferrer" className="text-maple underline">{s.label} ↗</a>)}</p>
      </details>
    </div>
  );
}
