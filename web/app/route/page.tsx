"use client";

import Link from "next/link";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";
const RECENT_KEY = "route_recent_v1";

interface RouteMap { id: number; name: string; region: string; linked: boolean }
interface Step { map_id: number; name: string; region: string; via: "portal" | "ship" | "instant" | null; label: string }
interface RouteResult { found: boolean; steps: Step[]; moves: number; transports: string[] }

const VIA_META: Record<string, { icon: string; text: string }> = {
  portal: { icon: "🚪", text: "포털" },
  ship: { icon: "🚢", text: "정기선" },
  instant: { icon: "🕊️", text: "NPC 이동" },
};

function norm(s: string) {
  return s.replace(/\s+/g, "").toLowerCase();
}

function MapPicker({ label, maps, value, onChange }: { label: string; maps: RouteMap[]; value: number | null; onChange: (id: number | null) => void }) {
  const selected = maps.find((m) => m.id === value) ?? null;
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  // 선택이 생길 때만 입력창을 맵 이름으로 채운다 (타이핑으로 선택이 풀릴 때 입력을 지우지 않게)
  useEffect(() => { if (selected) setQuery(selected.name); }, [selected]);
  const matches = useMemo(() => {
    const q = norm(query);
    if (!q || (selected && query === selected.name)) return [];
    return maps
      .filter((m) => norm(m.name).includes(q) || norm(`${m.region}${m.name}`).includes(q))
      .sort((a, b) =>
        Number(b.linked) - Number(a.linked) ||
        Number(norm(b.name).startsWith(q)) - Number(norm(a.name).startsWith(q)) ||
        a.name.length - b.name.length)
      .slice(0, 12);
  }, [maps, query, selected]);

  return (
    <div className="relative flex-1 min-w-0">
      <label className="block text-xs text-dim mb-1 font-pixel">{label}</label>
      <input
        value={query}
        onChange={(e) => { setQuery(e.target.value); setOpen(true); if (selected) onChange(null); }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.nativeEvent.isComposing && matches[0]) {
            onChange(matches[0].id);
            setOpen(false);
          }
        }}
        placeholder="맵 이름 (예: 헤네시스, 개미굴)"
        className="pixel-input w-full px-3 py-2 text-sm"
        aria-label={label}
      />
      {selected?.region && <div className="text-[11px] text-dim mt-0.5">{selected.region}</div>}
      {open && matches.length > 0 && (
        <ul className="pixel-panel absolute z-20 mt-1 w-full max-h-72 overflow-y-auto bg-surface">
          {matches.map((m) => (
            <li key={m.id}>
              <button
                type="button"
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => { onChange(m.id); setOpen(false); }}
                className="w-full text-left px-3 py-1.5 text-sm hover:text-maple"
              >
                {m.name} <span className="text-[11px] text-dim">{m.region}</span>
                {!m.linked && <span className="text-[11px] text-dim"> · 걸어서 갈 수 없음</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function RoutePageInner() {
  const router = useRouter();
  const params = useSearchParams();
  const [maps, setMaps] = useState<RouteMap[]>([]);
  const [from, setFrom] = useState<number | null>(() => Number(params.get("from")) || null);
  const [to, setTo] = useState<number | null>(() => Number(params.get("to")) || null);
  const [result, setResult] = useState<RouteResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [recent, setRecent] = useState<{ from: number; to: number }[]>([]);

  useEffect(() => {
    fetch(`${API_BASE}/api/route/maps`).then((r) => r.json()).then((d) => setMaps(d.maps || [])).catch(() => setError("맵 목록을 불러오지 못했습니다."));
    try { setRecent(JSON.parse(localStorage.getItem(RECENT_KEY) || "[]").slice(0, 5)); } catch { /* ignore */ }
  }, []);

  useEffect(() => {
    if (!from || !to) { setResult(null); return; }
    router.replace(`/route?from=${from}&to=${to}`, { scroll: false });
    setLoading(true); setError("");
    fetch(`${API_BASE}/api/route?from=${from}&to=${to}`)
      .then(async (r) => { if (!r.ok) throw new Error((await r.json()).detail || "경로를 찾지 못했습니다"); return r.json(); })
      .then((d: RouteResult) => {
        setResult(d);
        if (d.found && from !== to) {
          setRecent((prev) => {
            const next = [{ from, to }, ...prev.filter((x) => !(x.from === from && x.to === to))].slice(0, 5);
            try { localStorage.setItem(RECENT_KEY, JSON.stringify(next)); } catch { /* ignore */ }
            return next;
          });
        }
      })
      .catch((e) => setError(String(e.message || e)))
      .finally(() => setLoading(false));
  }, [from, to, router]);

  const nameOf = (id: number) => maps.find((m) => m.id === id)?.name ?? String(id);

  return (
    <div className="max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold mb-1 font-pixel">🧭 길찾기</h1>
      <p className="text-sm text-dim mb-6">출발 맵과 도착 맵을 고르면 포털·정기선·NPC 이동을 포함한 최단 경로를 안내합니다.</p>

      <div className="pixel-panel p-4 mb-4">
        <div className="flex flex-col sm:flex-row gap-3 sm:items-start">
          <MapPicker label="출발" maps={maps} value={from} onChange={setFrom} />
          <button
            type="button"
            onClick={() => { setFrom(to); setTo(from); }}
            className="self-center sm:mt-6 border-2 border-edge px-2 py-1 text-sm text-dim hover:text-maple"
            aria-label="출발·도착 바꾸기"
          >
            ⇄
          </button>
          <MapPicker label="도착" maps={maps} value={to} onChange={setTo} />
        </div>
        {recent.length > 0 && maps.length > 0 && (
          <div className="flex flex-wrap gap-1 mt-3 text-xs">
            <span className="text-dim">최근</span>
            {recent.map((r) => (
              <button key={`${r.from}-${r.to}`} onClick={() => { setFrom(r.from); setTo(r.to); }} className="border-2 border-edge px-1.5 text-dim hover:text-ink">
                {nameOf(r.from)} → {nameOf(r.to)}
              </button>
            ))}
          </div>
        )}
      </div>

      {error && <p className="text-sm text-mush mb-4">{error}</p>}
      {loading && <div className="pixel-panel p-6 text-center text-dim">경로 찾는 중…</div>}

      {!loading && result && !result.found && (
        <div className="pixel-panel p-5 text-sm text-ink">
          두 맵을 잇는 경로를 찾지 못했습니다. 퀘스트·파티퀘스트·NPC 대화로만 들어가는 맵이거나, 원작 데이터에 연결 정보가 없는 맵일 수 있어요.
        </div>
      )}

      {!loading && result?.found && (
        <div className="pixel-panel p-4">
          <div className="flex flex-wrap items-center gap-2 mb-3 text-sm">
            <b className="font-pixel text-ink">총 {result.moves}번 이동</b>
            {result.transports.length > 0 && <span className="text-dim">· 이동수단 {result.transports.length}회 포함</span>}
            {result.transports.some((t) => t.includes("매 ")) && (
              <Link href="/ship" className="text-maple underline text-xs">배 출발 시각 보기</Link>
            )}
          </div>
          <ol className="space-y-0">
            {result.steps.map((s, i) => (
              <li key={`${s.map_id}-${i}`} className="relative pl-8 pb-3">
                {i < result.steps.length - 1 && <span className="absolute left-[11px] top-6 bottom-0 w-0.5 bg-edge" aria-hidden />}
                <span className={`absolute left-0 top-0.5 w-6 h-6 flex items-center justify-center text-[11px] font-pixel border-2 ${i === 0 || i === result.steps.length - 1 ? "border-maple text-maple" : "border-edge text-dim"}`}>
                  {i === 0 ? "S" : i === result.steps.length - 1 ? "G" : i}
                </span>
                {s.via && (
                  <div className="text-[11px] text-dim mb-0.5">
                    {VIA_META[s.via]?.icon} {s.via === "portal" ? "포털로 이동" : s.label}
                  </div>
                )}
                <Link href={`/maps/${s.map_id}`} className="text-sm text-ink hover:text-maple">
                  {s.name}
                </Link>
                {s.region && <span className="text-[11px] text-dim ml-1.5">{s.region}</span>}
              </li>
            ))}
          </ol>
        </div>
      )}

      <div className="pixel-panel p-4 mt-4 text-xs text-dim space-y-1">
        <p>· 포털 연결은 원작 데이터(GMS v92 맵 포털) 기준이라 메이플랜드 2.0에서 바뀐 길은 다를 수 있습니다.</p>
        <p>· 귀환 주문서, 택시(빅토리아 모범택시 등), 퀘스트·파티퀘스트 입장 같은 스크립트 이동은 경로에 넣지 않았습니다.</p>
        <p>· 포털은 양방향으로 계산합니다. 떨어지는 구멍처럼 한쪽으로만 갈 수 있는 길이 드물게 거꾸로 안내될 수 있어요.</p>
      </div>
    </div>
  );
}

export default function RoutePage() {
  return (
    <Suspense fallback={<div className="max-w-3xl mx-auto pixel-panel p-6 text-center text-dim">불러오는 중…</div>}>
      <RoutePageInner />
    </Suspense>
  );
}
