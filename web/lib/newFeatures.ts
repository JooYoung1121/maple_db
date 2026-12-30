// 새 기능 NEW 배지 — 기능 출시일 기준 14일간 네비/홈에 표시.
// 새 페이지를 출시하면 여기에 한 줄 추가하면 된다 (릴리즈 절차: version.ts + changelog.ts + 필요시 이 파일).
export const NEW_FEATURES: Record<string, string> = {
  "/liar": "2026-12-30",
  "/edits": "2026-12-28",
  "/aran": "2026-12-23",
  "/guild/tree-contest": "2026-12-21",
  "/guild/tree-contest/guide": "2026-12-21",
  "/guild/tree-contest/preview": "2026-12-21",
  "/route": "2026-12-04",
  "/route-quiz": "2026-12-04",
  "/mob-cards": "2026-12-04",
  "/scroll-sim": "2026-10-13",
  "/reverse-sim": "2026-10-13",
  "/chaos": "2026-10-12",
  "/boss-timer?boss=hunt": "2026-10-12",
  "/pq/amorian-solver": "2026-09-08",
  "/boss-timer": "2026-09-04",
  "/highlow": "2026-08-28",
  "/map-guess": "2026-08-28",
  "/drop-chain": "2026-08-28",
  "/versus": "2026-08-28",
  "/guild-war": "2026-08-27",
  "/wedding": "2026-08-13",
  "/charlie": "2026-08-07",
  "/dojo": "2026-08-07",
  "/guild/events": "2026-08-04",
  "/field-boss": "2026-08-03",
  "/horntail": "2026-07-31",
  "/damage": "2026-07-30",
  "/brain": "2026-07-27",
  "/me": "2026-07-27",
  "/medals": "2026-07-22",
  "/quest-roadmap": "2026-07-22",
  "/worldcup": "2026-07-22",
  "/codi": "2026-07-22",
};

const NEW_WINDOW_DAYS = 14;

export function isNewFeature(href: string): boolean {
  const added = NEW_FEATURES[href];
  if (!added) return false;
  const diff = Date.now() - new Date(`${added}T00:00:00+09:00`).getTime();
  return diff >= 0 && diff < NEW_WINDOW_DAYS * 24 * 3600 * 1000;
}
