import type { Metadata } from "next";
import Link from "next/link";
import {
  ARAN_ADDITIONS, ARAN_ADVANCEMENTS, ARAN_BUILD, ARAN_COMMANDS, ARAN_EVENTS, ARAN_GUIDE, ARAN_SOURCES, ARAN_TO_CHECK, ARAN_WOLF,
  type Evidence,
} from "@/data/aran";

export const metadata: Metadata = {
  title: "아란 종합 가이드",
  description: "메이플랜드 아란 스킬, 마스터리북 드롭, 전직과 리엔 퀘스트, 류호, 장비 정리",
};

const EVIDENCE: Record<Evidence, { label: string; className: string }> = {
  official: { label: "메랜 공식", className: "text-slime bg-[color-mix(in_srgb,var(--c-slime)_16%,transparent)]" },
  original: { label: "원작 참고", className: "text-skill bg-[color-mix(in_srgb,var(--c-skill)_16%,transparent)]" },
  unknown: { label: "미공개", className: "text-dim bg-surface2" },
};

const STAT_LABEL: Record<string, string> = {
  incPAD: "공격력", incMAD: "마력", incPDD: "물리방어력", incSTR: "STR", incDEX: "DEX", incINT: "INT", incLUK: "LUK", incMHP: "HP", incMMP: "MP",
};

const QUEST_CHAINS = [
  ["아이를 구해주세요1", "튜토리얼 · 리엔의 첫걸음"],
  ["다섯 명의 영웅", "전직"],
  ["새로운 시작", "블랙윙 · 봉인석 스토리"],
  ["수상한 존", "리스항구 곁가지"],
  ["푸니의 부탁", "류호 라이딩"],
] as const;

function EvidenceBadge({ level }: { level: Evidence }) {
  const item = EVIDENCE[level];
  return <span className={`inline-flex shrink-0 rounded px-2 py-0.5 text-xs font-semibold ${item.className}`}>{item.label}</span>;
}

function SectionTitle({ children, level }: { children: React.ReactNode; level?: Evidence }) {
  return (
    <div className="mb-3 flex flex-wrap items-center gap-2">
      <h2 className="font-pixel text-xl font-bold text-ink">{children}</h2>
      {level && <EvidenceBadge level={level} />}
    </div>
  );
}

function statText(stats: Record<string, number | undefined>) {
  return Object.entries(stats).filter(([key]) => STAT_LABEL[key]).map(([key, value]) => `${STAT_LABEL[key]} +${value}`).join(" · ");
}

export default function AranGuidePage() {
  const { skills, books, quests, mobs, gear, maps } = ARAN_GUIDE;
  return (
    <div className="mx-auto max-w-5xl space-y-9">
      <header>
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <EvidenceBadge level="official" />
          <span className="text-xs text-dim">2026-12-24 출시 · 최대 레벨 200</span>
        </div>
        <h1 className="font-pixel text-2xl font-bold text-ink">아란 종합 가이드</h1>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-dim">
          폴암을 휘둘러 콤보를 쌓고, 방향키와 공격 키를 조합해 스킬을 쓰는 직업입니다.
          스킬 6종은 12/24 패치노트의 조정값이고, 나머지 수치 · 드롭 · 퀘스트는 빅뱅 전 원작 자료입니다. 조정된 스킬 5종의 변경 전 값이 원작과 같아서, 나머지도 원작과 비슷할 것으로 봅니다.
        </p>
        <nav className="mt-4 flex flex-wrap gap-2" aria-label="아란 바로가기">
          <Link href="/skill-sim#f=r&j=아란" className="pixel-btn px-3 py-2 text-xs">스킬 시뮬레이터</Link>
          <Link href="/nhit" className="pixel-btn px-3 py-2 text-xs">엔방컷</Link>
          <Link href="/skills?job_class=아란" className="pixel-btn px-3 py-2 text-xs">스킬 DB</Link>
          <Link href="/quests?area=리엔" className="pixel-btn px-3 py-2 text-xs">퀘스트 DB</Link>
          <Link href="/leveling?job=아란" className="pixel-btn px-3 py-2 text-xs">사냥터</Link>
          <Link href="/skill-quests?job=아란" className="pixel-btn px-3 py-2 text-xs">스킬 획득</Link>
        </nav>
      </header>

      <section>
        <SectionTitle>무엇이 추가됐나</SectionTitle>
        <dl className="divide-y divide-edge border-y border-edge">
          {ARAN_ADDITIONS.map((row) => (
            <div key={row.title} className="grid gap-1 py-3 sm:grid-cols-[9rem_1fr]">
              <dt className="flex items-center gap-2 text-sm font-semibold text-ink sm:items-start">{row.title}<EvidenceBadge level={row.evidence} /></dt>
              <dd className="text-sm leading-relaxed text-dim">{row.body}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section>
        <SectionTitle level="official">12/24 패치노트의 스킬 조정</SectionTitle>
        <ul className="divide-y divide-edge border-y border-edge">
          {skills.filter((s) => s.adjusted).map((s) => (
            <li key={s.id} className="grid gap-1 py-3 text-sm sm:grid-cols-[9rem_1fr]">
              <Link href={`/skills/${s.id}`} className="font-semibold text-ink hover:text-maple">{s.name}</Link>
              <span className="text-dim">{s.adjusted}</span>
            </li>
          ))}
        </ul>
        <p className="mt-2 text-xs leading-relaxed text-dim">마스터 레벨 값만 공개됐습니다. 중간 레벨은 원작 값으로 보여주고 따로 표시합니다.</p>
      </section>

      <section>
        <SectionTitle level="official">이벤트 · 2027년 2월 1일 0시까지</SectionTitle>
        <ul className="divide-y divide-edge border-y border-edge">
          {ARAN_EVENTS.map((e) => (
            <li key={e.title} className="grid gap-1 py-3 text-sm sm:grid-cols-[11rem_1fr]">
              <span className="font-semibold text-ink">{e.title}</span>
              <div><p className="text-ink">{e.reward}</p><p className="mt-1 text-xs text-dim">{e.who} · {e.npc}</p></div>
            </li>
          ))}
        </ul>
        <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
          <Link href="/events/aran-growth-2026" className="text-maple underline">아란 성장 지원 이벤트</Link>
          <Link href="/events/golden-temple-2026" className="text-maple underline">황금사원으로의 초대</Link>
        </p>
      </section>

      <section>
        <SectionTitle level="original">조작</SectionTitle>
        <div className="pixel-panel overflow-x-auto" tabIndex={0} role="region" aria-label="아란 조작 표">
          <table className="w-full text-sm">
            <thead className="border-b border-edge text-left text-xs text-dim"><tr><th className="px-3 py-2">스킬</th><th className="px-3 py-2">입력</th><th className="px-3 py-2">조건</th></tr></thead>
            <tbody>
              {ARAN_COMMANDS.map((c) => (
                <tr key={c.skill} className="border-b border-edge/40 last:border-0">
                  <td className="px-3 py-2 font-medium text-ink">{c.skill}</td><td className="px-3 py-2 text-maple">{c.input}</td><td className="px-3 py-2 text-dim">{c.need}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs leading-relaxed text-dim">오른쪽을 볼 때 기준입니다.</p>
      </section>

      <section>
        <SectionTitle level="original">스킬 {skills.length}종</SectionTitle>
        <div className="space-y-3">
          {["1차", "2차", "3차", "4차"].map((branch) => {
            const rows = skills.filter((s) => s.branch === branch);
            return (
              <details key={branch} className="pixel-panel overflow-hidden" open={branch === "1차"}>
                <summary className="cursor-pointer bg-surface2 px-4 py-3 font-pixel text-sm font-bold text-ink">{branch} · {rows.length}개</summary>
                <p className="border-b border-edge px-4 py-3 text-xs leading-relaxed text-dim">
                  <b className="text-ink">찍는 순서</b> {ARAN_BUILD.find((b) => b.branch === branch)?.order}
                </p>
                <ul>
                  {rows.map((s) => (
                    <li key={s.id} className="flex gap-3 border-b border-edge/40 px-4 py-3 last:border-0">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src={`/skill-icons/${s.icon}.png`} alt="" width={32} height={32} className="h-8 w-8 shrink-0" loading="lazy" />
                      <div className="min-w-0">
                        <p className="text-sm"><Link href={`/skills/${s.id}`} className="font-semibold text-ink hover:text-maple">{s.name}</Link> <span className="text-xs text-maple">마스터 {s.master}</span>{s.adjusted && <> <EvidenceBadge level="official" /></>}</p>
                        <p className="mt-1 whitespace-pre-line text-sm leading-relaxed text-dim">{s.description}</p>
                        <p className="mt-1 text-xs leading-relaxed text-skill">{s.effect}</p>
                      </div>
                    </li>
                  ))}
                </ul>
              </details>
            );
          })}
        </div>
      </section>

      <section>
        <SectionTitle level="original">스킬북 · 마스터리북</SectionTitle>
        <p className="mb-3 text-sm leading-relaxed text-dim">
          진한 이름은 빅뱅 전 KMS 자료와 드롭 데이터가 일치한 몬스터, 흐린 이름은 한쪽 자료에만 있는 미확인 몬스터입니다.
          원작의 사용 성공률은 20이 70%(스킬 Lv.5 이상), 30이 50%(스킬 Lv.15 이상)입니다.
        </p>
        <ul className="divide-y divide-edge border-y border-edge">
          {books.map((book) => (
            <li key={book.id} className="grid gap-1 py-3 sm:grid-cols-[15rem_1fr]">
              <Link href={`/items/${book.id}`} className="text-sm font-semibold text-ink hover:text-maple">{book.name}</Link>
              <span className="flex flex-wrap gap-x-3 gap-y-1 text-sm">
                {book.drops.map((d) => (
                  <Link key={d.id} href={`/mobs/${d.id}`} className={d.confirmed ? "text-maple hover:underline" : "text-dim hover:underline"}>
                    {d.name}{d.confirmed ? "" : " (미확인)"}
                  </Link>
                ))}
              </span>
            </li>
          ))}
        </ul>
        <p className="mt-2 text-xs leading-relaxed text-dim">오버 스윙 · 하이 마스터리 · 프리즈 스탠딩은 4차 전직 때 Lv.10까지 열립니다. 메이플 용사 마스터리북은 다른 직업과 같습니다(20 혼테일, 30 핑크빈).</p>
      </section>

      <section>
        <SectionTitle level="original">전직</SectionTitle>
        <ol className="divide-y divide-edge border-y border-edge">
          {ARAN_ADVANCEMENTS.map((a) => (
            <li key={a.level} className="grid gap-1 py-3 sm:grid-cols-[7rem_1fr]">
              <span className="font-pixel text-sm font-bold text-maple">Lv.{a.level} {a.name}</span>
              <div><p className="text-sm text-ink">{a.quests}</p><p className="mt-1 text-xs text-dim">{a.task}</p></div>
            </li>
          ))}
        </ol>
        <p className="mt-2 text-xs leading-relaxed text-dim">원작은 &lsquo;과거 잃은 영웅&rsquo; 퀘스트를 순서대로 진행해야 전직과 스킬 습득이 정상으로 된다고 안내했습니다. 풀 스윙은 Lv.70 &lsquo;나인하트의 감사&rsquo;까지 끝내야 배웁니다.</p>
      </section>

      <section>
        <SectionTitle level="original">퀘스트 {quests.length}종</SectionTitle>
        <div className="space-y-3">
          {QUEST_CHAINS.map(([chain, label]) => {
            const rows = quests.filter((q) => q.chain === chain);
            return (
              <details key={chain} className="pixel-panel overflow-hidden">
                <summary className="cursor-pointer bg-surface2 px-4 py-3 font-pixel text-sm font-bold text-ink">{label} · {rows.length}개</summary>
                <ul>
                  {rows.map((q) => (
                    <li key={q.id} className="border-b border-edge/40 px-4 py-3 last:border-0">
                      <p className="text-sm"><Link href={`/quests/${q.id}`} className="font-semibold text-ink hover:text-maple">{q.name}</Link> <span className="text-xs text-dim">{q.level ? `Lv.${q.level} · ` : ""}{q.npc}</span></p>
                      <p className="mt-1 text-xs leading-relaxed text-dim">{q.conditions.filter((c) => !c.startsWith("선행:")).join(" · ")}</p>
                      {(q.exp > 0 || q.reward) && <p className="mt-1 text-xs leading-relaxed text-skill">{[q.exp > 0 && `경험치 ${q.exp.toLocaleString("ko-KR")}`, q.reward].filter(Boolean).join(" · ")}</p>}
                    </li>
                  ))}
                </ul>
              </details>
            );
          })}
        </div>
      </section>

      <section>
        <SectionTitle level="original">류호 라이딩</SectionTitle>
        <ul className="divide-y divide-edge border-y border-edge">
          {ARAN_WOLF.map((w) => (
            <li key={w.level} className="grid gap-1 py-3 text-sm sm:grid-cols-[11rem_1fr]"><span className="font-semibold text-ink">Lv.{w.level} {w.name}</span><span className="text-dim">{w.cost}</span></li>
          ))}
        </ul>
      </section>

      <section>
        <SectionTitle level="original">아란 장비</SectionTitle>
        <p className="mb-3 text-sm leading-relaxed text-dim">아래는 퀘스트 · 이벤트로 받는 아란 전용 장비입니다. 그 밖에는 전사 방어구와 폴암을 함께 씁니다. 훈장 8종은 <Link href="/medals" className="text-maple underline">훈장 가이드</Link>에 있습니다.</p>
        <ul className="divide-y divide-edge border-y border-edge">
          {gear.map((g) => (
            <li key={g.id} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-3 text-sm">
              <Link href={`/items/${g.id}`} className="font-semibold text-ink hover:text-maple">{g.name}</Link>
              <span className="text-xs text-dim">{g.level ? `Lv.${g.level}` : "제한 없음"}</span>
              <span className="text-xs text-skill">{statText(g.stats)}</span>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <SectionTitle level="original">몬스터와 맵</SectionTitle>
        <div className="space-y-3">
          <details className="pixel-panel overflow-hidden">
            <summary className="cursor-pointer bg-surface2 px-4 py-3 font-pixel text-sm font-bold text-ink">몬스터 · {mobs.length}종</summary>
            <ul>{mobs.map((m) => (
              <li key={m.id} className="flex flex-wrap items-baseline gap-x-3 border-b border-edge/40 px-4 py-2 text-sm last:border-0">
                <Link href={`/mobs/${m.id}`} className="font-medium text-ink hover:text-maple">{m.name}</Link>
                <span className="text-xs text-dim">Lv.{m.level} · HP {m.hp.toLocaleString("ko-KR")} · 경험치 {m.exp.toLocaleString("ko-KR")}</span>
              </li>
            ))}</ul>
          </details>
          <details className="pixel-panel overflow-hidden">
            <summary className="cursor-pointer bg-surface2 px-4 py-3 font-pixel text-sm font-bold text-ink">맵 · {maps.length}곳</summary>
            <p className="flex flex-wrap gap-x-4 gap-y-2 px-4 py-3 text-sm">{maps.map((m) => <Link key={m.id} href={`/maps/${m.id}`} className="text-maple hover:underline">{m.name}</Link>)}</p>
          </details>
        </div>
      </section>

      <section>
        <SectionTitle level="unknown">게임에서 확인할 것</SectionTitle>
        <ul className="list-disc space-y-1 pl-5 text-sm leading-relaxed text-dim">{ARAN_TO_CHECK.map((t) => <li key={t}>{t}</li>)}</ul>
      </section>

      <section>
        <SectionTitle>출처</SectionTitle>
        <ul className="space-y-2 text-sm">
          {ARAN_SOURCES.map((s) => <li key={s.href}><a href={s.href} target="_blank" rel="noreferrer" className="text-maple hover:underline">{s.label} ↗</a></li>)}
        </ul>
        <p className="mt-2 text-xs leading-relaxed text-dim">스킬 레벨표와 퀘스트 조건은 GMS v83, 맵 구조는 GMS v92 데이터입니다. 이벤트 반지와 훈장 수치는 공지에 첨부된 툴팁 값입니다.</p>
      </section>
    </div>
  );
}
