"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useQueryState } from "@/lib/useQueryState";
import { FilterChoices } from "@/components/FilterPanel";
import Pagination from "@/components/Pagination";
import SearchBar from "@/components/SearchBar";
import GuildSpotlight from "@/components/GuildSpotlight";
import EntityIcon from "@/components/EntityIcon";
import HomeTodayBrief from "@/components/HomeTodayBrief";
import { searchAll } from "@/lib/api";
import type { SearchResult } from "@/lib/types";
import { CHANGELOG } from "@/lib/changelog";
import { isNewFeature } from "@/lib/newFeatures";
import { ALL_SITE_FEATURES, SEARCH_TYPE_META, SITE_SECTIONS, searchFeatures, type SiteFeature } from "@/lib/siteFeatures";

/* 홈 첫 화면 — 가장 자주 쓰는 정보 페이지만 크게 보여주고, 나머지는 "전체 메뉴"·검색으로 진입한다.
 * 라벨·아이콘은 siteFeatures 에서 가져와 메뉴명이 바뀌어도 따라간다. */
const CORE_HREFS = ["/items", "/mobs", "/maps", "/bosses"];
const CORE_FEATURES = CORE_HREFS
  .map((href) => ALL_SITE_FEATURES.find((feature) => feature.href === href))
  .filter((feature): feature is SiteFeature => Boolean(feature));
const SIM_SECTION = SITE_SECTIONS.find((section) => section.label === "시뮬레이터");
const MENU_SECTIONS = SITE_SECTIONS.filter((section) => section !== SIM_SECTION);

function renderSnippet(snippet: string) {
  const parts = snippet.split(/<\/?b>/);
  return parts.map((part, index) =>
    index % 2 === 1
      ? <b key={index} className="text-maple font-semibold">{part}</b>
      : <span key={index}>{part}</span>
  );
}

function HomeContent() {
  const { filterValues, page, setFilterValues, setPage } = useQueryState();
  const query = filterValues.q || "";
  const type = filterValues.type || "";
  const perPage = 30;
  const [results, setResults] = useState<SearchResult[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setError(false);
    if (!query) { setResults([]); setTotal(0); setLoading(false); return; }
    setLoading(true);
    searchAll(query, type || undefined, page, perPage)
      .then((data) => { if (!cancelled) { setResults(data.results); setTotal(data.total); } })
      .catch(() => { if (!cancelled) { setResults([]); setTotal(0); setError(true); } })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [query, type, page, retry]);

  return (
    <div>
      <section className="relative sm:py-4">
        <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden>
          {[
            { left: "8%", duration: "9s", delay: "0s", size: 14 },
            { left: "26%", duration: "12s", delay: "3s", size: 10 },
            { left: "52%", duration: "10s", delay: "1.5s", size: 12 },
            { left: "73%", duration: "13s", delay: "5s", size: 9 },
            { left: "90%", duration: "11s", delay: "2.5s", size: 13 },
          ].map((leaf, index) => (
            <img
              key={index}
              src="/leaf.svg"
              alt=""
              className="leaf-fall absolute -top-4"
              style={{
                left: leaf.left,
                width: leaf.size,
                height: leaf.size,
                animationDuration: leaf.duration,
                animationDelay: leaf.delay,
              }}
            />
          ))}
        </div>

        <div className="pixel-panel relative max-w-3xl mx-auto p-4 sm:p-6 text-center">
          <div className={query ? "sr-only" : "flex items-center justify-center gap-3"}>
            <img src="/mascot.png" alt="추억길드 마스코트" className="w-16 h-16 sm:w-20 sm:h-20 object-contain [image-rendering:pixelated]" />
            <div className="text-left">
              <div className="flex items-center gap-2">
                <h1 className="font-pixel text-2xl sm:text-4xl leading-tight text-maple drop-shadow-[2px_2px_0_var(--c-border-lo)]">메이플랜드 DB</h1>
              </div>
              <p className="text-xs text-dim mt-2">아이템 · 몬스터 · 맵 · NPC · 퀘스트 한 곳에서</p>
            </div>
          </div>
          <div className={query ? "max-w-2xl mx-auto" : "max-w-2xl mx-auto mt-4"}>
            <SearchBar key={query} large initialQuery={query} />
          </div>
          {!query && <Link href="/guide" className="mt-3 inline-flex min-h-11 items-center gap-2 rounded-lg border border-edge px-3 py-2 text-xs text-dim hover:border-maple hover:text-maple">
            <span aria-hidden="true">🍁</span> 처음 오셨나요? 메랜 할 때, 이렇게 써보세요 <span aria-hidden="true">→</span>
          </Link>}
        </div>
      </section>

      {query ? (
        <section className="max-w-3xl mx-auto mt-6" aria-live="polite">
          <h2 className="font-pixel text-base mb-4 text-ink [overflow-wrap:anywhere]">
            <span className="text-maple">&ldquo;{query}&rdquo;</span> 검색 결과 {!loading && !error && `(${total}건)`}
          </h2>
          <div className="mb-5"><FilterChoices label="검색 대상" value={type} options={Object.entries(SEARCH_TYPE_META).map(([value, meta]) => ({ value, label: meta.label }))} onChange={(value) => setFilterValues({ q: query, type: value })} /></div>
          {(() => {
            const featureMatches = searchFeatures(query, 8);
            if (featureMatches.length === 0) return null;
            return (
              <div className="mb-5">
                <h3 className="font-pixel text-[12px] text-maple mb-2">기능 · 가이드 바로가기</h3>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                  {featureMatches.map((feature) => (
                    <Link key={feature.href} href={feature.href} className="pixel-card group px-3 py-2.5 flex items-center gap-2.5">
                      <span className="text-2xl" aria-hidden>{feature.icon}</span>
                      <span className="min-w-0">
                        <span className="font-pixel text-[12px] text-ink block truncate">{feature.label}</span>
                        <span className="text-xs text-dim block truncate">{feature.description}</span>
                      </span>
                    </Link>
                  ))}
                </div>
              </div>
            );
          })()}
          {loading ? (
            <div className="text-center py-12 text-dim font-pixel text-sm">검색 중...</div>
          ) : error ? (
            <div role="alert" className="py-8 text-center"><p>검색 결과를 불러오지 못했습니다.</p><button onClick={() => setRetry((v) => v + 1)} className="mt-3 text-maple">다시 시도</button></div>
          ) : results.length === 0 ? (
            searchFeatures(query, 1).length === 0 ? (
              <div className="text-center py-12 text-dim font-pixel text-sm">결과가 없습니다</div>
            ) : null
          ) : (
            <div className="space-y-2">
              {results.map((result) => {
                const meta = SEARCH_TYPE_META[result.entity_type];
                const name = result.name_kr || result.name;
                const plain = result.snippet?.replace(/<\/?b>/g, "").trim();
                const showSnippet = plain && plain !== name && plain !== `${name} ${name}` && plain !== `${name} ${result.name}`;
                return (
                  <Link
                    key={`${result.entity_type}-${result.entity_id}`}
                    href={meta ? `${meta.path}/${result.entity_id}` : "/"}
                    className="pixel-card flex items-center gap-3 px-3 py-3"
                  >
                    {(result.entity_type === "item" || result.entity_type === "mob" || result.entity_type === "npc") && (
                      <EntityIcon type={result.entity_type} id={result.entity_id} size={40} />
                    )}
                    <div className="min-w-0 [overflow-wrap:anywhere]">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="pixel-badge text-xs bg-[color-mix(in_srgb,var(--c-maple)_18%,transparent)] text-maple">
                        {meta?.label || result.entity_type}
                      </span>
                      <span className="font-medium text-ink">{result.name_kr || result.name}</span>
                      {result.name_kr && result.name !== result.name_kr && <span className="text-xs text-dim">{result.name}</span>}
                      {(result.variant_count || 0) > 1 && <span className="text-xs text-dim">ID 변형 {result.variant_count}개</span>}
                    </div>
                    {showSnippet && result.snippet && <p className="text-sm text-dim mt-1 line-clamp-1">{renderSnippet(result.snippet)}</p>}
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
          {!loading && !error && <Pagination page={page} totalPages={Math.ceil(total / perPage)} onChange={setPage} />}
        </section>
      ) : (
        <>
          <GuildSpotlight />
          <section className="max-w-3xl mx-auto mt-5" aria-labelledby="home-core-title">
            <h2 id="home-core-title" className="font-pixel text-[13px] text-maple mb-3 px-0.5 flex items-center gap-2">
              <span className="inline-block w-2 h-2 bg-maple" />
              자주 찾는 정보
            </h2>
            <div className="grid grid-cols-4 gap-2 sm:gap-3">
              {CORE_FEATURES.map((feature) => (
                <Link key={feature.href} href={feature.href} className="pixel-card group py-3 px-1 sm:p-4 text-center">
                  <div className="text-2xl sm:text-4xl mb-2 [image-rendering:pixelated] transition-transform group-hover:scale-110" aria-hidden>{feature.icon}</div>
                  <div className="font-pixel text-[13px] text-ink">{feature.homeLabel || feature.label}</div>
                  <div className="hidden sm:block text-xs text-dim mt-1 leading-snug">{feature.description}</div>
                </Link>
              ))}
            </div>
          </section>

          {SIM_SECTION && (
            <section className="max-w-3xl mx-auto mt-6" aria-labelledby="home-sim-title">
              <h2 id="home-sim-title" className="font-pixel text-[13px] text-maple mb-3 px-0.5 flex items-center gap-2">
                <span className="inline-block w-2 h-2 bg-maple" />
                시뮬레이터
              </h2>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {SIM_SECTION.items.map((feature) => (
                  <Link key={feature.href} href={feature.href} className="pixel-card group px-3 py-2.5 flex items-center gap-2.5">
                    <span className="text-2xl" aria-hidden>{feature.icon}</span>
                    <span className="min-w-0">
                      <span className="font-pixel text-[12px] text-ink block leading-snug">
                        {feature.homeLabel || feature.label}
                        {isNewFeature(feature.href) && <span className="font-pixel ml-1 text-xs text-mush border border-mush px-1 align-middle">N</span>}
                      </span>
                      <span className="text-xs text-dim block truncate">{feature.description}</span>
                    </span>
                  </Link>
                ))}
              </div>
            </section>
          )}

          <HomeTodayBrief />

          <section className="max-w-3xl mx-auto mt-8" aria-labelledby="home-all-title">
            <div className="pixel-panel p-4">
              <div className="flex items-baseline justify-between mb-3 gap-2">
                <h2 id="home-all-title" className="font-pixel text-[13px] text-maple flex items-center gap-2">
                  <span className="inline-block w-2 h-2 bg-maple" />
                  전체 메뉴
                </h2>
                <span className="text-xs text-dim">찾는 기능이 없으면 위 검색창에 이름을 입력하세요</span>
              </div>
              <div className="space-y-3">
                {MENU_SECTIONS.map((section) => (
                  <div key={section.label} className="sm:flex sm:gap-3">
                    <h3 className="font-pixel text-[12px] text-dim shrink-0 sm:w-24 sm:pt-1.5 mb-1 sm:mb-0">
                      {section.icon && <span aria-hidden className="mr-1">{section.icon}</span>}
                      {section.label}
                    </h3>
                    <ul className="flex flex-wrap gap-1.5">
                      {section.items.map((feature) => (
                        <li key={feature.href}>
                          <Link
                            href={feature.href}
                            title={feature.description}
                            className="inline-flex min-h-9 items-center gap-1 border border-edge bg-surface px-2.5 py-1 text-xs text-ink transition-colors hover:border-maple hover:text-maple"
                          >
                            <span aria-hidden>{feature.icon}</span>
                            {feature.homeLabel || feature.label}
                            {isNewFeature(feature.href) && <span className="font-pixel text-[10px] text-mush">N</span>}
                          </Link>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </div>
          </section>

          <section className="max-w-3xl mx-auto mt-6">
            <div className="flex items-center justify-between mb-2 px-0.5">
              <h2 className="font-pixel text-[12px] text-dim">최근 업데이트</h2>
              <Link href="/version" className="text-xs text-dim hover:text-maple transition-colors">전체 보기 →</Link>
            </div>
            <ul className="space-y-1">
              {CHANGELOG.slice(0, 3).map((entry) => (
                <li key={entry.version} className="flex items-baseline gap-2 text-sm">
                  <span className="font-pixel text-xs text-dim shrink-0">v{entry.version}</span>
                  <span className="truncate">{entry.title}</span>
                  <span className="text-xs text-dim ml-auto shrink-0">{entry.date.slice(5).replace("-", "/")}</span>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  );
}

export default function HomePage() {
  return (
    <Suspense fallback={<div className="text-center py-12">로딩 중...</div>}>
      <HomeContent />
    </Suspense>
  );
}
