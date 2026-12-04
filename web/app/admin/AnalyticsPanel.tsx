"use client";

import { useEffect, useMemo, useState } from "react";
import { getAdminAnalytics, type AdminAnalytics } from "@/lib/api";
import { SITE_SECTIONS } from "@/lib/siteFeatures";

const PERIODS = [7, 30, 90] as const;

const SECTION_OF: Record<string, string> = Object.fromEntries(
  SITE_SECTIONS.flatMap((s) => s.items.map((f) => [f.href, s.label])),
);

function trend(views: number, prev: number): { text: string; cls: string } {
  if (!prev) return views ? { text: "신규", cls: "text-maple" } : { text: "—", cls: "text-dim" };
  const pct = Math.round(((views - prev) / prev) * 100);
  if (pct === 0) return { text: "±0%", cls: "text-dim" };
  return pct > 0 ? { text: `+${pct}%`, cls: "text-slime" } : { text: `${pct}%`, cls: "text-mush" };
}

export default function AnalyticsPanel({ password }: { password: string }) {
  const [days, setDays] = useState<number>(30);
  const [data, setData] = useState<AdminAnalytics | null>(null);
  const [error, setError] = useState("");
  const [section, setSection] = useState("전체");

  useEffect(() => {
    setError("");
    getAdminAnalytics(password, days)
      .then(setData)
      .catch(() => setError("사용량 통계를 불러오지 못했습니다."));
  }, [password, days]);

  const pages = useMemo(
    () => (data?.pages ?? []).filter((p) => section === "전체" || SECTION_OF[p.path] === section),
    [data, section],
  );
  const unused = useMemo(
    () => (data?.pages ?? []).filter((p) => p.views === 0 && SECTION_OF[p.path]),
    [data],
  );
  const maxDaily = Math.max(1, ...(data?.daily ?? []).map((d) => d.views));
  const maxViews = Math.max(1, ...pages.map((p) => p.views));

  return (
    <section className="pixel-panel p-4 mb-6" aria-labelledby="analytics-heading">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <h2 id="analytics-heading" className="font-pixel text-lg font-bold text-ink">페이지 사용량</h2>
        <div className="flex gap-1">
          {PERIODS.map((p) => (
            <button
              key={p}
              onClick={() => setDays(p)}
              className={`font-pixel px-2 py-1 text-xs border-2 ${days === p ? "border-maple text-maple" : "border-edge text-dim hover:text-ink"}`}
              aria-pressed={days === p}
            >
              {p}일
            </button>
          ))}
        </div>
      </div>
      <p className="text-xs text-dim mb-3">
        익명 일별 집계입니다(IP·쿠키 저장 없음). 방문자는 &quot;그날 그 페이지를 처음 연 브라우저&quot; 수의 합이라 같은 사람이
        여러 날 오면 여러 번 셉니다.
        {data?.collecting_since ? ` 수집 시작: ${data.collecting_since}` : " 아직 수집된 기록이 없습니다."}
      </p>

      {error && <p className="text-sm text-mush mb-3">{error}</p>}

      {data && (
        <>
          <div className="grid grid-cols-2 gap-3 mb-4">
            <div className="pixel-card p-3 text-center">
              <div className="text-xs text-dim">조회수 ({days}일)</div>
              <div className="font-pixel text-xl text-ink">{data.total_views.toLocaleString()}</div>
            </div>
            <div className="pixel-card p-3 text-center">
              <div className="text-xs text-dim">일 방문자 합</div>
              <div className="font-pixel text-xl text-ink">{data.total_visitors.toLocaleString()}</div>
            </div>
          </div>

          {data.daily.length > 1 && (
            <div className="mb-4">
              <div className="text-xs text-dim mb-1">일별 조회수</div>
              <div className="flex items-end gap-px h-20 border-b-2 border-edge">
                {data.daily.map((d) => (
                  <div
                    key={d.day}
                    className="flex-1 bg-maple min-w-[2px]"
                    style={{ height: `${Math.max(2, (d.views / maxDaily) * 100)}%` }}
                    title={`${d.day} · 조회 ${d.views} · 방문 ${d.visitors}`}
                  />
                ))}
              </div>
            </div>
          )}

          <div className="flex flex-wrap gap-1 mb-2">
            {["전체", ...SITE_SECTIONS.map((s) => s.label)].map((label) => (
              <button
                key={label}
                onClick={() => setSection(label)}
                className={`px-2 py-0.5 text-xs border-2 ${section === label ? "border-maple text-maple" : "border-edge text-dim hover:text-ink"}`}
                aria-pressed={section === label}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="overflow-x-auto mb-4">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-xs text-dim text-left">
                  <th className="py-1 pr-2">페이지</th>
                  <th className="py-1 pr-2 w-1/3">조회</th>
                  <th className="py-1 pr-2 text-right">방문</th>
                  <th className="py-1 pr-2 text-right">직전 {days}일 대비</th>
                  <th className="py-1 text-right">마지막</th>
                </tr>
              </thead>
              <tbody>
                {pages.map((p) => {
                  const t = trend(p.views, p.prev_views);
                  return (
                    <tr key={p.path} className="border-t border-edge">
                      <td className="py-1 pr-2">
                        <div className="text-ink">{p.label}</div>
                        <div className="text-[11px] text-dim">{SECTION_OF[p.path] ?? ""} {p.path}</div>
                      </td>
                      <td className="py-1 pr-2">
                        <div className="flex items-center gap-2">
                          <div className="h-2 bg-maple" style={{ width: `${(p.views / maxViews) * 100}%`, minWidth: p.views ? 2 : 0 }} />
                          <span className="text-ink tabular-nums">{p.views.toLocaleString()}</span>
                        </div>
                      </td>
                      <td className="py-1 pr-2 text-right tabular-nums text-ink">{p.visitors.toLocaleString()}</td>
                      <td className={`py-1 pr-2 text-right tabular-nums ${t.cls}`}>{t.text}</td>
                      <td className="py-1 text-right text-xs text-dim">{p.last_day ?? "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {unused.length > 0 && (
            <div>
              <div className="text-xs text-dim mb-1">최근 {days}일 조회 0회 메뉴 ({unused.length}개)</div>
              <div className="flex flex-wrap gap-1">
                {unused.map((p) => (
                  <span key={p.path} className="text-xs border-2 border-edge px-1.5 py-0.5 text-ink">{p.label}</span>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
