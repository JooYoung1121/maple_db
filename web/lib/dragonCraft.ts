// 리프레 모스 드래곤 무기 제작 모델 — /reverse-sim 의 '드래곤 무기' 탭이 소비한다.
// 레시피: data/dragon_weapons.json (메이플랜드 아이템 도감 기준, scripts/build_dragon_weapons.py)
// 규칙(원작 가이드): 촉진제 없음 = 항상 정옵 / 촉진제 = 드롭처럼 옵션 편차 + 10% 실패(재료 소멸)
// 편차 모델은 메이커 시뮬(enhanceSim.ts)과 같은 커뮤니티 실측 가정이다 — 메이플랜드 공식 공개값 아님.

import { optRange, rollDeviation, deviationStats, type StatKey, type Stats } from "./enhanceSim";

export interface DragonMaterial { id: number; name: string; count: number }
export interface DragonWeapon {
  id: number; name: string; kind: string; job: string; level: number;
  stats: Stats; req: Record<string, number>;
  materials: DragonMaterial[]; stimulator: { id: number; name: string }; meso: number;
}
export interface DragonWeaponData {
  npc: string; location: string; sources: { label: string; url: string }[];
  stimulator_fail_rate: number; notes: string[]; weapons: DragonWeapon[];
}

/** 대표 스탯: 완드·스태프는 마력, 나머지는 공격력 */
export function mainStat(w: DragonWeapon): StatKey {
  return w.kind === "완드" || w.kind === "스태프" ? "incMAD" : "incPAD";
}

function binom(n: number, k: number): number {
  let r = 1;
  for (let i = 1; i <= k; i++) r = (r * (n - i + 1)) / i;
  return r;
}

/** 편차 분포 {편차: 확률}. enhanceSim.rollDeviation 과 같은 동전 모델을 정확히 계산한다. */
export function deviationDist(base: number, blockNegative: boolean): Map<number, number> {
  const N = optRange(base);
  const dist = new Map<number, number>();
  const add = (d: number, p: number) => dist.set(d, (dist.get(d) ?? 0) + p);
  if (!N) { add(0, 1); return dist; }
  const coins = N + 2;
  for (let ones = 0; ones <= coins; ones++) {
    const p = binom(coins, ones) / 2 ** coins;
    const n = Math.max(0, ones - 2);
    if (n === 0) add(0, p);
    else { add(n, p / 2); add(blockNegative ? 0 : -n, p / 2); }
  }
  return dist;
}

/** 한 번 제작했을 때 대표 스탯이 target 이상으로 나올 확률 (실패 포함) */
export function hitChance(base: number, target: number, useStim: boolean, blockNegative: boolean, failRate: number): number {
  if (!useStim) return base >= target ? 1 : 0;
  let p = 0;
  for (const [d, q] of deviationDist(base, blockNegative)) if (base + d >= target) p += q;
  return (1 - failRate) * p;
}

export interface CraftResult { failed: boolean; stats: Stats; deviation: Partial<Record<StatKey, number>> }

export function rollCraft(w: DragonWeapon, useStim: boolean, blockNegative: boolean, failRate: number, rnd: () => number = Math.random): CraftResult {
  if (useStim && rnd() < failRate) return { failed: true, stats: {}, deviation: {} };
  const stats: Stats = { ...w.stats };
  const deviation: Partial<Record<StatKey, number>> = {};
  if (useStim) {
    for (const k of deviationStats(w.stats)) {
      // 하옵 차단을 가정하지 않으면 rollDeviation(accel=false) 그대로 = 드롭 편차
      const d = rollDeviation(w.stats[k] ?? 0, blockNegative, rnd);
      if (d) { deviation[k] = d; stats[k] = (stats[k] ?? 0) + d; }
    }
  }
  return { failed: false, stats, deviation };
}
