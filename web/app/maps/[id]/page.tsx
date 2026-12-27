"use client";
import EntityIcon from "@/components/EntityIcon";
import DropRateBadge, { DropPatchNotes, DropRateGuide, dropRateText } from "@/components/DropRateBadge";
import NeoTokyoLink from "@/components/NeoTokyoLink";

import { useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { getMap } from "@/lib/api";
import type { MapData, MapDetailData, MapDrop, MapMobSpawn, Npc, Portal } from "@/lib/types";
import DatasetComparisonNotice from "@/components/DatasetComparisonNotice";
import CanonDiffInfo from "@/components/CanonDiffInfo";
import { CANON_DIFFS } from "@/lib/canonDiffs";
import mapRenderStatus from "@/data/mapRenderStatus.json";

/* 몹별 스폰 점 색상 팔레트 (구조도·범례 공용) */
const MOB_COLORS = ["#f59e0b", "#3b82f6", "#22c55e", "#a855f7", "#ef4444", "#14b8a6", "#eab308", "#ec4899"];

/* 드랍템 카테고리 한글 라벨 */
const CATEGORY_KR: Record<string, string> = {
  Accessory: "장신구",
  Armor: "방어구",
  "Armor Scroll": "방어구 주문서",
  "Character Modification": "마스터리북",
  Consumable: "소비",
  Crafting: "제작 재료",
  "Equipment Modification": "장비 강화",
  "One-Handed Weapon": "한손 무기",
  "Two-Handed Weapon": "두손 무기",
  Weapon: "무기",
  "Weapon Scroll": "무기 주문서",
  "Special Scroll": "특수 주문서",
  Projectile: "표창·화살",
  "Random Reward": "랜덤 상자",
  Other: "기타",
};

const RENDER_BASE = "https://maplestory.io/api/gms/92/map";

/* ── 스폰 구조도 (footholds + 스폰 위치 SVG) ── */
function MapSchematic({
  detail, portals, mobColor, showSpawns, showPortals,
}: {
  detail: MapDetailData;
  portals: Portal[];
  mobColor: Map<number, string>;
  showSpawns: boolean;
  showPortals: boolean;
}) {
  const box = useMemo(() => {
    const xs: number[] = [];
    const ys: number[] = [];
    for (const [x1, y1, x2, y2] of detail.footholds) { xs.push(x1, x2); ys.push(y1, y2); }
    for (const [x, y1, y2] of detail.ropes) { xs.push(x); ys.push(y1, y2); }
    for (const [, x, y] of detail.spawns) { xs.push(x); ys.push(y); }
    if (xs.length === 0 && detail.vr) {
      const [vx, vy, vw, vh] = detail.vr;
      xs.push(vx, vx + vw); ys.push(vy, vy + vh);
    }
    if (xs.length === 0) return null;
    const pad = 60;
    const minX = Math.min(...xs) - pad;
    const minY = Math.min(...ys) - pad;
    const w = Math.max(...xs) - minX + pad;
    const h = Math.max(...ys) - minY + pad;
    return { minX, minY, w, h };
  }, [detail]);

  if (!box) return <p className="text-sm text-dim text-center py-8">구조 데이터가 없습니다</p>;

  /* 화면 크기에 맞춰 도트·선 두께를 맵 좌표계 기준으로 환산 */
  const unit = Math.max(box.w, box.h) / 100;
  const dotR = Math.max(5, unit * 1.1);

  return (
    <svg
      viewBox={`${box.minX} ${box.minY} ${box.w} ${box.h}`}
      className="w-full bg-surface2"
      style={{ maxHeight: "70vh", aspectRatio: `${box.w} / ${box.h}` }}
      preserveAspectRatio="xMidYMid meet"
    >
      {/* 발판 */}
      {detail.footholds.map(([x1, y1, x2, y2], i) => (
        <line key={`f${i}`} x1={x1} y1={y1} x2={x2} y2={y2}
          stroke={x1 === x2 ? "#3a4152" : "#8b95ab"} strokeWidth={x1 === x2 ? unit * 0.35 : unit * 0.55} strokeLinecap="round" />
      ))}
      {/* 로프/사다리 */}
      {detail.ropes.map(([x, y1, y2, isLadder], i) => (
        <line key={`r${i}`} x1={x} y1={y1} x2={x} y2={y2}
          stroke={isLadder ? "#b08850" : "#5a8a5a"} strokeWidth={unit * 0.4} strokeDasharray={`${unit * 0.9} ${unit * 0.7}`} />
      ))}
      {/* 포탈 */}
      {showPortals && portals.map((p, i) =>
        p && typeof p.x === "number" && typeof p.y === "number" && p.toMap !== 999999999 ? (
          <g key={`p${i}`}>
            <rect x={p.x - dotR} y={p.y - dotR * 2.2} width={dotR * 2} height={dotR * 2.2} fill="#4f8ef7" opacity={0.9} rx={unit * 0.3} />
            <title>{`포탈 → ${p.to_name_kr || p.toName || p.toMap}`}</title>
          </g>
        ) : null
      )}
      {/* 스폰 위치 */}
      {showSpawns && detail.spawns.map(([mobId, x, y], i) => (
        <g key={`s${i}`}>
          <circle cx={x} cy={y - dotR} r={dotR} fill={mobColor.get(mobId) || "#f59e0b"} stroke="#0d0f14" strokeWidth={unit * 0.25} />
          <title>{`몹 #${mobId} (${x}, ${y})`}</title>
        </g>
      ))}
    </svg>
  );
}

/* ── 실사 렌더 이미지 ──
 * maplestory.io 렌더는 세 부류다 (scripts/audit_map_renders.py 전수 점검, web/data/mapRenderStatus.json):
 *  - missing: gms/92 에 렌더가 없어 404 — 기다리지 않고 바로 안내
 *  - sparse : 200 이지만 배경·타일 없이 오브젝트(사다리 등)만 그려진 거의 투명한 이미지 — 까만 화면으로 보이던 건.
 *             미니맵을 대신 보여주고 원본은 링크로만 남긴다
 *  - 그 외  : 정상 렌더 */
const MISSING_RENDERS = new Set<number>(mapRenderStatus.missing);
const SPARSE_RENDERS = new Set<number>(mapRenderStatus.sparse);
/* partial: 배경(back) 레이어가 빠져 오브젝트·타일만 남은 렌더(리스항구·싱가포르 등) — 렌더는 보여주되 미니맵을 함께 둔다 */
const PARTIAL_RENDERS = new Set<number>(mapRenderStatus.partial);

function MapMinimap({ mapId }: { mapId: number }) {
  const [failed, setFailed] = useState(false);
  const [natural, setNatural] = useState<number | null>(null);
  const [zoom, setZoom] = useState(3);
  if (failed) return <p className="text-xs text-dim">미니맵을 불러오지 못했습니다.</p>;
  // 미니맵 원본은 200~300px 라 그대로 두면 너무 작다 — 기본 3배(픽셀 유지)로 키우고 배율 버튼을 둔다
  const width = natural ? natural * zoom : undefined;
  return (
    <div className="flex flex-col items-center gap-2 w-full">
      <div className="w-full overflow-x-auto">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={`${RENDER_BASE}/${mapId}/minimap`}
          alt="미니맵"
          className="block mx-auto h-auto max-w-none [image-rendering:pixelated]"
          style={width ? { width } : { maxWidth: "100%" }}
          onLoad={(e) => setNatural(e.currentTarget.naturalWidth || null)}
          onError={() => setFailed(true)}
          loading="lazy"
        />
      </div>
      <div className="flex flex-wrap justify-center items-center gap-1 text-xs text-dim">
        <span className="mr-1">미니맵 배율</span>
        {[1, 2, 3, 4].map((z) => (
          <button
            key={z}
            type="button"
            onClick={() => setZoom(z)}
            aria-pressed={zoom === z}
            className={`min-h-10 min-w-9 border ${zoom === z ? "border-maple text-maple" : "border-edge hover:text-ink"}`}
          >
            ×{z}
          </button>
        ))}
      </div>
    </div>
  );
}

function MapRender({ mapId }: { mapId: number }) {
  const [status, setStatus] = useState<"loading" | "ok" | "error">("loading");
  if (MISSING_RENDERS.has(mapId) || SPARSE_RENDERS.has(mapId)) {
    const sparse = SPARSE_RENDERS.has(mapId);
    return (
      <div className="bg-surface2 p-5 flex flex-col items-center gap-4">
        <div className="pixel-panel px-4 py-3 text-sm text-dim max-w-xl text-center">
          {sparse ? (
            <>
              <p className="text-ink font-semibold mb-1">실사 렌더가 비어 있는 맵입니다</p>
              <p>렌더 서버(maplestory.io)가 이 맵의 배경·타일을 그리지 못해 사다리 같은 오브젝트만 있는 거의 투명한 이미지를 제공합니다. 대신 미니맵을 표시합니다.</p>
              <a href={`${RENDER_BASE}/${mapId}/render`} target="_blank" rel="noreferrer" className="inline-block mt-2 text-xs text-maple underline underline-offset-2">빈 렌더 원본 열기 ↗</a>
            </>
          ) : (
            <>
              <p className="text-ink font-semibold mb-1">실사 렌더가 제공되지 않는 맵입니다</p>
              <p>원작(GMS v92) 렌더 데이터에 이 맵이 없습니다. 미니맵이 있으면 아래에 표시됩니다.</p>
            </>
          )}
        </div>
        <MapMinimap mapId={mapId} />
      </div>
    );
  }
  const partial = PARTIAL_RENDERS.has(mapId);
  return (
    <div className="relative min-h-[200px] bg-surface2 flex flex-col items-center justify-center">
      {status === "loading" && (
        <p className="absolute text-sm text-dim animate-pulse">맵 이미지를 불러오는 중... (수 초 걸릴 수 있어요)</p>
      )}
      {partial && status === "ok" && (
        <div className="w-full px-4 pt-3 text-xs text-dim">
          <span className="text-ink font-semibold">배경이 빠진 렌더</span> — 렌더 서버(maplestory.io)가 배경 레이어를 그리지 않아 오브젝트·발판만 보입니다. 아래 미니맵을 함께 참고하세요.
        </div>
      )}
      {status === "error" ? (
        <div className="w-full px-3 py-4 text-center">
          <p className="mb-3 text-sm text-dim">전체 맵 이미지를 불러오지 못했습니다.</p>
          <MapMinimap mapId={mapId} />
        </div>
      ) : (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={`${RENDER_BASE}/${mapId}/render`}
          alt="맵 렌더 이미지"
          className={`w-full h-auto ${status === "ok" ? "" : "opacity-0"}`}
          style={{ maxHeight: "75vh", objectFit: "contain" }}
          onLoad={() => setStatus("ok")}
          onError={() => setStatus("error")}
          loading="lazy"
        />
      )}
      {partial && status === "ok" && (
        <div className="w-full flex justify-center py-4 border-t border-edge/40">
          <MapMinimap mapId={mapId} />
        </div>
      )}
    </div>
  );
}

export default function MapDetailPage() {
  const { id } = useParams();
  const mapId = Number(id);
  const [map, setMap] = useState<MapData | null>(null);
  const [monsters, setMonsters] = useState<MapMobSpawn[]>([]);
  const [npcs, setNpcs] = useState<Npc[]>([]);
  const [detail, setDetail] = useState<MapDetailData | null>(null);
  const [drops, setDrops] = useState<MapDrop[]>([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<"schematic" | "render">("schematic");
  const [showSpawns, setShowSpawns] = useState(true);
  const [showPortals, setShowPortals] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getMap(Number(id))
      .then((d) => {
        const conflict = Boolean(d.map?.original_data_conflict);
        setMap(conflict ? { ...d.map, portals: [] } : d.map);
        setMonsters(conflict ? [] : (d.monsters || []));
        setNpcs(conflict ? [] : (d.npcs || []));
        setDetail(conflict ? null : (d.detail || null));
        setDrops(conflict ? [] : (d.drops || []));
        // ?tab=render 로 실사 맵 탭을 바로 열 수 있다 (공유 링크용)
        const wanted = typeof window !== "undefined" ? new URLSearchParams(window.location.search).get("tab") : null;
        setTab(wanted === "render" ? "render" : (!conflict && d.detail && d.detail.footholds.length > 0 ? "schematic" : "render"));
      })
      .catch(() => setMap(null))
      .finally(() => setLoading(false));
  }, [id]);

  /* 몹 → 색 배정 (스폰 수 많은 순) */
  const mobColor = useMemo(() => {
    const m = new Map<number, string>();
    monsters.forEach((mob, i) => m.set(mob.mob_id, MOB_COLORS[i % MOB_COLORS.length]));
    return m;
  }, [monsters]);

  const mobNameOf = useMemo(() => {
    const m = new Map<number, string>();
    monsters.forEach((mob) => m.set(mob.mob_id, mob.mob_name_kr || mob.mob_name));
    return m;
  }, [monsters]);

  if (loading) return <div className="text-center py-12 text-dim">로딩 중...</div>;
  if (!map) return <div className="text-center py-12 text-dim">맵을 찾을 수 없습니다</div>;

  const portalLinks = (map.portals || []).filter(
    (p): p is Portal => Boolean(p && p.toMap && p.toMap !== 999999999 && p.toMap !== map.id)
  );
  const totalSpawn = detail ? detail.spawns.length : null;
  const hasStructure = Boolean(detail && (detail.footholds.length > 0 || detail.spawns.length > 0));
  // 확인된 연결(메랜DB·블로그·실측)만 본문에, 메팁 드롭 테이블 단독 연결은 접어서 뒤에 둔다
  const confirmedDrops = drops.filter((d) => !d.unverified);
  const unverifiedDrops = drops.filter((d) => d.unverified);
  const dropsByCategory = confirmedDrops.reduce<Record<string, MapDrop[]>>((acc, d) => {
    const c = d.category || "기타";
    (acc[c] = acc[c] || []).push(d);
    return acc;
  }, {});
  const dropRows = drops.flatMap((d) => d.sources || []);
  const infoOf = (s: NonNullable<MapDrop["sources"]>[number]) => ({ ...s, drop_rate: s.rate });
  const renderDropCard = (d: MapDrop) => {
    // 카드에는 이 맵에서 가장 높은 값을 가진 몬스터의 확률과 그 출처를 보여준다
    const top = (d.sources || []).reduce<NonNullable<MapDrop["sources"]>[number] | null>((a, s) => (!a || (s.rate ?? -1) > (a.rate ?? -1) ? s : a), null);
    return (
    <Link
      key={d.item_id}
      href={`/items/${d.item_id}`}
      title={`드랍: ${(d.sources || [])
        .map((s) => `${mobNameOf.get(s.mob_id) || `#${s.mob_id}`} ${dropRateText(infoOf(s))}`)
        .join(", ")}`}
      className="pixel-card flex items-center gap-2 px-2.5 py-1.5 hover:border-maple transition-colors"
    >

      <EntityIcon type="item" id={d.item_id} size={24} />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-xs">{d.item_name_kr || d.item_name}</span>
        {top && (
          <span className="block text-[10px] text-dim">
            {dropRateText(infoOf(top))}
            <DropRateBadge source={top.drop_rate_source} />
            {top.patch_note && <span className="ml-1 text-red-700 dark:text-red-300">패치로 변경됨</span>}
          </span>
        )}
      </span>
    </Link>
    );
  };

  return (
    <div className="max-w-5xl mx-auto">
      <Link href="/maps" className="text-sm text-maple hover:underline">&larr; 맵 검색</Link>

      {/* ── 헤더 ── */}
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 mt-3 mb-1">
        <h1 className="text-2xl font-bold">{map.name_kr || map.name}</h1>
        {map.name_kr && <span className="text-sm text-dim">{map.name}</span>}
      </div>
      <div className="flex flex-wrap items-center gap-2 mb-4 text-xs">
        {(map.region_kr || map.street_name) && (
          <span className="px-2 py-0.5 border border-edge text-dim">{map.region_kr || map.street_name}</span>
        )}
        {map.is_town === 1 && <span className="px-2 py-0.5 border border-green-500 text-green-500">마을</span>}
        {typeof map.mob_rate === "number" && map.mob_rate !== 1 && (
          <span className="px-2 py-0.5 border border-maple text-maple">몹 배율 ×{Number(map.mob_rate.toFixed(2))}</span>
        )}
        {detail?.is_swim && <span className="px-2 py-0.5 border border-blue-400 text-blue-400">수중 맵</span>}
        {totalSpawn !== null && totalSpawn > 0 && (
          <span className="px-2 py-0.5 border border-skill text-skill font-medium">총 젠 {totalSpawn}마리</span>
        )}
        {detail?.bgm && <span className="px-2 py-0.5 border border-edge text-dim">♪ {detail.bgm.split("/").pop()}</span>}
        <Link href={`/route?to=${map.id}`} className="px-2 py-0.5 border border-maple text-maple hover:underline">🧭 여기까지 길찾기</Link>
        <CanonDiffInfo entry={CANON_DIFFS["system.spawn-policy"]} />
        {(map.id >= 310000000 && map.id < 311000000) && <CanonDiffInfo entry={CANON_DIFFS["edelstein.data-provenance"]} />}
        {((map.id >= 140000000 && map.id < 141000000) || (map.id >= 914000000 && map.id <= 914030000)) && <CanonDiffInfo entry={CANON_DIFFS["aran.data-provenance"]} />}
        {map.original_data_conflict && <CanonDiffInfo entry={CANON_DIFFS["data.map-id-collision"]} />}
      </div>
      <DatasetComparisonNotice type="map" className="mb-4" />
      {map.id >= 802000100 && map.id <= 802000600 && <NeoTokyoLink section="maps" detail />}

      {/* ── 맵 뷰어 ── */}
      {map.original_data_conflict ? (
        <div className="pixel-panel border-amber-400 p-5 mb-6">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-pixel text-sm text-amber-700 dark:text-amber-300">원작 맵 ID 충돌 — 구조 데이터 숨김</h2>
            <CanonDiffInfo entry={CANON_DIFFS["data.map-id-collision"]} align="left" />
          </div>
          <p className="text-xs text-dim mt-2 leading-relaxed">
            메이플랜드 현재 맵은 <b>{map.name_kr}</b>이지만, GMS v92의 같은 ID는 <b>{map.original_name_kr || map.name}</b>입니다.
            잘못된 구조·젠·드롭·포탈을 보여주지 않도록 메이플랜드 실측 확보 전까지 숨겼습니다.
          </p>
        </div>
      ) : <><div className="pixel-panel p-0 overflow-hidden mb-2">
        <div className="flex items-center justify-between border-b-2 border-edge px-2">
          <div className="flex">
            {hasStructure && (
              <button
                onClick={() => setTab("schematic")}
                className={`px-4 py-2 text-sm font-pixel transition-colors ${tab === "schematic" ? "text-maple border-b-2 border-maple -mb-0.5" : "text-dim hover:text-ink"}`}
              >
                스폰 구조도
              </button>
            )}
            <button
              onClick={() => setTab("render")}
              className={`px-4 py-2 text-sm font-pixel transition-colors ${tab === "render" ? "text-maple border-b-2 border-maple -mb-0.5" : "text-dim hover:text-ink"}`}
            >
              실사 맵
            </button>
          </div>
          {tab === "schematic" && (
            <div className="flex items-center gap-3 text-xs">
              <label className="flex items-center gap-1 cursor-pointer text-dim hover:text-ink">
                <input type="checkbox" checked={showSpawns} onChange={(e) => setShowSpawns(e.target.checked)} />
                스폰
              </label>
              <label className="flex items-center gap-1 cursor-pointer text-dim hover:text-ink">
                <input type="checkbox" checked={showPortals} onChange={(e) => setShowPortals(e.target.checked)} />
                포탈
              </label>
            </div>
          )}
        </div>
        {tab === "schematic" && detail ? (
          <MapSchematic detail={detail} portals={map.portals || []} mobColor={mobColor} showSpawns={showSpawns} showPortals={showPortals} />
        ) : (
          <MapRender mapId={mapId} />
        )}
      </div>

      {/* 범례 */}
      {tab === "schematic" && detail && detail.spawns.length > 0 && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mb-2 text-xs text-dim">
          {monsters.filter((m) => (m.spawn_points ?? 0) > 0).map((m) => (
            <span key={m.mob_id} className="flex items-center gap-1.5">
              <span className="inline-block w-2.5 h-2.5 rounded-full" style={{ background: mobColor.get(m.mob_id) }} />
              {m.mob_name_kr || m.mob_name} ×{m.spawn_points}
            </span>
          ))}
          <span className="flex items-center gap-1.5"><span className="inline-block w-2.5 h-2.5 bg-[#4f8ef7]" />포탈</span>
        </div>
      )}
      <p className="text-[11px] text-dim mb-6">
        ※ 구조도·스폰 위치·젠 수는 원작(GMS v92) 데이터 기준 참고값으로, 메이플랜드 실서버와 다를 수 있습니다.
      </p>
      </>}

      {/* ── 출현 몬스터 ── */}
      {monsters.length > 0 && (
        <div className="mb-6">
          <h2 className="font-pixel text-lg font-semibold mb-2 text-ink">👹 출현 몬스터</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
            {monsters.map((m) => {
              const inner = (
                <>
                  <span className="inline-block w-2 h-2 rounded-full shrink-0" style={{ background: mobColor.get(m.mob_id) }} />

                  <EntityIcon type="mob" id={m.mob_id} size={36} />
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-medium truncate">{m.mob_name_kr || m.mob_name}</span>
                    <span className="block text-xs text-dim">
                      Lv.{m.level}{m.hp ? ` · HP ${m.hp.toLocaleString()}` : ""}
                    </span>
                  </span>
                  {(m.spawn_points ?? 0) > 0 ? (
                    <span className="text-sm text-skill font-semibold shrink-0">×{m.spawn_points}</span>
                  ) : detail && detail.spawns.length > 0 ? (
                    <span
                      className="text-[10px] text-dim border border-edge px-1.5 py-0.5 shrink-0"
                      title="원작(2.0 기준) 배치에는 없는 몹 — 1.0 시절 수집 데이터로, 현재는 출현하지 않을 수 있습니다"
                    >
                      원작 미출현
                    </span>
                  ) : m.spawn_count ? (
                    <span className="text-xs text-dim shrink-0">젠 {m.spawn_count}</span>
                  ) : null}
                </>
              );
              const cls = "pixel-card flex items-center gap-2.5 px-3 py-2.5";
              return m.in_reference === false ? (
                <div key={m.mob_id} className={cls}>{inner}</div>
              ) : (
                <Link key={m.mob_id} href={`/mobs/${m.mob_id}`} className={`${cls} hover:border-maple transition-colors`}>
                  {inner}
                </Link>
              );
            })}
          </div>
        </div>
      )}

      {/* ── 드랍템 ── */}
      {drops.length > 0 && (
        <div className="mb-6">
          <h2 className="font-pixel text-lg font-semibold mb-1 text-ink">💰 이 맵에서 얻는 드랍템 <span className="text-sm font-normal text-dim">({confirmedDrops.length}종)</span></h2>
          <p className="text-[11px] text-dim mb-2">
            출현 몬스터들의 드랍 목록 합계 — 확률은 이 맵에서 가장 높은 몬스터 기준이며 옆 표시는 그 숫자의 출처입니다
          </p>
          <DropPatchNotes rows={dropRows} />
          <DropRateGuide sources={dropRows.map((s) => s.drop_rate_source)} />
          {Object.entries(dropsByCategory).map(([cat, list]) => (
            <div key={cat} className="mb-3">
              <h3 className="text-xs font-pixel text-dim mb-1.5">{CATEGORY_KR[cat] || cat} ({list.length})</h3>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-1.5">
                {list.map(renderDropCard)}
              </div>
            </div>
          ))}
          {unverifiedDrops.length > 0 && (
            <details className="mt-2">
              <summary className="cursor-pointer text-xs text-dim hover:text-maple">
                미확인 드랍 {unverifiedDrops.length}종 — 메팁 드롭 테이블에만 있는 연결 (메랜DB·블로그·실측 어디에도 없음)
              </summary>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-1.5 mt-2 opacity-70">
                {unverifiedDrops.map(renderDropCard)}
              </div>
            </details>
          )}
        </div>
      )}

      {/* ── 연결 맵 ── */}
      {portalLinks.length > 0 && (
        <div className="mb-6">
          <h2 className="font-pixel text-lg font-semibold mb-2 text-ink">🚪 연결 맵</h2>
          <div className="pixel-panel divide-y divide-edge/40">
            {portalLinks.map((p, i) => (
              <Link key={i} href={`/maps/${p.toMap}`} className="flex items-center justify-between px-4 py-2.5 hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)]">
                <span className="font-medium text-sm">{p.to_name_kr || p.toName || `맵 #${p.toMap}`}</span>
                <span className="text-xs text-dim">{p.portalName}</span>
              </Link>
            ))}
          </div>
        </div>
      )}

      {/* ── NPC ── */}
      {npcs.length > 0 && (
        <div className="mb-6">
          <h2 className="font-pixel text-lg font-semibold mb-2 text-ink">NPC</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-1.5">
            {npcs.map((n) => (
              <Link key={n.id} href={`/npcs/${n.id}`} className="pixel-card flex items-center gap-2 px-2 py-2 text-sm hover:border-maple transition-colors">
                <EntityIcon type="npc" id={n.id} size={32} />
                <span className="min-w-0 [overflow-wrap:anywhere]">{n.name_kr || n.name}</span>
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
