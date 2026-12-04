import { ALL_SITE_FEATURES, featureForPath } from "@/lib/siteFeatures";

// 익명 페이지 사용량 집계. 서버에는 (기능 경로, 그날 첫 방문 여부)만 보낸다 — 식별자·쿠키 없음.
const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";
const SEEN_KEY = "mldb:pv-seen";

const QUERY_FEATURES = ALL_SITE_FEATURES.filter((f) => f.href.includes("?"));

/** 현재 위치를 집계 키로 — 카탈로그 기능 href, 홈("/"), 그 밖은 "/_other" */
export function pageViewKey(pathname: string, search: string): string | null {
  if (pathname.startsWith("/admin")) return null;
  if (pathname === "/") return "/";
  // "/boss-timer?boss=hunt"처럼 쿼리로 구분되는 기능을 먼저 본다
  const params = new URLSearchParams(search);
  for (const f of QUERY_FEATURES) {
    const [base, query] = f.href.split("?");
    if (pathname !== base) continue;
    const want = new URLSearchParams(query);
    if ([...want.entries()].every(([k, v]) => params.get(k) === v)) return f.href;
  }
  return featureForPath(pathname)?.href ?? "/_other";
}

function kstDay(): string {
  return new Date(Date.now() + 9 * 3600_000).toISOString().slice(0, 10);
}

/** 오늘 이 경로를 처음 보는지 — localStorage를 못 쓰면 false(조회수만 센다) */
function firstVisitToday(key: string): boolean {
  try {
    const day = kstDay();
    const raw = JSON.parse(localStorage.getItem(SEEN_KEY) || "null") as { day?: string; paths?: string[] } | null;
    const paths = raw?.day === day && Array.isArray(raw.paths) ? raw.paths : [];
    if (paths.includes(key)) return false;
    localStorage.setItem(SEEN_KEY, JSON.stringify({ day, paths: [...paths, key] }));
    return true;
  } catch {
    return false;
  }
}

export function sendPageView(pathname: string, search: string): void {
  if (process.env.NODE_ENV !== "production") return;
  if (typeof navigator !== "undefined" && navigator.webdriver) return;
  const key = pageViewKey(pathname, search);
  if (!key) return;
  const body = JSON.stringify({ path: key, unique: firstVisitToday(key) });
  fetch(`${API_BASE}/api/analytics/pageview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body,
    keepalive: true,
  }).catch(() => {});
}
