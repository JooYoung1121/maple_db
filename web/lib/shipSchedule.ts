// 정기선 출발 계산 — 한국 시간(KST, UTC+9) 기준으로 고정한다.
// 출발은 KST 자정부터 intervalMinutes 간격(예: 15분 → :00 :15 :30 :45)이라고 가정한다.
// 게임 시계와 어긋나면 offsetSeconds(+면 게임 시계가 빠름)로 보정한다.

const KST_OFFSET_MS = 9 * 3600_000;
const DAY_MS = 86_400_000;

export interface Departure {
  /** 출발 시각 (epoch ms, 보정 전 실제 시각 기준) */
  at: number;
  /** 지금부터 남은 초 (0 이상) */
  secondsLeft: number;
}

/** 다음 출발 count회. 정확히 출발 시각이면 그 회차는 이미 떠난 것으로 보고 다음 회차부터 센다. */
export function nextDepartures(intervalMinutes: number, nowMs: number, offsetSeconds = 0, count = 3): Departure[] {
  const intervalMs = intervalMinutes * 60_000;
  const gameNow = nowMs + offsetSeconds * 1000;
  const kstNow = gameNow + KST_OFFSET_MS;
  const sinceMidnight = ((kstNow % DAY_MS) + DAY_MS) % DAY_MS;
  const sinceLast = sinceMidnight % intervalMs;
  const firstGame = gameNow - sinceLast + intervalMs;
  const out: Departure[] = [];
  for (let i = 0; i < count; i++) {
    const atGame = firstGame + i * intervalMs;
    out.push({ at: atGame - offsetSeconds * 1000, secondsLeft: Math.ceil((atGame - gameNow) / 1000) });
  }
  return out;
}

/** epoch ms → 게임(KST) 시계 "HH:MM" */
export function formatKstClock(atMs: number, offsetSeconds = 0, withSeconds = false): string {
  const d = new Date(atMs + offsetSeconds * 1000 + KST_OFFSET_MS);
  const hh = String(d.getUTCHours()).padStart(2, "0");
  const mm = String(d.getUTCMinutes()).padStart(2, "0");
  if (!withSeconds) return `${hh}:${mm}`;
  return `${hh}:${mm}:${String(d.getUTCSeconds()).padStart(2, "0")}`;
}

export function formatCountdown(seconds: number): string {
  const s = Math.max(0, seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
