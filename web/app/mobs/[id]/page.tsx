"use client";
import { formatDropRate, DropRateGuide } from "@/components/DropRateBadge";
import EntityIcon from "@/components/EntityIcon";
import NeoTokyoLink from "@/components/NeoTokyoLink";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { getMob } from "@/lib/api";
import type { Mob, MobDrop, MobSpawn } from "@/lib/types";
import EntityCanonDiffPanel from "@/components/EntityCanonDiffPanel";
import DatasetComparisonNotice from "@/components/DatasetComparisonNotice";
import FieldEvidence from "@/components/FieldEvidence";
import DropRateBadge, { AltRateHint, UnverifiedBadge } from "@/components/DropRateBadge";
import { getEntityCanonDiffs } from "@/lib/entityCanonDiffs";
import { entityIconUrl, hideIconOnError } from "@/lib/icons";
import { requiredAccuracy } from "@/lib/damageFormula";
import { toCategoryKr } from "@/lib/translations";

export default function MobDetailPage() {
  const { id } = useParams();
  const [mob, setMob] = useState<Mob | null>(null);
  const [drops, setDrops] = useState<MobDrop[]>([]);
  const [spawns, setSpawns] = useState<MobSpawn[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getMob(Number(id))
      .then((d) => { setMob(d.mob); setDrops(d.drops || []); setSpawns(d.spawn_maps || []); })
      .catch(() => setMob(null))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="text-center py-12 text-dim">로딩 중...</div>;
  if (!mob) return <div className="text-center py-12 text-dim">몬스터를 찾을 수 없습니다</div>;

  const canonDiffs = getEntityCanonDiffs("mob", mob.id, mob.name);

  const statRows = [
    ["레벨", mob.level],
    ["HP", mob.hp?.toLocaleString()],
    ["MP", mob.mp?.toLocaleString()],
    ["EXP", mob.exp?.toLocaleString()],
    ["방어력", mob.defense],
    ["명중률", mob.accuracy],
    ["회피율", mob.evasion],
    ["물리공격력", mob.physical_damage],
    ["마법공격력", mob.magic_damage],
    ["마법방어력", mob.magic_defense],
    ["이동속도", mob.speed],
  ].filter(([, val]) => val !== undefined && val !== null && val !== 0);

  // 물리 100% 명중. 몬스터보다 레벨이 높아도 더 줄지 않는다. 회피 999는 원작의 '맞지 않는 몬스터' 표시값이다
  const needAccuracy = mob.level && mob.evasion && mob.evasion < 999
    ? [0, 5, 10, 15].filter((gap) => mob.level! - gap >= 1).map((gap) => ({ level: mob.level! - gap, acc: requiredAccuracy(mob.evasion!, mob.level! - gap, mob.level!) }))
    : [];

  return (
    <div className="max-w-3xl mx-auto">
      <Link href="/mobs" className="text-sm text-maple hover:underline">&larr; 몬스터 목록</Link>
      <div className="pixel-panel p-6 mt-3">
        <div className="flex items-start gap-4">
          <img src={entityIconUrl("mob", mob.id)} alt={mob.name} className="w-16 h-16 object-contain" onError={hideIconOnError} />
          <div>
            <h1 className="font-pixel text-2xl font-bold">
              {(() => {
                const kr = mob.names_en?.find(n => n.source === "mapleland-current") || mob.names_en?.find(n => n.source === "kms");
                return kr && kr.name_en !== mob.name ? (
                  <>{kr.name_en} <span className="text-lg font-normal text-dim">({mob.name})</span></>
                ) : mob.name;
              })()}
            </h1>
            <div className="flex flex-wrap gap-1 mt-1">
              {mob.is_boss === 1 && <span className="text-xs px-2 py-0.5 bg-red-100 text-red-700 rounded inline-block">보스</span>}
              {mob.is_undead === 1 && <span className="text-xs px-2 py-0.5 bg-purple-100 text-purple-700 rounded inline-block">언데드</span>}
              {mob.spawn_time && <span className="text-xs px-2 py-0.5 bg-blue-100 text-blue-700 rounded inline-block">젠타임: {mob.spawn_time}</span>}
            </div>
          </div>
        </div>
        <EntityCanonDiffPanel entries={canonDiffs} />
        <DatasetComparisonNotice type="mob" className="mt-3" />
        {mob.id >= 9400253 && mob.id <= 9400273 && <NeoTokyoLink section="monsters" detail />}
        {mob.id >= 9500143 && mob.id <= 9500154 && (
          <p className="mt-3 text-sm text-dim">
            크리스마스 이벤트 지역(행복한 마을 · 눈 덮인 숲) 몬스터입니다. 2027년 1월 7일 0시까지만 나옵니다.
            레벨은 공지, HP · 경험치와 「이벤트」 표시 드롭은 <a href="https://www.youtube.com/watch?v=DSkoeJwUqDU" target="_blank" rel="noreferrer" className="text-maple underline">난동군 영상</a> 기준입니다.
            나머지 드롭은 원작 코크타운 자료라 실제와 다를 수 있습니다.
          </p>
        )}
        {mob.id >= 9500383 && mob.id <= 9500389 && (
          <p className="mt-3 text-sm text-dim">
            황금사원 이벤트 던전의 몬스터입니다. 2027년 2월 1일 0시까지만 나옵니다.{" "}
            <Link href="/events/golden-temple-2026" className="text-maple underline">입장 방법과 분당 경험치 보기</Link>
          </p>
        )}
        <FieldEvidence entries={mob.field_evidence} />
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mt-6">
          {statRows.map(([label, val]) => (
            <div key={String(label)}><span className="text-sm text-dim">{label}</span><p className="font-medium">{val ?? "-"}</p></div>
          ))}
        </div>
        {needAccuracy.length > 0 && (
          <div className="mt-5 border-t border-edge/40 pt-4">
            <h2 className="text-sm text-dim">빗나가지 않는 명중 (물리)</h2>
            <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-4">
              {needAccuracy.map((r) => (
                <div key={r.level}><dt className="text-xs text-dim">내 레벨 {r.level}{r.level === mob.level ? " 이상" : ""}</dt><dd className="font-medium">{r.acc}</dd></div>
              ))}
            </dl>
            <p className="mt-2 text-xs text-dim">회피율로 계산한 참고값입니다. 내 스펙으로 보려면 <Link href="/hp-exp" className="text-maple underline">체력 대비 경험치</Link>를 쓰세요.</p>
          </div>
        )}
      </div>

      {drops.length > 0 && (
        <div className="mt-6">
          <h2 className="font-pixel text-lg font-semibold mb-1">드롭 아이템</h2>
          <DropRateGuide sources={drops.map((row) => row.drop_rate_source)} />
          {drops.some((d) => (d.name_kr || d.name || "").endsWith("카드")) && (
            <p className="text-[11px] text-dim mb-2">※ 몬스터 카드 드롭률은 7/31 패치로 메랜에서 전면 재조정 — 표기 수치(원작 기준)와 다를 수 있습니다</p>
          )}
          {drops.some((d) => d.unverified) && (
            <p className="text-[11px] text-dim mb-2">※ 점선 「미확인」 표시는 메팁 드롭 테이블에만 있는 연결입니다 — 메랜DB·블로그·실측 어디에도 없어 뒤쪽에 따로 둡니다</p>
          )}
          <div className="pixel-panel divide-y divide-edge/40">
            {drops.map((d) => (
              <Link key={d.id} href={`/items/${d.id}`} className={`flex items-center gap-2 px-3 py-3 hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)] ${d.unverified ? "opacity-70" : ""}`}>
                <EntityIcon type="item" id={d.id} />
                <div className="min-w-0 flex-1 flex flex-wrap items-center gap-1">
                  <span className="basis-full font-medium [overflow-wrap:anywhere]">{d.name_kr || d.name}</span>
                  {d.category && <span className="text-xs text-dim bg-surface2 px-1.5 py-0.5 rounded">{toCategoryKr(d.category)}</span>}
                  <UnverifiedBadge unverified={d.unverified} />
                </div>
                {(d.drop_rate != null || d.drop_rate_source) && (
                  <span className="flex max-w-[42%] flex-wrap items-center justify-end gap-1 text-right text-sm text-dim">
                    {d.drop_rate != null && formatDropRate(d.drop_rate)}
                    <DropRateBadge source={d.drop_rate_source} />
                    <AltRateHint rate={d.drop_rate} source={d.drop_rate_source} matipRate={d.matip_rate} kibunRate={d.kibun_rate} />
                  </span>
                )}
              </Link>
            ))}
          </div>
        </div>
      )}

      {spawns.length > 0 && (
        <div className="mt-6">
          <h2 className="font-pixel text-lg font-semibold mb-1">출현 맵</h2>
          {spawns.some((s) => s.spawn_count) && (
            <p className="text-[11px] text-dim mb-2">※ 젠 수는 원작(KMS) 기준 참고값 · 메이플랜드 자체 젠과 다를 수 있습니다</p>
          )}
          <div className="pixel-panel divide-y divide-edge/40">
            {spawns.map((s) => (
              <Link key={s.id} href={`/maps/${s.id}`} className="flex items-center gap-2 px-3 py-3 hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)]">
                <span className="font-medium">{s.name_kr || s.name}</span>
                <span className="text-sm text-dim flex items-center gap-2">
                  {s.spawn_count ? <span className="text-skill font-medium">젠 {s.spawn_count}마리</span> : null}
                  {s.area && <span>{s.area}</span>}
                </span>
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
