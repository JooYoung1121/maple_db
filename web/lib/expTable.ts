// 레벨별 필요 경험치 (1~200) — 단일 소스.
// 출처: maplekibun.tistory.com/101 (옛날메이플/메이플랜드 기준)
// EXP_TABLE[n] = 레벨 n → n+1 필요 경험치
import expTable from "@/data/expTable.json";
export const EXP_TABLE: number[] = expTable;

// 누적 경험치 (레벨 1 → level 도달까지)
export function getCumulativeExp(level: number): number {
  let total = 0;
  for (let i = 1; i < level && i < EXP_TABLE.length; i++) {
    total += EXP_TABLE[i];
  }
  return total;
}

// fromLevel → toLevel 도달에 필요한 경험치 (진행도 0% 가정)
export function expBetween(fromLevel: number, toLevel: number): number {
  return Math.max(0, getCumulativeExp(toLevel) - getCumulativeExp(fromLevel));
}
