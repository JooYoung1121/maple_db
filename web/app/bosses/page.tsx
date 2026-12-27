"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getBosses } from "@/lib/api";
import type { Boss } from "@/lib/types";
import DataTable, { Column } from "@/components/DataTable";
import Pagination from "@/components/Pagination";
import FilterPanel, { FilterDef } from "@/components/FilterPanel";
import { useQueryState } from "@/lib/useQueryState";
import Link from "next/link";
import EntityIcon from "@/components/EntityIcon";
import CatalogLoading from "@/components/CatalogLoading";

interface BossRow extends Boss {
  name_kr?: string | null;
}

const columns: Column<BossRow>[] = [
  { key: "icon", label: "", render: (r) => <EntityIcon type="mob" id={r.id} size={40} /> },
  { key: "name", label: "이름", render: (r) => r.name_kr ? <><span>{r.name_kr}</span> <span className="text-dim text-xs">({r.name})</span></> : r.name },
  { key: "level", label: "레벨", render: (r) => r.level ?? "미공개" },
  { key: "hp", label: "HP", render: (r) => r.hp == null ? "미확인" : r.hp.toLocaleString() },
  { key: "spawn_time", label: "젠타임", render: (r) => r.spawn_time || "-" },
  { key: "spawn_map", label: "스폰맵", render: (r) => r.spawn_map || "-" },
  { key: "drop_count", label: "드롭", render: (r) => r.drop_count ?? 0 },
];

const filters: FilterDef[] = [
  { key: "q", label: "이름 검색", type: "text", placeholder: "보스 이름", suggestType: "mob" },
  { key: "level_min", label: "최소 레벨", type: "number", placeholder: "0" },
  { key: "level_max", label: "최대 레벨", type: "number", placeholder: "200" },
];

function BossesPageContent() {
  const router = useRouter();
  const { filterValues, page, setFilterValues, setPage } = useQueryState();
  const [bosses, setBosses] = useState<BossRow[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  const perPage = 30;

  useEffect(() => {
    let cancelled = false;
    setFailed(false);
    setLoading(true);
    getBosses({ page, per_page: perPage, ...filterValues })
      .then((d) => { if (!cancelled) { setBosses(d.bosses); setTotal(d.total); } })
      .catch(() => { if (!cancelled) setFailed(true); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [page, filterValues, retry]);

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold font-pixel text-ink">보스 몬스터</h1>
      </div>
      <FilterPanel filters={filters} values={filterValues} onChange={setFilterValues} />
      <div className="mt-4">
        {loading ? (
          <CatalogLoading />
        ) : failed ? (
          <div role="alert" className="pixel-panel text-center p-6">
            <p>보스 목록을 불러오지 못했습니다.</p>
            <button className="mt-2 min-h-11 text-maple" onClick={() => setRetry((n) => n + 1)}>다시 시도</button>
          </div>
        ) : (
          <>
            <p className="text-sm text-dim mb-2">총 {total.toLocaleString()}건</p>
            {bosses.length > 0 && (
              <ul className="pixel-panel divide-y divide-edge/50 lg:hidden">
                {bosses.map((boss) => (
                  <li key={boss.id}>
                    <Link href={`/mobs/${boss.id}`} className="flex items-center gap-3 p-3 hover:bg-surface2">
                      <EntityIcon type="mob" id={boss.id} size={48} />
                      <div className="min-w-0 space-y-1 text-xs text-dim [overflow-wrap:anywhere]">
                        <p className="text-maple">Lv. {boss.level ?? "미공개"}</p>
                        <strong className="block text-base text-ink">{boss.name_kr || boss.name}</strong>
                        <p>HP {boss.hp?.toLocaleString() ?? "미확인"} · 드롭 {boss.drop_count ?? 0}종</p>
                        {boss.spawn_map && <p>{boss.spawn_map}</p>}
                        {boss.spawn_time && <p>젠타임 {boss.spawn_time}</p>}
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
            <div className={bosses.length ? "hidden lg:block" : ""}>
              <DataTable columns={columns} data={bosses} onRowClick={(row) => router.push(`/mobs/${row.id}`)} />
            </div>
            <Pagination page={page} totalPages={Math.ceil(total / perPage)} onChange={setPage} />
          </>
        )}
      </div>
    </div>
  );
}

export default function BossesPage() {
  return (
    <Suspense fallback={<CatalogLoading />}>
      <BossesPageContent />
    </Suspense>
  );
}
