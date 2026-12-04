"use client";

/* 몬스터 카드 배틀 — 몬스터 20장을 10장씩 나눠 가진 뒤, 공격 차례인 쪽이 레벨·HP·경험치 중 하나를 골라
 * 더 높은 쪽이 두 카드를 모두 가져간다. 카드를 다 뺏거나 30판 뒤 카드가 많은 쪽이 승리.
 * 카드 수치는 메이플랜드 노출 몬스터의 DB 값(/api/playground/mob-cards/deck). 컴퓨터는 덱 안 순위가 가장 높은 능력치를 고른다. */

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";
const MAX_ROUNDS = 30;

interface Card { id: number; name: string; level: number; hp: number; exp: number; region: string; icon_url: string }
type Stat = "level" | "hp" | "exp";
type Side = "me" | "cpu";
const STATS: { key: Stat; label: string }[] = [
  { key: "level", label: "레벨" },
  { key: "hp", label: "HP" },
  { key: "exp", label: "경험치" },
];

interface Reveal { mine: Card; theirs: Card; stat: Stat; winner: Side | "tie"; chooser: Side }

function shuffle<T>(arr: T[]): T[] {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function MobCard({ card, hidden, highlight }: { card?: Card; hidden?: boolean; highlight?: Stat }) {
  if (!card) return <div className="pixel-card h-56 flex items-center justify-center text-dim text-sm">카드 없음</div>;
  if (hidden) return <div className="pixel-card h-56 flex items-center justify-center font-pixel text-3xl text-dim">?</div>;
  return (
    <div className="pixel-card p-3 h-56 flex flex-col">
      <div className="h-16 flex items-center justify-center">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={card.icon_url} alt="" className="max-h-16 max-w-full object-contain" loading="lazy" />
      </div>
      <Link href={`/mobs/${card.id}`} className="mt-1 text-center font-bold text-sm text-ink hover:text-maple truncate">{card.name}</Link>
      <div className="text-center text-[11px] text-dim truncate">{card.region}</div>
      <dl className="mt-auto space-y-0.5 text-sm">
        {STATS.map((s) => (
          <div key={s.key} className={`flex justify-between px-1 ${highlight === s.key ? "bg-maple/20 text-maple font-bold" : ""}`}>
            <dt>{s.label}</dt><dd className="font-pixel">{card[s.key].toLocaleString()}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export default function MobCardsPage() {
  const [all, setAll] = useState<Card[]>([]);
  const [mine, setMine] = useState<Card[]>([]);
  const [theirs, setTheirs] = useState<Card[]>([]);
  const [pot, setPot] = useState<Card[]>([]);
  const [turn, setTurn] = useState<Side>("me");
  const [round, setRound] = useState(1);
  const [reveal, setReveal] = useState<Reveal | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const newGame = useCallback(() => {
    setLoading(true); setError("");
    fetch(`${API_BASE}/api/playground/mob-cards/deck`)
      .then((r) => { if (!r.ok) throw new Error(); return r.json(); })
      .then((d: { cards: Card[] }) => {
        const deck = shuffle(d.cards);
        setAll(deck);
        setMine(deck.slice(0, deck.length / 2));
        setTheirs(deck.slice(deck.length / 2));
        setPot([]); setTurn("me"); setRound(1); setReveal(null);
      })
      .catch(() => setError("카드를 불러오지 못했습니다."))
      .finally(() => setLoading(false));
  }, []);
  useEffect(() => { newGame(); }, [newGame]);

  // 컴퓨터: 자기 카드의 능력치가 덱 전체에서 몇 번째인지 보고 가장 강한 능력치를 고른다
  const ranks = useMemo(() => {
    const sorted = Object.fromEntries(STATS.map((s) => [s.key, all.map((c) => c[s.key]).sort((a, b) => a - b)])) as Record<Stat, number[]>;
    return (card: Card, stat: Stat) => sorted[stat].filter((v) => v < card[stat]).length / Math.max(1, sorted[stat].length - 1);
  }, [all]);

  const over = all.length > 0 && (mine.length === 0 || theirs.length === 0 || round > MAX_ROUNDS);

  const play = (stat: Stat) => {
    if (reveal || over || !mine.length || !theirs.length) return;
    const a = mine[0], b = theirs[0];
    const winner: Side | "tie" = a[stat] === b[stat] ? "tie" : a[stat] > b[stat] ? "me" : "cpu";
    setReveal({ mine: a, theirs: b, stat, winner, chooser: turn });
  };

  const next = () => {
    if (!reveal) return;
    const restMine = mine.slice(1), restTheirs = theirs.slice(1);
    const table = [reveal.mine, reveal.theirs];
    if (reveal.winner === "tie") {
      setMine(restMine); setTheirs(restTheirs); setPot([...pot, ...table]);
    } else if (reveal.winner === "me") {
      setMine([...restMine, ...table, ...pot]); setTheirs(restTheirs); setPot([]); setTurn("me");
    } else {
      setTheirs([...restTheirs, ...table, ...pot]); setMine(restMine); setPot([]); setTurn("cpu");
    }
    setRound((r) => r + 1);
    setReveal(null);
  };

  const cpuPick = (): Stat => {
    const card = theirs[0];
    return STATS.map((s) => s.key).sort((x, y) => ranks(card, y) - ranks(card, x))[0];
  };

  if (error) return <div className="max-w-2xl mx-auto pixel-panel p-6 text-sm">{error} <button onClick={newGame} className="text-maple underline">다시 시도</button></div>;
  if (!all.length || loading) return <p className="text-center py-12 text-dim">카드를 섞는 중…</p>;

  const result = over ? (mine.length > theirs.length ? "승리!" : mine.length < theirs.length ? "패배…" : "무승부") : null;

  return (
    <div className="max-w-2xl mx-auto space-y-4">
      <header>
        <h1 className="font-pixel text-2xl">🃏 몬스터 카드 배틀</h1>
        <p className="text-sm text-dim mt-1">맨 위 카드끼리 겨룹니다. 공격 차례인 쪽이 레벨·HP·경험치 중 하나를 고르고, 더 높은 쪽이 두 장을 모두 가져갑니다. 비기면 다음 판 승자가 쌓인 카드를 가져가요. 상대 카드를 모두 뺏거나 {MAX_ROUNDS}판 뒤 카드가 많으면 승리!</p>
      </header>

      <div className="flex items-center justify-between text-sm font-pixel">
        <span>나 <b className="text-maple">{mine.length}</b>장</span>
        <span className="text-dim">{Math.min(round, MAX_ROUNDS)} / {MAX_ROUNDS}판{pot.length > 0 && ` · 쌓인 카드 ${pot.length}`}</span>
        <span>컴퓨터 <b className="text-maple">{theirs.length}</b>장</span>
      </div>

      {over ? (
        <section className="pixel-panel p-6 text-center space-y-3">
          <p className="font-pixel text-2xl">{result}</p>
          <p className="text-sm text-dim">카드 {mine.length} : {theirs.length}</p>
          <button type="button" onClick={newGame} className="pixel-btn px-5 py-2">새 게임</button>
        </section>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3">
            <div><p className="text-xs text-dim mb-1 font-pixel">내 카드</p><MobCard card={mine[0]} highlight={reveal?.stat} /></div>
            <div><p className="text-xs text-dim mb-1 font-pixel">컴퓨터 카드</p><MobCard card={theirs[0]} hidden={!reveal} highlight={reveal?.stat} /></div>
          </div>

          {reveal ? (
            <section className="pixel-panel p-4 text-center space-y-2">
              <p className="text-sm">
                {reveal.chooser === "me" ? "내가" : "컴퓨터가"} <b>{STATS.find((s) => s.key === reveal.stat)?.label}</b>을(를) 골랐습니다 —{" "}
                <b className={reveal.winner === "me" ? "text-slime" : reveal.winner === "cpu" ? "text-mush" : "text-ink"}>
                  {reveal.winner === "me" ? "내가 이겼어요!" : reveal.winner === "cpu" ? "컴퓨터가 가져갑니다" : "비겼어요"}
                </b>
              </p>
              <button type="button" onClick={next} className="pixel-btn px-5 py-2 text-sm">다음 판</button>
            </section>
          ) : turn === "me" ? (
            <section className="pixel-panel p-4 space-y-2">
              <p className="text-sm text-center">내 차례 — 겨룰 능력치를 고르세요</p>
              <div className="grid grid-cols-3 gap-2">
                {STATS.map((s) => <button key={s.key} type="button" onClick={() => play(s.key)} className="pixel-btn py-2.5 text-sm">{s.label}</button>)}
              </div>
            </section>
          ) : (
            <section className="pixel-panel p-4 text-center space-y-2">
              <p className="text-sm">컴퓨터 차례입니다</p>
              <button type="button" onClick={() => play(cpuPick())} className="pixel-btn px-5 py-2 text-sm">컴퓨터 선택 보기</button>
            </section>
          )}
        </>
      )}

      <p className="text-xs text-dim">카드는 메이플랜드에 나오는 일반 몬스터(보스 제외) 중 매 게임 20장을 무작위로 뽑습니다. 수치는 도감 기준입니다.</p>
    </div>
  );
}
