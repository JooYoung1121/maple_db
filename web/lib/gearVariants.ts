import type { Item } from "./types";

/**
 * 도감에는 한 아이템이지만 게임에서는 옵션이 갈리는 장비 — 장비 세팅 시뮬레이터 목록에만 따로 보여 준다.
 * add: 기본 옵션에 더한다 · replace: 기본 옵션 대신 쓴다
 */
type Variant = { key: string; name: string; note: string; add?: Record<string, number>; replace?: Record<string, number> };

const noseNote = "크리스마스 아이템 · 유저 시뮬레이터 등록값";
const nose = (key: string, label: string, stat: string): Variant => ({
  key, name: `루돌프의 빨간코 (${label})`, note: noseNote, replace: { [stat]: 1 },
});

const VARIANTS: Record<number, { keepBase: boolean; list: Variant[] }> = {
  // 드래곤의 돌(2041200): 혼테일의 목걸이 전용, 성공률 100% · 올스탯 +15, 방어력 +140, 회피 +15
  1122000: {
    keepBase: true,
    list: [{
      key: "egg",
      name: "혼테일의 목걸이 (알 적용)",
      note: "기본 목걸이 + 드래곤의 돌(알)",
      add: { incSTR: 15, incDEX: 15, incINT: 15, incLUK: 15, incPDD: 140, incMDD: 140, incEVA: 15 },
    }],
  },
  // 메랜에서는 여섯 가지 옵션 중 하나로 나온다
  1012015: {
    keepBase: false,
    list: [
      nose("pad", "공격력", "incPAD"), nose("mad", "마력", "incMAD"), nose("str", "STR", "incSTR"),
      nose("dex", "DEX", "incDEX"), nose("int", "INT", "incINT"), nose("luk", "LUK", "incLUK"),
    ],
  },
};

export type GearItem = Item & { variant?: string; variant_note?: string };

function baseStats(item: Item): Record<string, number> {
  try {
    return item.mapleland_stats?.stats ?? (item.stats ? JSON.parse(item.stats) : {});
  } catch {
    return {};
  }
}

export function expandGearVariants(items: Item[]): GearItem[] {
  return items.flatMap((item): GearItem[] => {
    const rule = VARIANTS[item.id];
    if (!rule) return [item];
    const base = baseStats(item);
    const made = rule.list.map((v): GearItem => {
      const stats = { ...(v.replace ?? base) };
      for (const [k, n] of Object.entries(v.add ?? {})) stats[k] = (stats[k] ?? 0) + n;
      return {
        ...item,
        name_kr: v.name,
        variant: v.key,
        variant_note: v.note,
        mapleland_stats: { stats, level: item.mapleland_stats?.level ?? item.level_req, tuc: item.mapleland_stats?.tuc ?? null },
      };
    });
    return rule.keepBase ? [...made, item] : made;
  });
}
