"use client";

import PageGuide from "@/components/PageGuide";
import { EXP_GUIDE } from "@/lib/pageGuides";
import { useState, useMemo } from "react";
import HuntLedger from "./HuntLedger";

// 레벨별 필요 경험치 — 단일 소스 lib/expTable.ts 공유 (브레인 성장 예측과 동일 테이블)
import { EXP_TABLE, getCumulativeExp } from "@/lib/expTable";

function formatNumber(n: number): string {
  return n.toLocaleString("ko-KR");
}

function formatExpShort(n: number): string {
  if (n >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(1)}억`;
  if (n >= 100_000_000) return `${(n / 100_000_000).toFixed(1)}천만`;
  if (n >= 10_000) return `${(n / 10_000).toFixed(0)}만`;
  return formatNumber(n);
}

type Tab = "table" | "hunt" | "goal";

export default function ExpPage() {
  const [activeTab, setActiveTab] = useState<Tab>("hunt");

  return (
    <div className="max-w-4xl mx-auto">
      <div className="flex flex-wrap items-center gap-3 mb-1">
        <h1 className="text-2xl font-bold font-pixel">경험치 계산기</h1>
        <PageGuide guide={EXP_GUIDE} />
      </div>
      <p className="text-sm text-dim mb-6">
        실제 사냥 정산·전리품 장부·공유 기록, 목표 레벨 계산
      </p>

      <div className="flex gap-1 mb-6 bg-surface2 p-1 w-fit">
        {([
          { key: "hunt" as Tab, label: "한타임 사냥" },
          { key: "goal" as Tab, label: "목표 레벨" },
          { key: "table" as Tab, label: "경험치 표" },
        ]).map((t) => (
          <button
            key={t.key}
            onClick={() => setActiveTab(t.key)}
            className={`px-4 py-2 text-sm font-medium transition-colors font-pixel ${
              activeTab === t.key
                ? "pixel-btn"
                : "text-dim hover:text-maple"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {activeTab === "hunt" && <HuntLedger />}
      {activeTab === "goal" && <GoalTab />}
      {activeTab === "table" && <TableTab />}
    </div>
  );
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
function GoalTab() {
  const [currentLevel, setCurrentLevel] = useState("");
  const [currentPct, setCurrentPct] = useState("");
  const [targetLevel, setTargetLevel] = useState("");
  const [expPerHour, setExpPerHour] = useState("");

  const result = useMemo(() => {
    const cLv = Number(currentLevel) || 0;
    const cP = Number(currentPct) || 0;
    const tLv = Number(targetLevel) || 0;
    const eph = Number(expPerHour.replace(/[^0-9]/g, "")) || 0;

    if (cLv < 1 || cLv > 200 || tLv < 1 || tLv > 200 || tLv <= cLv) return null;

    const currentAbs = getCumulativeExp(cLv) + Math.floor((EXP_TABLE[cLv] || 0) * cP / 100);
    const targetAbs = getCumulativeExp(tLv);
    const remaining = targetAbs - currentAbs;
    const hours = eph > 0 ? remaining / eph : 0;

    return { remaining, hours };
  }, [currentLevel, currentPct, targetLevel, expPerHour]);

  return (
    <div className="space-y-6">
      <div className="pixel-panel p-5">
        <h2 className="font-bold text-lg mb-4 font-pixel">목표 레벨까지 남은 경험치</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-dim mb-1">현재 레벨</label>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                min={1}
                max={199}
                value={currentLevel}
                onChange={(e) => setCurrentLevel(e.target.value)}
                placeholder="레벨"
                className="pixel-input w-full px-3 py-2 text-sm"
              />
              <input
                type="number"
                min={0}
                max={99.99}
                step={0.01}
                value={currentPct}
                onChange={(e) => setCurrentPct(e.target.value)}
                placeholder="경험치 %"
                className="pixel-input w-full px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-dim mb-1">목표 레벨</label>
            <input
              type="number"
              min={2}
              max={200}
              value={targetLevel}
              onChange={(e) => setTargetLevel(e.target.value)}
              placeholder="목표 레벨"
              className="pixel-input w-full px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-dim mb-1">
              시간당 경험치 (선택 - 예상 소요시간 계산용)
            </label>
            <input
              type="text"
              value={expPerHour}
              onChange={(e) => setExpPerHour(e.target.value.replace(/[^0-9]/g, ""))}
              placeholder="한타임 사냥 결과를 참고하세요"
              className="pixel-input w-full px-3 py-2 text-sm"
            />
          </div>
        </div>
      </div>

      {result && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bg-[color-mix(in_srgb,var(--c-maple)_14%,transparent)] border-2 border-maple p-5">
            <p className="text-xs text-maple mb-1">남은 경험치</p>
            <p className="text-2xl font-bold text-maple font-mono">
              {formatExpShort(result.remaining)}
            </p>
            <p className="text-xs text-dim mt-1">{formatNumber(result.remaining)} EXP</p>
          </div>
          {result.hours > 0 && (
            <div className="bg-blue-50 border-2 border-blue-200 p-5">
              <p className="text-xs text-blue-600 mb-1">예상 소요시간</p>
              <p className="text-2xl font-bold text-blue-600 font-mono">
                {result.hours >= 24
                  ? `${Math.floor(result.hours / 24)}일 ${Math.floor(result.hours % 24)}시간`
                  : `${Math.floor(result.hours)}시간 ${Math.floor((result.hours % 1) * 60)}분`}
              </p>
              <p className="text-xs text-dim mt-1">
                약 {Math.ceil(result.hours)}타임 (1시간 기준)
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
//  경험치 표 탭
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
function TableTab() {
  const [rangeStart, setRangeStart] = useState(1);
  const [search, setSearch] = useState("");

  const ranges = [
    { start: 1, label: "1~30" },
    { start: 31, label: "31~60" },
    { start: 61, label: "61~90" },
    { start: 91, label: "91~120" },
    { start: 121, label: "121~150" },
    { start: 151, label: "151~180" },
    { start: 181, label: "181~200" },
  ];

  const filteredLevels = useMemo(() => {
    if (search) {
      const s = Number(search);
      if (s >= 1 && s <= 200) return [s];
      return [];
    }
    const end = rangeStart === 181 ? 200 : rangeStart + 29;
    const levels = [];
    for (let i = rangeStart; i <= end && i <= 200; i++) levels.push(i);
    return levels;
  }, [rangeStart, search]);

  return (
    <div className="space-y-4">
      <div className="flex gap-2 items-center flex-wrap">
        <input
          type="number"
          min={1}
          max={200}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="레벨 검색"
          className="pixel-input w-24 px-3 py-1.5 text-sm"
        />
        {ranges.map((r) => (
          <button
            key={r.start}
            onClick={() => {
              setRangeStart(r.start);
              setSearch("");
            }}
            className={`px-3 py-1.5 text-xs font-medium transition-colors font-pixel ${
              rangeStart === r.start && !search
                ? "bg-maple text-white"
                : "bg-surface2 text-dim hover:text-maple"
            }`}
          >
            {r.label}
          </button>
        ))}
      </div>

      <div className="pixel-panel overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-surface2 text-dim">
                <th className="text-left px-5 py-2.5 font-medium">레벨</th>
                <th className="text-right px-5 py-2.5 font-medium">필요 경험치</th>
                <th className="text-right px-5 py-2.5 font-medium">누적 경험치</th>
              </tr>
            </thead>
            <tbody>
              {filteredLevels.map((lv) => (
                <tr
                  key={lv}
                  className={`border-t border-edge/40 ${
                    lv % 10 === 0 ? "bg-[color-mix(in_srgb,var(--c-maple)_8%,transparent)]" : ""
                  }`}
                >
                  <td className="px-5 py-2 font-medium">
                    Lv.{lv}
                    {lv % 30 === 0 && (
                      <span className="text-xs text-maple ml-1">*</span>
                    )}
                  </td>
                  <td className="px-5 py-2 text-right font-mono">
                    {formatNumber(EXP_TABLE[lv] || 0)}
                  </td>
                  <td className="px-5 py-2 text-right font-mono text-dim">
                    {formatNumber(getCumulativeExp(lv))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <p className="text-xs text-dim text-center">
        출처: maplekibun.tistory.com · 시그너스는 레벨업 시 경험치 10%가 채워집니다
      </p>
    </div>
  );
}
