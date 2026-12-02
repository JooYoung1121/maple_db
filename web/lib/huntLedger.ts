import { EXP_TABLE, getCumulativeExp } from "@/lib/expTable";

export interface PotionLine { item_id: number; name: string; start: number; added: number; end: number; unit_cost: number }
export interface LootLine { item_id: number; name: string; quantity: number; sold: number; npc_price: number | null; sale_total: number; fee: number }
export interface HuntData {
  client_key: string; version: number; visibility: "private" | "public";
  map_name: string; job: string; note: string; duration_seconds: number;
  start_level: number; end_level: number; start_exp: number; end_exp: number;
  meso: number; other_cost: number; potions: PotionLine[]; loot: LootLine[];
  // inventory: 시작·종료 보유 메소 차이로 직접 획득 메소를 계산. direct: meso를 직접 입력(이전 기록).
  meso_mode: "inventory" | "direct"; meso_start: number; meso_end: number;
  meso_shop_spent: number; meso_shop_income: number;
}
export interface HuntSummary {
  exp: number; meso: number; sales: number; fees: number; potion_cost: number; other_cost: number;
  net: number; remaining_npc: number; total_with_npc: number; npc_baseline: number;
  unknown_npc: number; exp_per_hour: number; net_per_hour: number;
}
export interface SavedHunt {
  id: number; version: number; owned: boolean; author: string; created_at: string; updated_at: string;
  data: HuntData; summary: HuntSummary;
}
export const API = process.env.NEXT_PUBLIC_API_URL || "";
export const fmt = (n: number) => n.toLocaleString("ko-KR");
export const elapsedSeconds = (startedAt: number, now = Date.now()) => Math.max(1, Math.floor((now - startedAt) / 1000));
export const clockText = (seconds: number) => `${Math.floor(seconds / 3600).toString().padStart(2, "0")}:${Math.floor(seconds / 60 % 60).toString().padStart(2, "0")}:${Math.floor(seconds % 60).toString().padStart(2, "0")}`;
export function blankHunt(): HuntData {
  return { client_key: crypto.randomUUID(), version: 1, visibility: "private", map_name: "", job: "",
    note: "", duration_seconds: 0, start_level: 1, end_level: 1, start_exp: 0, end_exp: 0,
    meso: 0, other_cost: 0, potions: [], loot: [],
    meso_mode: "inventory", meso_start: 0, meso_end: 0, meso_shop_spent: 0, meso_shop_income: 0 };
}
const MESO_DEFAULTS = { meso_mode: "direct" as const, meso_start: 0, meso_end: 0, meso_shop_spent: 0, meso_shop_income: 0 };
/** 보유 메소 필드가 없는 이전 기록·초안은 직접 입력 방식으로 연다. */
export function normalizeHunt(d: HuntData): HuntData {
  const filled = { ...MESO_DEFAULTS, ...d };
  for (const k of ["meso_start", "meso_end", "meso_shop_spent", "meso_shop_income"] as const) if (typeof filled[k] !== "number") filled[k] = 0;
  if (filled.meso_mode !== "inventory") filled.meso_mode = "direct";
  return filled;
}
/** 직접 주운 메소: 보유 메소 변화 + 사냥 중 쓴 메소 − 사냥 중 판매 수입. */
export function pickedMeso(d: HuntData): number {
  return d.meso_mode === "inventory" ? d.meso_end - d.meso_start + d.meso_shop_spent - d.meso_shop_income : d.meso;
}
export function isHuntData(value: unknown): value is HuntData {
  if (!value || typeof value !== "object") return false;
  const d = value as Record<string, unknown>;
  const strings = ["client_key", "map_name", "job", "note"];
  const numbers = ["version", "duration_seconds", "start_level", "end_level", "start_exp", "end_exp", "meso", "other_cost"];
  if (!strings.every(k => typeof d[k] === "string") || !numbers.every(k => typeof d[k] === "number" && Number.isFinite(d[k])) || !["private", "public"].includes(String(d.visibility))) return false;
  if (!Array.isArray(d.potions) || !Array.isArray(d.loot)) return false;
  if (d.meso_mode !== undefined && !["inventory", "direct"].includes(String(d.meso_mode))) return false;
  if (["meso_start", "meso_end", "meso_shop_spent", "meso_shop_income"].some(k => d[k] !== undefined && !(typeof d[k] === "number" && Number.isFinite(d[k])))) return false;
  const line = (p: unknown, keys: string[], npc = false) => {
    if (!p || typeof p !== "object") return false;
    const row = p as Record<string, unknown>;
    return typeof row.name === "string" && keys.every(k => typeof row[k] === "number" && Number.isFinite(row[k])) && (!npc || row.npc_price === null || typeof row.npc_price === "number");
  };
  return d.potions.every(p => line(p, ["item_id", "start", "added", "end", "unit_cost"])) &&
    d.loot.every(p => line(p, ["item_id", "quantity", "sold", "sale_total", "fee"], true));
}
export function calculateHunt(d: HuntData): HuntSummary {
  const exp = getCumulativeExp(d.end_level) + d.end_exp - getCumulativeExp(d.start_level) - d.start_exp;
  const potion_cost = d.potions.reduce((n, p) => n + (p.start + p.added - p.end) * p.unit_cost, 0);
  const sales = d.loot.reduce((n, p) => n + p.sale_total, 0);
  const fees = d.loot.reduce((n, p) => n + p.fee, 0);
  const remaining_npc = d.loot.reduce((n, p) => n + (p.quantity - p.sold) * (p.npc_price ?? 0), 0);
  const meso = pickedMeso(d);
  const net = meso + sales - fees - potion_cost - d.other_cost;
  return { exp, meso, sales, fees, potion_cost, other_cost: d.other_cost, net, remaining_npc,
    total_with_npc: net + remaining_npc,
    npc_baseline: meso + d.loot.reduce((n, p) => n + p.quantity * (p.npc_price ?? 0), 0) - potion_cost - d.other_cost,
    unknown_npc: d.loot.reduce((n, p) => n + (p.npc_price == null ? p.quantity - p.sold : 0), 0),
    exp_per_hour: d.duration_seconds > 0 ? Math.round(exp * 3600 / d.duration_seconds) : 0,
    net_per_hour: d.duration_seconds > 0 ? Math.round(net * 3600 / d.duration_seconds) : 0 };
}
export function validateHunt(d: HuntData): string[] {
  const errors: string[] = [];
  if (!d.map_name.trim() || !d.job.trim()) errors.push("사냥터와 직업을 입력해 주세요.");
  if (d.map_name.length > 100 || d.job.length > 40 || d.note.length > 2000) errors.push("사냥터 100자·직업 40자·메모 2,000자 이내로 입력해 주세요.");
  if (!Number.isInteger(d.duration_seconds) || d.duration_seconds < 1 || d.duration_seconds > 86400) errors.push("실제 사냥 시간을 1초~24시간으로 입력해 주세요.");
  for (const [label, level, exp] of [["시작", d.start_level, d.start_exp], ["종료", d.end_level, d.end_exp]] as const) {
    if (!Number.isInteger(level) || level < 1 || level > 200 || !Number.isSafeInteger(exp) || exp < 0 ||
      (level === 200 ? exp !== 0 : exp >= EXP_TABLE[level])) errors.push(`${label} 레벨과 경험치를 확인해 주세요. 현재 레벨의 경험치 수치를 입력합니다.`);
  }
  const money = (v: number) => Number.isSafeInteger(v) && v >= 0 && v <= 100_000_000_000;
  const count = (v: number) => Number.isSafeInteger(v) && v >= 0 && v <= 1_000_000;
  if (!money(d.other_cost) || (d.meso_mode === "inventory"
    ? ![d.meso_start, d.meso_end, d.meso_shop_spent, d.meso_shop_income].every(money)
    : !money(d.meso))) errors.push("메소와 비용은 0~1,000억 사이의 정수여야 합니다.");
  else if (d.meso_mode === "inventory" && (pickedMeso(d) < 0 || pickedMeso(d) > 100_000_000_000))
    errors.push("보유 메소 계산 결과 주운 메소가 음수입니다. 종료 보유 메소와, 사냥 중 쓴 메소(물약 보충·자리값 등)를 확인해 주세요.");
  if (d.potions.length > 40 || d.loot.length > 80) errors.push("물약은 40종, 전리품은 80종까지 기록할 수 있습니다.");
  for (const p of d.potions) {
    if (![p.start, p.added, p.end].every(count) || p.end > p.start + p.added || !money(p.unit_cost)) errors.push(`${p.name}: 수량·단가를 확인하세요. 종료 수량은 시작+보충 이하여야 합니다.`);
  }
  for (const p of d.loot) {
    if (![p.quantity, p.sold].every(count) || p.sold > p.quantity || !money(p.sale_total) || !money(p.fee) ||
      (p.npc_price != null && !money(p.npc_price)) || p.fee > p.sale_total || (!p.sold && (p.sale_total || p.fee))) errors.push(`${p.name}: 획득·판매 수량, 판매대금과 수수료를 확인하세요.`);
  }
  if (Object.values(calculateHunt(d)).some(v => !Number.isSafeInteger(v))) errors.push("정산 합계가 너무 큽니다. 입력값을 확인해 주세요.");
  return errors;
}

export async function requestJSON<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(API + path, { credentials: "include", ...init,
    headers: { "Content-Type": "application/json", ...init?.headers } });
  const data = await response.json();
  if (!response.ok) {
    const message = typeof data.detail === "string" ? data.detail : "입력값을 확인하거나 잠시 후 다시 시도해 주세요.";
    throw new Error(message);
  }
  return data;
}
