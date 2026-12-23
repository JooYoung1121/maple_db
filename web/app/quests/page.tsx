"use client";
import NeoTokyoLink from "@/components/NeoTokyoLink";
import BattleMageKnownIssue from "@/components/BattleMageKnownIssue";
import QuestDataWarning from "@/components/QuestDataWarning";

import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { getQuests, searchSuggest } from "@/lib/api";
import type { Quest, SearchSuggestion } from "@/lib/types";
import Pagination from "@/components/Pagination";
import QuestCard from "@/components/QuestCard";
import { useQueryState } from "@/lib/useQueryState";
import DatasetComparisonNotice from "@/components/DatasetComparisonNotice";

/* ====================================================================
   퀘스트 통합 페이지 — 리스트 뷰 + 테이블 뷰 탭 전환
   ==================================================================== */

/* ── 지역 버튼 매핑 ── */
const AREA_BUTTONS: { label: string; value: string }[] = [
  { label: "전체", value: "" },
  { label: "빅토리아", value: "빅토리아 아일랜드" },
  { label: "엘나스/아쿠아로드", value: "엘나스/아쿠아로드" },
  { label: "루디브리엄", value: "루디브리엄" },
  { label: "무릉/니할사막", value: "무릉/니할사막" },
  { label: "리프레", value: "리프레" },
  { label: "에델슈타인", value: "에델슈타인" },
  { label: "리엔", value: "리엔" },
  { label: "아모리아", value: "아모리아" },
  { label: "세계여행", value: "세계여행" },
];

const AREAS_BETA = [
  { label: "전체", value: "", icon: "🌍" },
  { label: "빅토리아", value: "빅토리아 아일랜드", icon: "🏝️" },
  { label: "엘나스/아쿠아", value: "엘나스/아쿠아로드", icon: "❄️" },
  { label: "루디브리엄", value: "루디브리엄", icon: "🎪" },
  { label: "무릉/니할", value: "무릉/니할사막", icon: "🏜️" },
  { label: "리프레", value: "리프레", icon: "🌿" },
  { label: "에델슈타인", value: "에델슈타인", icon: "⚙️" },
  { label: "리엔", value: "리엔", icon: "🐧" },
  { label: "아모리아", value: "아모리아", icon: "💍" },
  { label: "세계여행", value: "세계여행", icon: "✈️" },
];

const DIFFICULTY_MAP: Record<string, { label: string; color: string; bg: string; dot: string; glow: string }> = {
  "필수":   { label: "필수", color: "text-emerald-400", bg: "bg-emerald-500/15 border-emerald-500/30", dot: "bg-emerald-400", glow: "#34d399" },
  "추천":   { label: "추천", color: "text-yellow-800 dark:text-yellow-400",  bg: "bg-yellow-500/15 border-yellow-500/30",  dot: "bg-yellow-400",  glow: "#facc15" },
  "비추천": { label: "비추천", color: "text-red-400",     bg: "bg-red-500/15 border-red-500/30",     dot: "bg-red-400",     glow: "#f87171" },
  "일일":   { label: "일일", color: "text-sky-400",     bg: "bg-sky-500/15 border-sky-500/30",     dot: "bg-sky-400",     glow: "#38bdf8" },
  "월드이동": { label: "월드이동", color: "text-purple-800 dark:text-purple-400", bg: "bg-purple-500/15 border-purple-500/30", dot: "bg-purple-400", glow: "#c084fc" },
  "히든":   { label: "히든", color: "text-pink-400",    bg: "bg-pink-500/15 border-pink-500/30",    dot: "bg-pink-400",    glow: "#f472b6" },
  "체인":   { label: "체인", color: "text-orange-800 dark:text-orange-400",  bg: "bg-orange-500/15 border-orange-500/30",  dot: "bg-orange-400",  glow: "#fb923c" },
};

const SORT_OPTIONS = [
  { label: "레벨 ↑", value: "" },
  { label: "레벨 ↓", value: "level_desc" },
  { label: "EXP 보상", value: "exp_reward" },
  { label: "메소 보상", value: "meso_reward" },
  { label: "이름순", value: "name" },
];

const LEGEND_ITEMS = [
  { label: "필수", desc: "돈 되는 퀘스트, 난이도 극하", dot: "bg-emerald-400", glow: "#34d399" },
  { label: "추천", desc: "적자 없고 난이도 적당", dot: "bg-yellow-400", glow: "#facc15" },
  { label: "비추천", desc: "어렵거나 비효율", dot: "bg-red-400", glow: "#f87171" },
  { label: "일일", desc: "일일/반복 퀘스트", dot: "bg-sky-400", glow: "#38bdf8" },
  { label: "월드이동", desc: "월드 이동 퀘스트", dot: "bg-purple-400", glow: "#c084fc" },
  { label: "히든", desc: "히든/레벨 제한 퀘스트", dot: "bg-pink-400", glow: "#f472b6" },
  { label: "체인", desc: "장기 체인 퀘스트", dot: "bg-orange-400", glow: "#fb923c" },
];

/* ── 로컬스토리지 훅 ── */
function useLocalSet(key: string) {
  const [set, setSet] = useState<Set<number>>(new Set());
  useEffect(() => {
    try {
      const stored = localStorage.getItem(key);
      if (stored) setSet(new Set(JSON.parse(stored)));
    } catch { /* noop */ }
  }, [key]);
  const toggle = useCallback((id: number) => {
    setSet((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      localStorage.setItem(key, JSON.stringify([...next]));
      return next;
    });
  }, [key]);
  return { set, toggle };
}

function QuestSearchInput({
  value,
  onChange,
  placeholder,
  compact = false,
  icon = false,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
  compact?: boolean;
  icon?: boolean;
}) {
  const [local, setLocal] = useState(value);
  const [suggestions, setSuggestions] = useState<SearchSuggestion[]>([]);
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const ref = useRef<HTMLDivElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(null);

  useEffect(() => {
    setLocal(value);
  }, [value]);

  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  const fetchSuggestions = useCallback(async (q: string) => {
    if (!q.trim()) {
      setSuggestions([]);
      setOpen(false);
      return;
    }
    try {
      const data = await searchSuggest(q, 8, "quest");
      setSuggestions(data.suggestions);
      setOpen(data.suggestions.length > 0);
      setActiveIndex(-1);
    } catch {
      setSuggestions([]);
      setOpen(false);
    }
  }, []);

  function handleChange(next: string) {
    setLocal(next);
    onChange(next);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => void fetchSuggestions(next), 250);
  }

  function choose(suggestion: SearchSuggestion) {
    const next = suggestion.name_kr || suggestion.name;
    if (timer.current) clearTimeout(timer.current);
    setLocal(next);
    onChange(next);
    setOpen(false);
    setActiveIndex(-1);
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (!open || suggestions.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) => (prev < suggestions.length - 1 ? prev + 1 : 0));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) => (prev > 0 ? prev - 1 : suggestions.length - 1));
    } else if (e.key === "Enter" && !e.nativeEvent.isComposing && activeIndex >= 0) {
      e.preventDefault();
      choose(suggestions[activeIndex]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div ref={ref} className="relative w-full">
      {icon && (
        <svg className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-dim" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth={2}>
          <circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" strokeLinecap="round" />
        </svg>
      )}
      <input
        type="text"
        value={local}
        onChange={(e) => handleChange(e.target.value)}
        onFocus={() => {
          if (suggestions.length > 0) setOpen(true);
          else void fetchSuggestions(local);
        }}
        onKeyDown={handleKeyDown}
        placeholder={placeholder}
        className={
          compact
            ? "pixel-input w-full px-3 py-1.5 text-xs"
            : "pixel-input w-full pl-10 pr-4 py-2 text-sm"
        }
      />
      {open && suggestions.length > 0 && (
        <div className="pixel-panel absolute z-50 mt-1 max-h-72 w-full overflow-y-auto bg-surface">
          {suggestions.map((s, idx) => (
            <button
              key={`${s.entity_type}-${s.entity_id}`}
              type="button"
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => choose(s)}
              onMouseEnter={() => setActiveIndex(idx)}
              className={`block w-full px-3 py-2 text-left text-sm transition-colors ${
                idx === activeIndex
                  ? "bg-[color-mix(in_srgb,var(--c-maple)_14%,transparent)] text-maple"
                  : "text-ink hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)]"
              }`}
            >
              <span className="block truncate">{s.name_kr || s.name}</span>
              {s.name_kr && s.name_kr !== s.name && (
                <span className="block truncate text-xs text-dim">{s.name}</span>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/* ── 인라인 범례 바 (항상 표시) ── */
function InlineLegendBar() {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      {LEGEND_ITEMS.map((item) => (
        <span key={item.label} className="inline-flex items-center gap-1">
          <span
            className={`w-2 h-2 rounded-full ${item.dot} flex-shrink-0`}
            style={{ boxShadow: `0 0 4px ${item.glow}40` }}
          />
          <span className="text-xs text-dim">{item.label}</span>
        </span>
      ))}
    </div>
  );
}

/* ── 난이도 범례 컴포넌트 ── */
function DifficultyLegend() {
  const [open, setOpen] = useState(false);
  const [initialized, setInitialized] = useState(false);

  useEffect(() => {
    try {
      const seen = localStorage.getItem("quest_legend_seen");
      if (!seen) {
        setOpen(true);
        localStorage.setItem("quest_legend_seen", "1");
      }
    } catch { /* noop */ }
    setInitialized(true);
  }, []);

  return (
    <div className="relative">
      <button
        onClick={() => setOpen(!open)}
        className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-pixel transition-all ${
          open
            ? "pixel-btn"
            : "border-2 border-edge bg-surface text-dim hover:text-maple hover:border-maple"
        }`}
      >
        <span className="text-sm">&#x2753;</span>
        {open ? "색상 안내 닫기" : "색상 안내"}
      </button>
      {open && initialized && (
        <div className="pixel-panel absolute top-full left-0 mt-2 z-50 bg-surface p-4 min-w-[280px] animate-questFadeIn">
          <h4 className="text-xs font-pixel text-maple uppercase tracking-wider mb-3">난이도 색상 안내</h4>
          <div className="space-y-2">
            {LEGEND_ITEMS.map((item) => (
              <div key={item.label} className="flex items-center gap-2.5">
                <span
                  className={`w-2.5 h-2.5 rounded-full ${item.dot} flex-shrink-0`}
                  style={{ boxShadow: `0 0 6px ${item.glow}40` }}
                />
                <span className="text-sm text-ink font-medium w-14">{item.label}</span>
                <span className="text-xs text-dim">{item.desc}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

/* ── 난이도 도트 ── */
function DifficultyDot({ difficulty }: { difficulty: string | null | undefined }) {
  const diff = difficulty ? DIFFICULTY_MAP[difficulty] : null;
  if (!diff) return <span className="w-2.5 h-2.5 rounded-full bg-edge inline-block" />;
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className={`w-2.5 h-2.5 rounded-full ${diff.dot}`}
        style={{ boxShadow: `0 0 6px ${diff.glow}40` }}
      />
      <span className={`text-xs font-medium ${diff.color}`}>{diff.label}</span>
    </span>
  );
}

/* ── 레벨 프로그레스 바 ── */
function LevelBar({ level }: { level: number }) {
  const maxLv = 200;
  const pct = Math.min((level / maxLv) * 100, 100);
  let barColor = "from-emerald-500 to-emerald-400";
  if (level > 120) barColor = "from-red-500 to-red-400";
  else if (level > 70) barColor = "from-purple-500 to-purple-400";
  else if (level > 30) barColor = "from-blue-500 to-blue-400";

  return (
    <div className="flex items-center gap-2 min-w-[120px]">
      <span className="text-xs font-mono font-bold text-ink w-8 text-right">{level || "-"}</span>
      <div className="flex-1 h-1.5 bg-surface2 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full bg-gradient-to-r ${barColor} transition-all duration-500`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

/* ── 보상 칩 ── */
function RewardChips({ quest }: { quest: Quest }) {
  if (quest.data_status) return <span className="text-xs text-amber-900 dark:text-amber-200">{quest.data_status === "unconfirmed" ? "보상 미확인" : "조건 재검증 중"}</span>;
  const chips: { label: string; value: string; cls: string }[] = [];
  if (quest.exp_reward && quest.exp_reward > 0) {
    chips.push({ label: "EXP", value: quest.exp_reward.toLocaleString(), cls: "bg-blue-500/20 text-blue-800 dark:text-blue-300 border-blue-500/30" });
  }
  if (quest.meso_reward && quest.meso_reward > 0) {
    chips.push({ label: "메소", value: quest.meso_reward.toLocaleString(), cls: "bg-yellow-500/20 text-yellow-800 dark:text-yellow-300 border-yellow-500/30" });
  }
  if (quest.item_reward) {
    chips.push({ label: "", value: quest.item_reward, cls: "bg-green-500/20 text-green-800 dark:text-green-300 border-green-500/30" });
  }
  if (quest.extra_reward) {
    chips.push({ label: "", value: quest.extra_reward, cls: "bg-purple-500/20 text-purple-800 dark:text-purple-300 border-purple-500/30" });
  }
  if (chips.length === 0) return <span className="text-xs text-dim">-</span>;
  return (
    <div className="flex flex-wrap gap-1">
      {chips.map((c, i) => (
        <span key={i} className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded border text-xs font-medium ${c.cls}`}>
          {c.label && <span className="opacity-70">{c.label}</span>}
          {c.value}
        </span>
      ))}
    </div>
  );
}

/* ── 체인 퀘스트 배지 ── */
function ChainBadge({ quest }: { quest: Quest }) {
  if (!quest.is_chain) return null;
  return (
    <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-orange-500/15 border border-orange-500/30 text-orange-800 dark:text-orange-400 text-xs font-medium">
      <svg className="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
        <path d="M10 13a5 5 0 007.54.54l3-3a5 5 0 00-7.07-7.07l-1.72 1.71" strokeLinecap="round" strokeLinejoin="round"/>
        <path d="M14 11a5 5 0 00-7.54-.54l-3 3a5 5 0 007.07 7.07l1.71-1.71" strokeLinecap="round" strokeLinejoin="round"/>
      </svg>
      체인
    </span>
  );
}

/* ── 확장 상세 패널 ── */
function ExpandedDetail({ quest, onGoDetail }: { quest: Quest; onGoDetail: () => void }) {
  const chainQuests = quest.chain_quests && Array.isArray(quest.chain_quests) ? quest.chain_quests : [];

  return (
    <div className="px-4 pb-4 pt-1 animate-questFadeIn">
      <QuestDataWarning quest={quest} />
      <div className="pixel-panel grid grid-cols-1 md:grid-cols-3 gap-4 bg-surface2 p-4">
        {/* 왼쪽: 기본 정보 */}
        <div className="space-y-3">
          <h4 className="text-xs font-pixel text-dim uppercase tracking-wider">기본 정보</h4>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-dim">지역</span>
              <span className="text-ink">{quest.area}</span>
            </div>
            {quest.start_location && (
              <div className="flex justify-between">
                <span className="text-dim">시작 위치</span>
                <span className="text-ink">{quest.start_location}</span>
              </div>
            )}
            {quest.quest_type && (
              <div className="flex justify-between">
                <span className="text-dim">유형</span>
                <span className="text-ink">{quest.quest_type}</span>
              </div>
            )}
            {quest.difficulty && (
              <div className="flex justify-between">
                <span className="text-dim">난이도</span>
                <DifficultyDot difficulty={quest.difficulty} />
              </div>
            )}
          </div>
        </div>

        {/* 가운데: 조건 & 팁 */}
        <div className="space-y-3">
          <h4 className="text-xs font-pixel text-dim uppercase tracking-wider">퀘스트 조건 / 팁</h4>
          {quest.quest_conditions && quest.quest_conditions.length > 0 ? (
            <ul className="space-y-1.5">
              {quest.quest_conditions.map((cond, i) => {
                const isNum = /^\d+$/.test(cond);
                return (
                  <li key={i} className="flex items-start gap-2 text-sm">
                    <span className={`w-1.5 h-1.5 rounded-full mt-1.5 flex-shrink-0 ${isNum ? "bg-yellow-500" : "bg-amber-400"}`} />
                    <span className={isNum ? "text-yellow-800 dark:text-yellow-400/80" : "text-ink"}>
                      {isNum ? `조건 아이템 ${cond}개` : cond}
                    </span>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="text-xs text-dim">조건 정보 없음</p>
          )}
          {quest.tip && (
            <div className="border-t border-edge/40 pt-2 mt-2">
              <span className="text-xs text-dim uppercase block mb-1">TIP</span>
              <p className="text-xs text-dim leading-relaxed">{quest.tip}</p>
            </div>
          )}
          {quest.note && (
            <div className="border-t border-edge/40 pt-2 mt-2">
              <span className="text-xs text-dim uppercase block mb-1">NOTE</span>
              <p className="text-xs text-dim leading-relaxed">{quest.note}</p>
            </div>
          )}
        </div>

        {/* 오른쪽: 보상 & 체인 */}
        <div className="space-y-3">
          <h4 className="text-xs font-pixel text-dim uppercase tracking-wider">보상</h4>
          <div className="space-y-1.5 text-sm">
            {quest.exp_reward && quest.exp_reward > 0 && (
              <div className="flex items-center justify-between">
                <span className="text-blue-800 dark:text-blue-400">EXP</span>
                <span className="font-mono text-blue-800 dark:text-blue-300">{quest.exp_reward.toLocaleString()}</span>
              </div>
            )}
            {quest.meso_reward && quest.meso_reward > 0 && (
              <div className="flex items-center justify-between">
                <span className="text-yellow-800 dark:text-yellow-400">메소</span>
                <span className="font-mono text-yellow-800 dark:text-yellow-300">{quest.meso_reward.toLocaleString()}</span>
              </div>
            )}
            {quest.item_reward && (
              <div className="flex items-center justify-between">
                <span className="text-green-800 dark:text-green-400">아이템</span>
                <span className="text-green-800 dark:text-green-300">{quest.item_reward}</span>
              </div>
            )}
            {quest.extra_reward && (
              <div className="flex items-center justify-between">
                <span className="text-purple-800 dark:text-purple-400">추가 보상</span>
                <span className="text-purple-800 dark:text-purple-300">{quest.extra_reward}</span>
              </div>
            )}
            {!quest.exp_reward && !quest.meso_reward && !quest.item_reward && !quest.extra_reward && (
              <p className="text-xs text-dim">보상 정보 없음</p>
            )}
          </div>

          {/* 체인 퀘스트 연결 */}
          {chainQuests.length > 0 && (
            <div className="border-t border-edge/40 pt-3 mt-2">
              <h4 className="text-xs font-pixel text-dim uppercase tracking-wider mb-2">체인 퀘스트</h4>
              <div className="space-y-1.5">
                {chainQuests.map((cq) => (
                  <div key={cq.id} className="flex items-center gap-1.5 text-xs">
                    <svg className="w-3 h-3 text-maple" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth={2}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M13 7l5 5m0 0l-5 5m5-5H6" />
                    </svg>
                    <span className="text-ink">{cq.name}</span>
                    <span className="text-dim ml-auto">Lv.{cq.level_req}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 상세보기 버튼 */}
          <button
            onClick={onGoDetail}
            className="pixel-btn w-full mt-2 px-4 py-2 text-xs font-pixel"
          >
            상세 페이지 보기 &rarr;
          </button>
        </div>
      </div>
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════
   리스트 뷰 (기존 /quests)
   ══════════════════════════════════════════════════════════════════════ */
function QuestsListView({
  quests,
  total,
  loading,
  completed,
  favorites,
  toggleCompleted,
  toggleFavorite,
  filterValues,
  updateFilter,
  sortValue,
  setSortValue,
  hideCompleted,
  setHideCompleted,
  showFavoritesOnly,
  setShowFavoritesOnly,
  page,
  perPage,
  setPage,
}: {
  quests: Quest[];
  total: number;
  loading: boolean;
  completed: Set<number>;
  favorites: Set<number>;
  toggleCompleted: (id: number) => void;
  toggleFavorite: (id: number) => void;
  filterValues: Record<string, string>;
  updateFilter: (key: string, value: string) => void;
  sortValue: string;
  setSortValue: (v: string) => void;
  hideCompleted: boolean;
  setHideCompleted: (v: boolean) => void;
  showFavoritesOnly: boolean;
  setShowFavoritesOnly: (v: boolean) => void;
  page: number;
  perPage: number;
  setPage: (p: number) => void;
}) {
  const router = useRouter();

  const displayQuests = useMemo(() => {
    let filtered = quests;
    if (hideCompleted) filtered = filtered.filter((q) => !completed.has(q.id));
    if (showFavoritesOnly) filtered = filtered.filter((q) => favorites.has(q.id));
    return filtered;
  }, [quests, hideCompleted, showFavoritesOnly, completed, favorites]);

  const currentArea = filterValues.area || "";

  return (
    <div className="flex gap-4 min-h-[calc(100vh-160px)]">
      {/* 좌측 사이드바: 지역 버튼 */}
      <aside className="hidden lg:block w-48 flex-shrink-0">
        <div className="sticky top-20 space-y-1">
          <h2 className="text-xs font-pixel text-dim uppercase tracking-wider mb-2 px-2">지역</h2>
          {AREA_BUTTONS.map((area) => (
            <button
              key={area.value}
              onClick={() => updateFilter("area", area.value)}
              className={`w-full text-left px-3 py-2 text-sm transition-all duration-150 ${
                currentArea === area.value
                  ? "pixel-btn font-pixel"
                  : "font-pixel text-dim hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)] hover:text-maple"
              }`}
            >
              {area.label}
            </button>
          ))}

          {/* 보상 있는 퀘스트만 */}
          <div className="pt-3 border-t border-edge/40 mt-3">
            <label className="flex items-center gap-2 px-3 py-1.5 cursor-pointer text-sm text-dim hover:text-ink">
              <input
                type="checkbox"
                checked={filterValues.has_rewards === "1"}
                onChange={(e) => updateFilter("has_rewards", e.target.checked ? "1" : "")}
                className="rounded border-edge bg-surface2 text-maple focus:ring-maple"
              />
              보상있는 퀘스트만
            </label>
          </div>

          {/* 정렬 */}
          <div className="pt-2">
            <select
              value={sortValue}
              aria-label="퀘스트 정렬"
              onChange={(e) => setSortValue(e.target.value)}
              className="pixel-input w-full px-3 py-1.5 text-xs"
            >
              <option value="">레벨 오름차순</option>
              <option value="level_desc">레벨 내림차순</option>
              <option value="exp_reward">경험치 보상순</option>
              <option value="meso_reward">메소 보상순</option>
              <option value="name">이름순</option>
            </select>
          </div>
        </div>
      </aside>

      {/* 메인 콘텐츠 */}
      <div className="flex-1 min-w-0">
        {/* 상단 컨트롤 바 */}
        <div className="pixel-panel p-3 mb-4">
          <div className="flex flex-wrap items-center gap-3">
            {/* 완료 숨기기 */}
            <button
              onClick={() => setHideCompleted(!hideCompleted)}
              className={`px-3 py-1.5 text-xs font-pixel transition-colors ${
                hideCompleted
                  ? "pixel-btn"
                  : "border-2 border-edge bg-surface2 text-dim hover:text-maple"
              }`}
            >
              {hideCompleted ? "완료 숨김 중" : "완료 숨기기"}
            </button>

            {/* 즐겨찾기만 */}
            <button
              onClick={() => setShowFavoritesOnly(!showFavoritesOnly)}
              className={`px-3 py-1.5 text-xs font-pixel transition-colors ${
                showFavoritesOnly
                  ? "bg-yellow-500 text-black border-2 border-edge"
                  : "border-2 border-edge bg-surface2 text-dim hover:text-maple"
              }`}
            >
              {showFavoritesOnly ? "\u2605 즐겨찾기만" : "\u2606 즐겨찾기"}
            </button>

            {/* 범례 */}
            <DifficultyLegend />

            {/* 레벨 범위 */}
            <div className="flex items-center gap-1.5">
              <span className="text-xs text-dim">Lv</span>
              <input
                type="number"
                value={filterValues.level_min || ""}
                onChange={(e) => updateFilter("level_min", e.target.value)}
                placeholder="min"
                className="pixel-input w-16 px-2 py-1.5 text-xs"
              />
              <span className="text-xs text-dim">~</span>
              <input
                type="number"
                value={filterValues.level_max || ""}
                onChange={(e) => updateFilter("level_max", e.target.value)}
                placeholder="max"
                className="pixel-input w-16 px-2 py-1.5 text-xs"
              />
            </div>

            {/* 검색 */}
            <div className="flex-1 min-w-[180px]">
              <QuestSearchInput
                value={filterValues.q || ""}
                onChange={(value) => updateFilter("q", value)}
                placeholder="퀘스트 검색..."
                compact
              />
            </div>

            {/* Mobile area selector */}
            <div className="lg:hidden">
              <select
                value={currentArea}
                aria-label="퀘스트 지역"
                onChange={(e) => updateFilter("area", e.target.value)}
                className="pixel-input px-2 py-1.5 text-xs"
              >
                {AREA_BUTTONS.map((a) => (
                  <option key={a.value} value={a.value}>{a.label}</option>
                ))}
              </select>
            </div>

            {/* Total count */}
            <span className="text-xs text-dim ml-auto">
              총 {total.toLocaleString()}건
            </span>
          </div>
        </div>

        {/* 인라인 범례 바 */}
        <div className="pixel-panel bg-surface px-3 py-2 mb-3">
          <InlineLegendBar />
        </div>

        {/* 퀘스트 리스트 */}
        {loading ? (
          <div className="text-center py-16 text-dim">
            <div className="inline-block w-8 h-8 border-4 border-edge border-t-maple rounded-full animate-spin mb-3" />
            <p>로딩 중...</p>
          </div>
        ) : displayQuests.length === 0 ? (
          <div className="text-center py-16 text-dim">
            <p className="text-lg mb-1">검색 결과가 없습니다</p>
            <p className="text-sm">필터 조건을 변경해보세요</p>
          </div>
        ) : (
          <div className="space-y-2">
            {displayQuests.map((quest) => (
              <QuestCard
                key={quest.id}
                quest={quest}
                onClick={() => router.push(`/quests/${quest.id}`)}
                checked={completed.has(quest.id)}
                onToggleCheck={() => toggleCompleted(quest.id)}
                favorited={favorites.has(quest.id)}
                onToggleFavorite={() => toggleFavorite(quest.id)}
              />
            ))}
          </div>
        )}

        {/* 페이지네이션 */}
        <Pagination page={page} totalPages={Math.ceil(total / perPage)} onChange={setPage} />
      </div>
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════
   테이블 뷰 (기존 /quests-beta)
   ══════════════════════════════════════════════════════════════════════ */
function QuestsTableView({
  quests,
  total,
  loading,
  completed,
  favorites,
  toggleCompleted,
  toggleFavorite,
  filterValues,
  updateFilter,
  hideCompleted,
  setHideCompleted,
  showFavOnly,
  setShowFavOnly,
  page,
  perPage,
  setPage,
}: {
  quests: Quest[];
  total: number;
  loading: boolean;
  completed: Set<number>;
  favorites: Set<number>;
  toggleCompleted: (id: number) => void;
  toggleFavorite: (id: number) => void;
  filterValues: Record<string, string>;
  updateFilter: (key: string, value: string) => void;
  hideCompleted: boolean;
  setHideCompleted: (v: boolean) => void;
  showFavOnly: boolean;
  setShowFavOnly: (v: boolean) => void;
  page: number;
  perPage: number;
  setPage: (p: number) => void;
}) {
  const router = useRouter();
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [viewMode, setViewMode] = useState<"table" | "grid">("table");
  const tableRef = useRef<HTMLDivElement>(null);

  const displayQuests = useMemo(() => {
    let filtered = quests;
    if (hideCompleted) filtered = filtered.filter((q) => !completed.has(q.id));
    if (showFavOnly) filtered = filtered.filter((q) => favorites.has(q.id));
    return filtered;
  }, [quests, hideCompleted, showFavOnly, completed, favorites]);

  const currentArea = filterValues.area || "";
  const currentSort = filterValues.sort || "";

  /* 통계 바 */
  const stats = useMemo(() => {
    const totalExp = displayQuests.reduce((s, q) => s + (q.exp_reward || 0), 0);
    const completedCount = displayQuests.filter((q) => completed.has(q.id)).length;
    return { totalExp, completedCount };
  }, [displayQuests, completed]);

  return (
    <div className="space-y-4">
      {/* Hero Header */}
      <div className="pixel-panel relative overflow-hidden bg-surface p-6">
        <div
          className="absolute inset-0 opacity-30"
          style={{
            backgroundImage: "radial-gradient(circle, rgba(255,255,255,0.03) 1px, transparent 1px)",
            backgroundSize: "24px 24px",
          }}
        />
        <div className="relative flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl md:text-3xl font-pixel text-ink tracking-tight">
              퀘스트 데이터베이스
            </h1>
            <p className="text-sm text-dim mt-1">메이플랜드 전체 퀘스트를 인터랙티브 테이블로 탐색하세요</p>
            <Link href="/skill-quests" className="mt-3 inline-block text-sm text-maple hover:underline">직업별 스킬 획득 퀘스트 · 선행·준비물·공략 →</Link>
          </div>
          {/* 미니 통계 */}
          <div className="flex gap-4 text-center">
            <div className="pixel-panel bg-surface2 px-4 py-2">
              <div className="text-lg font-bold text-ink">{total.toLocaleString()}</div>
              <div className="text-xs font-pixel text-dim uppercase">전체 퀘스트</div>
            </div>
            <div className="pixel-panel bg-surface2 px-4 py-2">
              <div className="text-lg font-bold text-emerald-400">{stats.completedCount}</div>
              <div className="text-xs font-pixel text-dim uppercase">완료</div>
            </div>
            <div className="pixel-panel bg-surface2 px-4 py-2">
              <div className="text-lg font-bold text-blue-800 dark:text-blue-400">{stats.totalExp.toLocaleString()}</div>
              <div className="text-xs font-pixel text-dim uppercase">페이지 총 EXP</div>
            </div>
          </div>
        </div>
      </div>

      <DatasetComparisonNotice type="quest" />

      {/* 필터 바 (sticky) */}
      <div className="pixel-panel bg-surface p-4 space-y-3 sticky top-[64px] z-30">
        {/* 첫 번째 줄: 지역 탭 */}
        <div className="flex items-center gap-1 overflow-x-auto pb-1 quest-scrollbar-thin">
          {AREAS_BETA.map((area) => (
            <button
              key={area.value}
              onClick={() => updateFilter("area", area.value)}
              className={`flex-shrink-0 flex items-center gap-1.5 px-3 py-1.5 text-sm transition-all duration-200 ${
                currentArea === area.value
                  ? "pixel-btn font-pixel"
                  : "font-pixel text-dim hover:text-maple hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)]"
              }`}
            >
              <span className="text-base">{area.icon}</span>
              <span>{area.label}</span>
            </button>
          ))}
        </div>

        {/* 두 번째 줄: 검색 + 레벨 + 정렬 + 뷰 모드 */}
        <div className="flex flex-wrap items-center gap-2">
          {/* 검색 */}
          <div className="flex-1 min-w-[200px]">
            <QuestSearchInput
              value={filterValues.q || ""}
              onChange={(value) => updateFilter("q", value)}
              placeholder="퀘스트 이름, 위치, 보상 검색..."
              icon
            />
          </div>

          {/* 레벨 범위 */}
          <div className="flex items-center gap-1.5 border-2 border-edge bg-surface2 px-3 py-1">
            <span className="text-xs text-dim font-medium">LV</span>
            <input
              type="number"
              value={filterValues.level_min || ""}
              onChange={(e) => updateFilter("level_min", e.target.value)}
              placeholder="0"
              className="w-12 bg-transparent text-sm text-ink text-center focus:outline-none [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
            />
            <span className="text-dim">~</span>
            <input
              type="number"
              value={filterValues.level_max || ""}
              onChange={(e) => updateFilter("level_max", e.target.value)}
              placeholder="200"
              className="w-12 bg-transparent text-sm text-ink text-center focus:outline-none [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
            />
          </div>

          {/* 정렬 */}
          <div className="relative">
            <select
              value={currentSort}
              aria-label="퀘스트 표 정렬"
              onChange={(e) => updateFilter("sort", e.target.value)}
              className="pixel-input appearance-none pl-3 pr-8 py-2 text-sm cursor-pointer"
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
            <svg className="absolute right-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-dim pointer-events-none" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
            </svg>
          </div>

          {/* 보상 필터 */}
          <button
            onClick={() => updateFilter("has_rewards", filterValues.has_rewards === "1" ? "" : "1")}
            className={`flex items-center gap-1.5 px-3 py-2 text-sm font-pixel transition-all border-2 ${
              filterValues.has_rewards === "1"
                ? "bg-amber-500/20 border-amber-500/40 text-amber-800 dark:text-amber-400"
                : "border-edge bg-surface2 text-dim hover:text-maple"
            }`}
          >
            <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            보상
          </button>

          {/* 완료 숨기기 */}
          <button
            onClick={() => setHideCompleted(!hideCompleted)}
            className={`flex items-center gap-1.5 px-3 py-2 text-sm font-pixel transition-all border-2 ${
              hideCompleted
                ? "bg-emerald-500/20 border-emerald-500/40 text-emerald-400"
                : "border-edge bg-surface2 text-dim hover:text-maple"
            }`}
          >
            <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M3.98 8.223A10.477 10.477 0 001.934 12C3.226 16.338 7.244 19.5 12 19.5c.993 0 1.953-.138 2.863-.395M6.228 6.228A10.45 10.45 0 0112 4.5c4.756 0 8.773 3.162 10.065 7.498a10.523 10.523 0 01-4.293 5.774M6.228 6.228L3 3m3.228 3.228l3.65 3.65m7.894 7.894L21 21m-3.228-3.228l-3.65-3.65m0 0a3 3 0 10-4.243-4.243m4.242 4.242L9.88 9.88" />
            </svg>
            완료 숨김
          </button>

          {/* 즐겨찾기만 */}
          <button
            onClick={() => setShowFavOnly(!showFavOnly)}
            className={`flex items-center gap-1.5 px-3 py-2 text-sm font-pixel transition-all border-2 ${
              showFavOnly
                ? "bg-yellow-500/20 border-yellow-500/40 text-yellow-800 dark:text-yellow-400"
                : "border-edge bg-surface2 text-dim hover:text-maple"
            }`}
          >
            {showFavOnly ? "\u2605" : "\u2606"}
          </button>

          {/* 범례 */}
          <DifficultyLegend />

          {/* 뷰 모드 토글 */}
          <div className="flex border-2 border-edge bg-surface2 overflow-hidden">
            <button
              onClick={() => setViewMode("table")}
              className={`px-2.5 py-2 transition-colors ${viewMode === "table" ? "bg-[color-mix(in_srgb,var(--c-maple)_14%,transparent)] text-maple" : "text-dim hover:text-maple"}`}
              title="테이블 뷰"
            >
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                <rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 9h18M3 15h18M9 3v18" />
              </svg>
            </button>
            <button
              onClick={() => setViewMode("grid")}
              className={`px-2.5 py-2 transition-colors ${viewMode === "grid" ? "bg-[color-mix(in_srgb,var(--c-maple)_14%,transparent)] text-maple" : "text-dim hover:text-maple"}`}
              title="그리드 뷰"
            >
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                <rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      {/* 인라인 범례 바 */}
      <div className="pixel-panel bg-surface px-3 py-2 mb-3">
        <InlineLegendBar />
      </div>

      {/* 콘텐츠 */}
      {loading ? (
        <div className="flex flex-col items-center justify-center py-24 gap-3">
          <div className="relative w-12 h-12">
            <div className="absolute inset-0 border-4 border-edge rounded-full" />
            <div className="absolute inset-0 border-4 border-transparent border-t-maple rounded-full animate-spin" />
          </div>
          <span className="text-sm text-dim">퀘스트 데이터 로딩 중...</span>
        </div>
      ) : displayQuests.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-24 gap-3">
          <div className="pixel-panel w-16 h-16 bg-surface2 flex items-center justify-center text-3xl text-dim">
            ?
          </div>
          <p className="text-ink font-medium">검색 결과가 없습니다</p>
          <p className="text-sm text-dim">필터 조건을 변경해보세요</p>
        </div>
      ) : viewMode === "table" ? (
        /* 테이블 뷰 */
        <div ref={tableRef} className="pixel-panel bg-surface overflow-hidden">
          {/* 테이블 헤더 */}
          <div className="hidden md:grid grid-cols-[40px_40px_1fr_120px_100px_160px_80px] gap-2 px-4 py-2.5 bg-surface2 border-b-2 border-edge text-xs font-pixel text-dim uppercase tracking-wider">
            <div />
            <div />
            <div>퀘스트</div>
            <div>레벨</div>
            <div>난이도</div>
            <div>보상</div>
            <div className="text-center">상태</div>
          </div>

          {/* 테이블 행 */}
          <div className="divide-y divide-edge/40">
            {displayQuests.map((quest) => {
              const isExpanded = expandedId === quest.id;
              const isCompleted = completed.has(quest.id);
              const isFav = favorites.has(quest.id);
              const level = quest.level_req || 0;

              return (
                <div
                  key={quest.id}
                  className={`transition-all duration-150 ${isCompleted ? "opacity-50" : ""} ${isExpanded ? "bg-surface2" : "hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)]"}`}
                >
                  {/* 메인 행 */}
                  <div
                    className="grid grid-cols-1 md:grid-cols-[40px_40px_1fr_120px_100px_160px_80px] gap-2 px-4 py-3 items-center cursor-pointer group"
                    onClick={() => setExpandedId(isExpanded ? null : quest.id)}
                  >
                    {/* 즐겨찾기 */}
                    <button
                      onClick={(e) => { e.stopPropagation(); toggleFavorite(quest.id); }}
                      className={`hidden md:block text-center text-lg leading-none transition-all ${isFav ? "text-yellow-800 dark:text-yellow-400 scale-110" : "text-dim group-hover:text-ink"}`}
                    >
                      {isFav ? "\u2605" : "\u2606"}
                    </button>

                    {/* 난이도 도트 */}
                    <div className="hidden md:flex items-center justify-center">
                      <span className={`w-2.5 h-2.5 rounded-full ${quest.difficulty && DIFFICULTY_MAP[quest.difficulty] ? DIFFICULTY_MAP[quest.difficulty].dot : "bg-edge"}`}
                        style={quest.difficulty && DIFFICULTY_MAP[quest.difficulty] ? { boxShadow: `0 0 6px ${DIFFICULTY_MAP[quest.difficulty].glow}40` } : undefined}
                      />
                    </div>

                    {/* 퀘스트 이름 */}
                    <div className="min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="md:hidden flex items-center gap-1.5">
                          <button
                            onClick={(e) => { e.stopPropagation(); toggleFavorite(quest.id); }}
                            className={`text-lg leading-none ${isFav ? "text-yellow-800 dark:text-yellow-400" : "text-dim"}`}
                          >
                            {isFav ? "\u2605" : "\u2606"}
                          </button>
                          <DifficultyDot difficulty={quest.difficulty} />
                        </span>
                        <span className={`font-semibold text-sm text-ink group-hover:text-maple transition-colors ${isCompleted ? "line-through" : ""}`}>
                          {quest.name}
                        </span>
                        <ChainBadge quest={quest} />
                      </div>
                      <div className="md:hidden flex items-center gap-3 mt-1 text-xs text-dim">
                        <span>{level > 0 ? `Lv.${level}` : '레벨 미확인'}</span>
                        <span>{quest.area}</span>
                        {quest.quest_type && <span>{quest.quest_type}</span>}
                      </div>
                    </div>

                    {/* 레벨 바 */}
                    <div className="hidden md:block">
                      <LevelBar level={level} />
                    </div>

                    {/* 난이도 */}
                    <div className="hidden md:block">
                      {quest.difficulty ? (
                        <DifficultyDot difficulty={quest.difficulty} />
                      ) : quest.quest_type && quest.quest_type !== "일반" ? (
                        <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${
                          quest.quest_type === "반복" ? "bg-amber-500/15 text-amber-800 dark:text-amber-400" :
                          quest.quest_type === "히든" ? "bg-pink-500/15 text-pink-400" :
                          quest.quest_type === "월드이동" ? "bg-purple-500/15 text-purple-800 dark:text-purple-400" :
                          "bg-surface2 text-dim"
                        }`}>
                          {quest.quest_type}
                        </span>
                      ) : null}
                    </div>

                    {/* 보상 */}
                    <div className="hidden md:block">
                      <RewardChips quest={quest} />
                    </div>

                    {/* 상태(완료) */}
                    <div className="hidden md:flex items-center justify-center gap-2">
                      <button
                        onClick={(e) => { e.stopPropagation(); toggleCompleted(quest.id); }}
                        className={`w-5 h-5 rounded border-2 flex items-center justify-center transition-all ${
                          isCompleted
                            ? "bg-emerald-500 border-emerald-500 text-white scale-110"
                            : "border-edge hover:border-maple group-hover:border-edge"
                        }`}
                      >
                        {isCompleted && (
                          <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                          </svg>
                        )}
                      </button>
                      <svg
                        className={`w-4 h-4 text-dim group-hover:text-ink transition-all duration-200 ${isExpanded ? "rotate-180 text-maple" : ""}`}
                        fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth={2}
                      >
                        <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                      </svg>
                    </div>

                    {/* 모바일 전용 버튼 */}
                    <div className="md:hidden flex items-center gap-2 mt-1">
                      <button
                        onClick={(e) => { e.stopPropagation(); toggleCompleted(quest.id); }}
                        className={`w-5 h-5 rounded border-2 flex items-center justify-center ${isCompleted ? "bg-emerald-500 border-emerald-500 text-white" : "border-edge"}`}
                      >
                        {isCompleted && (
                          <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                          </svg>
                        )}
                      </button>
                      <RewardChips quest={quest} />
                      <svg
                        className={`w-4 h-4 text-dim ml-auto transition-all duration-200 ${isExpanded ? "rotate-180 text-maple" : ""}`}
                        fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth={2}
                      >
                        <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                      </svg>
                    </div>
                  </div>

                  {/* 확장 상세 */}
                  {isExpanded && (
                    <ExpandedDetail
                      quest={quest}
                      onGoDetail={() => router.push(`/quests/${quest.id}`)}
                    />
                  )}
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        /* 그리드 뷰 */
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {displayQuests.map((quest) => {
            const isCompleted = completed.has(quest.id);
            const isFav = favorites.has(quest.id);
            const level = quest.level_req || 0;
            const hasRewards = (quest.exp_reward && quest.exp_reward > 0) || (quest.meso_reward && quest.meso_reward > 0);
            const diff = quest.difficulty ? DIFFICULTY_MAP[quest.difficulty] : null;
            const borderCls = diff ? diff.bg.split(" ")[1] : "border-edge";

            return (
              <div
                key={quest.id}
                onClick={() => router.push(`/quests/${quest.id}`)}
                className={`pixel-card relative group bg-surface overflow-hidden cursor-pointer ${
                  isCompleted ? "opacity-50 border-edge" : borderCls
                }`}
              >
                {/* 상단 컬러 스트립 */}
                <div className={`h-1 ${diff ? diff.dot : "bg-edge"}`} />

                <div className="p-4 space-y-3">
                  {/* 헤더 */}
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-xs font-mono font-bold text-dim">{level > 0 ? `Lv.${level}` : '레벨 미확인'}</span>
                        <DifficultyDot difficulty={quest.difficulty} />
                        <ChainBadge quest={quest} />
                      </div>
                      <h3 className={`font-bold text-sm text-ink group-hover:text-maple transition-colors leading-snug ${isCompleted ? "line-through" : ""}`}>
                        {quest.name}
                      </h3>
                    </div>
                    <div className="flex items-center gap-1.5 flex-shrink-0">
                      <button
                        onClick={(e) => { e.stopPropagation(); toggleFavorite(quest.id); }}
                        className={`text-lg leading-none transition-colors ${isFav ? "text-yellow-800 dark:text-yellow-400" : "text-dim hover:text-yellow-500"}`}
                      >
                        {isFav ? "\u2605" : "\u2606"}
                      </button>
                      <button
                        onClick={(e) => { e.stopPropagation(); toggleCompleted(quest.id); }}
                        className={`w-5 h-5 rounded border-2 flex items-center justify-center transition-colors ${
                          isCompleted ? "bg-emerald-500 border-emerald-500 text-white" : "border-edge hover:border-maple"
                        }`}
                      >
                        {isCompleted && (
                          <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                          </svg>
                        )}
                      </button>
                    </div>
                  </div>

                  {/* 메타 정보 */}
                  <div className="flex flex-wrap gap-2 text-xs text-dim">
                    <span className="flex items-center gap-1">
                      <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth={2}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                        <path strokeLinecap="round" strokeLinejoin="round" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                      </svg>
                      {quest.area}
                    </span>
                    {quest.start_location && (
                      <span className="flex items-center gap-1">
                        <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth={2}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                        </svg>
                        {quest.start_location}
                      </span>
                    )}
                    {quest.quest_type && quest.quest_type !== "일반" && (
                      <span className={`px-1.5 py-0.5 rounded ${
                        quest.quest_type === "반복" ? "bg-amber-500/15 text-amber-800 dark:text-amber-400" :
                        quest.quest_type === "히든" ? "bg-pink-500/15 text-pink-400" :
                        quest.quest_type === "월드이동" ? "bg-purple-500/15 text-purple-800 dark:text-purple-400" :
                        "bg-surface2 text-dim"
                      }`}>
                        {quest.quest_type}
                      </span>
                    )}
                  </div>

                  {/* 보상 */}
                  {hasRewards && (
                    <div className="pt-2 border-t border-edge/40">
                      <RewardChips quest={quest} />
                    </div>
                  )}

                  {/* 팁 미리보기 */}
                  {quest.tip && (
                    <p className="text-xs text-dim line-clamp-2 leading-relaxed">
                      {quest.tip}
                    </p>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* 페이지네이션 */}
      <Pagination page={page} totalPages={Math.ceil(total / perPage)} onChange={setPage} />
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════
   메인 통합 컴포넌트
   ══════════════════════════════════════════════════════════════════════ */
function QuestsPageContent() {
  const [activeTab, setActiveTab] = useState<"list" | "table">("list");
  const { filterValues, page, sortValue, setFilterValues, setPage, setSortValue } = useQueryState();
  const [quests, setQuests] = useState<Quest[]>([]);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [hideCompleted, setHideCompleted] = useState(false);
  const [showFavoritesOnly, setShowFavoritesOnly] = useState(false);
  const { set: completed, toggle: toggleCompleted } = useLocalSet("completedQuests");
  const { set: favorites, toggle: toggleFavorite } = useLocalSet("favoriteQuests");
  const perPage = 20;

  // localStorage 에서 탭 복원
  useEffect(() => {
    try {
      const stored = localStorage.getItem("questViewTab");
      if (stored === "list" || stored === "table") setActiveTab(stored);
    } catch { /* noop */ }
  }, []);

  const handleTabChange = (tab: "list" | "table") => {
    setActiveTab(tab);
    try {
      localStorage.setItem("questViewTab", tab);
    } catch { /* noop */ }
  };

  // Load quests - 두 뷰가 같은 API 결과를 공유
  useEffect(() => {
    let cancelled = false;
    setLoading(true); setError(false);
    getQuests({ page, per_page: perPage, sort: sortValue || undefined, ...filterValues })
      .then((d) => {
        if (!cancelled) { setQuests(d.quests); setTotal(d.total); }
      })
      .catch(() => { if (!cancelled) { setQuests([]); setTotal(0); setError(true); } })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [page, filterValues, sortValue, retry]);

  const updateFilter = (key: string, value: string) => {
    setFilterValues({ ...filterValues, [key]: value });
  };

  return (
    <div className="space-y-4">
      <BattleMageKnownIssue />
      <div className="border-2 border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-900 dark:text-amber-200">
        현재 퀘스트 DB는 실제 메랜 퀘스트 ID가 아닌 임시 ID 기반 데이터입니다. 메랜디비 기준 정규 퀘스트 DB로 리빌드하기 전까지는 목록/보상/선행조건을 참고용으로만 봐주세요.
      </div>
      {/* 탭 바 */}
      <div className="flex items-center gap-1 pixel-panel bg-surface p-1 w-fit">
        <button
          onClick={() => handleTabChange("list")}
          className={`flex items-center gap-2 px-4 py-2 text-sm transition-all duration-200 ${
            activeTab === "list"
              ? "pixel-btn font-pixel"
              : "font-pixel text-dim hover:text-maple"
          }`}
        >
          <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
          </svg>
          리스트
        </button>
        <button
          onClick={() => handleTabChange("table")}
          className={`flex items-center gap-2 px-4 py-2 text-sm transition-all duration-200 ${
            activeTab === "table"
              ? "pixel-btn font-pixel"
              : "font-pixel text-dim hover:text-maple"
          }`}
        >
          <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
            <rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 9h18M3 15h18M9 3v18" />
          </svg>
          테이블
        </button>
      </div>

      {error && <div role="alert" className="pixel-panel p-4 text-center"><p>퀘스트를 불러오지 못했습니다.</p><button onClick={() => setRetry((v) => v + 1)} className="mt-2 text-maple">다시 시도</button></div>}
      {/* 뷰 렌더링 */}
      {activeTab === "list" ? (
        <QuestsListView
          quests={quests}
          total={total}
          loading={loading}
          completed={completed}
          favorites={favorites}
          toggleCompleted={toggleCompleted}
          toggleFavorite={toggleFavorite}
          filterValues={filterValues}
          updateFilter={updateFilter}
          sortValue={sortValue}
          setSortValue={setSortValue}
          hideCompleted={hideCompleted}
          setHideCompleted={setHideCompleted}
          showFavoritesOnly={showFavoritesOnly}
          setShowFavoritesOnly={setShowFavoritesOnly}
          page={page}
          perPage={perPage}
          setPage={setPage}
        />
      ) : (
        <QuestsTableView
          quests={quests}
          total={total}
          loading={loading}
          completed={completed}
          favorites={favorites}
          toggleCompleted={toggleCompleted}
          toggleFavorite={toggleFavorite}
          filterValues={filterValues}
          updateFilter={updateFilter}
          hideCompleted={hideCompleted}
          setHideCompleted={setHideCompleted}
          showFavOnly={showFavoritesOnly}
          setShowFavOnly={setShowFavoritesOnly}
          page={page}
          perPage={perPage}
          setPage={setPage}
        />
      )}

      {/* 커스텀 스타일 */}
      <style dangerouslySetInnerHTML={{ __html: `
        @keyframes questFadeIn {
          from { opacity: 0; transform: translateY(-8px); }
          to { opacity: 1; transform: translateY(0); }
        }
        .animate-questFadeIn {
          animation: questFadeIn 0.2s ease-out;
        }
        .quest-scrollbar-thin::-webkit-scrollbar {
          height: 4px;
        }
        .quest-scrollbar-thin::-webkit-scrollbar-track {
          background: transparent;
        }
        .quest-scrollbar-thin::-webkit-scrollbar-thumb {
          background: rgba(148, 163, 184, 0.2);
          border-radius: 2px;
        }
      ` }} />
    </div>
  );
}

/* ── 페이지 export ── */
export default function QuestsPage() {
  return (
    <Suspense
      fallback={
        <div className="flex flex-col items-center justify-center py-24 gap-3">
          <div className="relative w-12 h-12">
            <div className="absolute inset-0 border-4 border-edge rounded-full" />
            <div className="absolute inset-0 border-4 border-transparent border-t-maple rounded-full animate-spin" />
          </div>
          <span className="text-sm text-dim">로딩 중...</span>
        </div>
      }
    >
      <NeoTokyoLink section="quests" />
      <QuestsPageContent />
    </Suspense>
  );
}
