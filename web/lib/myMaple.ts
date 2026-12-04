import { JOB_BRANCHES, JOB_TREE } from "@/lib/jobs";

export interface MyMapleProfile {
  nickname: string;
  job: string;      // 계열 (전사/마법사/궁수/도적/해적)
  subJob: string;   // 차수별 세부 직업 (히어로, 비숍 등)
  level: number;
  goal: "leveling" | "boss" | "quest" | "meso" | "play";
  favorites: string[];
}

export interface RecentFeature {
  href: string;
  label: string;
  visitedAt: string;
}

export const MY_MAPLE_PROFILE_KEY = "my_maple_profile_v1";
export const MY_MAPLE_RECENT_KEY = "my_maple_recent_v1";
export const MY_MAPLE_UPDATED_EVENT = "my-maple-updated";

export const DEFAULT_MY_MAPLE_PROFILE: MyMapleProfile = {
  nickname: "",
  job: "",
  subJob: "",
  level: 1,
  goal: "leveling",
  favorites: ["/exp", "/hunt", "/weekly"],
};

function readJSON<T>(key: string, fallback: T): T {
  if (typeof window === "undefined") return fallback;
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? { ...fallback, ...JSON.parse(raw) } : fallback;
  } catch {
    return fallback;
  }
}

export function readMyMapleProfile(): MyMapleProfile {
  return readJSON(MY_MAPLE_PROFILE_KEY, DEFAULT_MY_MAPLE_PROFILE);
}

export function saveMyMapleProfile(profile: MyMapleProfile) {
  window.localStorage.setItem(MY_MAPLE_PROFILE_KEY, JSON.stringify(profile));
  window.dispatchEvent(new Event(MY_MAPLE_UPDATED_EVENT));
}

export function readRecentFeatures(): RecentFeature[] {
  if (typeof window === "undefined") return [];
  try {
    const parsed = JSON.parse(window.localStorage.getItem(MY_MAPLE_RECENT_KEY) || "[]");
    return Array.isArray(parsed) ? parsed.slice(0, 8) : [];
  } catch {
    return [];
  }
}

export function recordRecentFeature(feature: Omit<RecentFeature, "visitedAt">) {
  const next = [
    { ...feature, visitedAt: new Date().toISOString() },
    ...readRecentFeatures().filter((item) => item.href !== feature.href),
  ].slice(0, 8);
  window.localStorage.setItem(MY_MAPLE_RECENT_KEY, JSON.stringify(next));
  window.dispatchEvent(new Event(MY_MAPLE_UPDATED_EVENT));
}

export const GOAL_LABELS: Record<MyMapleProfile["goal"], string> = {
  leveling: "레벨업",
  boss: "보스 준비",
  quest: "퀘스트 정리",
  meso: "메소·장비",
  play: "가볍게 놀기",
};

/**
 * 계산기용 프로필 프리셋 — 마이페이지의 계열·세부 직업·레벨을 계산기 직업 체계로 바꾼다.
 * 세부 직업은 같은 계열 안의 갈래 순서(예: 파이터·크루세이더 → 히어로)로 4차 직업명에 맞춘다.
 * 프로필이 없거나 계열이 비어 있으면 null.
 */
export interface ProfileCalcPreset {
  branch: string;
  /** 4차 기준 갈래 인덱스(0부터). 1차·미선택이면 null */
  pathIndex: number | null;
  level: number;
  label: string;
}

export function readProfileCalcPreset(): ProfileCalcPreset | null {
  const profile = readMyMapleProfile();
  if (!(JOB_BRANCHES as readonly string[]).includes(profile.job)) return null;
  const level = Math.min(200, Math.max(1, Math.round(profile.level || 1)));
  let pathIndex: number | null = null;
  if (profile.subJob) {
    const tiers = JOB_TREE[profile.job] ?? {};
    for (const names of Object.values(tiers)) {
      const idx = names.indexOf(profile.subJob);
      if (idx >= 0 && names.length > 1) pathIndex = idx;
    }
  }
  return { branch: profile.job, pathIndex, level, label: `${profile.subJob || profile.job} Lv.${level}` };
}
