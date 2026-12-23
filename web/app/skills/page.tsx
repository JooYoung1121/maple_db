"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { getSkills } from "@/lib/api";
import type { Skill } from "@/lib/types";
import DataTable, { Column } from "@/components/DataTable";
import Pagination from "@/components/Pagination";
import FilterPanel, { FilterDef } from "@/components/FilterPanel";
import { useQueryState } from "@/lib/useQueryState";
import CanonDiffInfo from "@/components/CanonDiffInfo";
import DatasetComparisonNotice from "@/components/DatasetComparisonNotice";
import { getEntityCanonDiffs } from "@/lib/entityCanonDiffs";
import { hideIconOnError } from "@/lib/icons";

const JOB_TABS = ["전체", "전사", "마법사", "궁수", "도적", "해적", "아란", "배틀메이지"];

const columns: Column<Skill>[] = [
  { key: "icon", label: "", render: (r) => r.icon_path
    ? <img src={r.icon_path} alt="" className="w-8 h-8 object-contain [image-rendering:pixelated]" loading="lazy" onError={hideIconOnError} />
    : <span className="inline-block w-8 h-8" aria-hidden /> },
  { key: "skill_name", label: "스킬명", render: (r) => {
    const entries = getEntityCanonDiffs("skill", undefined, r.skill_name);
    return (
      <span className="inline-flex items-center gap-2">
        {r.skill_name}
        {entries.map((entry) => <CanonDiffInfo key={entry.id} entry={entry} compact align="left" />)}
      </span>
    );
  } },
  { key: "job_class", label: "직업" },
  { key: "job_branch", label: "차수" },
  { key: "master_level", label: "마스터레벨" },
  { key: "skill_type", label: "타입", render: (r) => r.skill_type === "passive" ? "패시브" : "액티브" },
];

function SkillsPageContent() {
  const router = useRouter();
  const { filterValues, page, setFilterValues, setPage } = useQueryState();
  const [skills, setSkills] = useState<Skill[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);
  const perPage = 30;

  // job_class는 filterValues에서 관리 (URL 동기화)
  const activeTab = filterValues.job_class || "전체";

  const setActiveTab = (tab: string) => {
    const newFilters = { ...filterValues };
    if (tab === "전체") {
      delete newFilters.job_class;
    } else {
      newFilters.job_class = tab;
    }
    setFilterValues(newFilters);
  };

  useEffect(() => {
    let cancelled = false;
    setLoading(true); setError(false);
    const params: Record<string, string | number> = { page, per_page: perPage, ...filterValues };
    getSkills(params as Parameters<typeof getSkills>[0])
      .then((d) => { if (!cancelled) { setSkills(d.skills); setTotal(d.total); } })
      .catch(() => { if (!cancelled) { setSkills([]); setTotal(0); setError(true); } })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [page, filterValues, retry]);

  const filters: FilterDef[] = [
    { key: "q", label: "스킬 검색", type: "text", placeholder: "스킬 이름", suggestType: "skill" },
    { key: "job_branch", label: "차수", type: "select", options: [
      { value: "1차", label: "1차" }, { value: "2차", label: "2차" },
      { value: "3차", label: "3차" }, { value: "4차", label: "4차" },
    ]},
    { key: "skill_type", label: "타입", type: "select", options: [
      { value: "active", label: "액티브" }, { value: "passive", label: "패시브" },
    ]},
  ];

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4 font-pixel">스킬</h1>
      <Link href="/skill-quests" className="mb-4 block rounded-lg border border-edge bg-surface2 p-4 text-sm text-maple hover:underline">스킬을 배우는 방법이 궁금하다면? 직업별 획득 퀘스트 · 준비물·진행 순서 →</Link>
      <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 dark:bg-amber-950/30 dark:border-amber-900 px-4 py-3 text-sm text-amber-800 dark:text-amber-200">
        현재 스킬 DB는 과거 수집 데이터가 섞여 있어 메랜 기준 정규 리빌드가 필요합니다. 직업별 스킬 배치와 마스터레벨은 검증 중인 참고 정보로 봐주세요.
      </div>
      <DatasetComparisonNotice type="skill" className="mb-4" />
      <div className="flex gap-1 mb-4 overflow-x-auto">
        {JOB_TABS.map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`px-4 py-2 text-sm whitespace-nowrap transition-colors ${
              activeTab === tab
                ? "pixel-btn"
                : "bg-surface2 font-pixel text-dim hover:text-maple"
            }`}
          >
            {tab}
          </button>
        ))}
      </div>
      <FilterPanel filters={filters} values={filterValues} onChange={setFilterValues} />
      <div className="mt-4">
        {loading ? (
          <div className="text-center py-12 text-dim">로딩 중...</div>
        ) : error ? (
          <div role="alert" className="pixel-panel p-8 text-center"><p>스킬을 불러오지 못했습니다.</p><button onClick={() => setRetry((v) => v + 1)} className="mt-3 text-maple">다시 시도</button></div>
        ) : (
          <>
            <p className="text-sm text-dim mb-2">총 {total.toLocaleString()}건</p>
            <DataTable columns={columns} data={skills} onRowClick={(row) => router.push(`/skills/${row.id}`)} />
            <Pagination page={page} totalPages={Math.ceil(total / perPage)} onChange={setPage} />
          </>
        )}
      </div>
    </div>
  );
}

export default function SkillsPage() {
  return (
    <Suspense fallback={<div className="text-center py-12 text-dim">로딩 중...</div>}>
      <SkillsPageContent />
    </Suspense>
  );
}
