"use client";

/* 몇 번 만에 갈까? — 길찾기 그래프로 두 맵 사이 최단 이동 횟수를 맞히는 하루 5문제.
 * 문제는 KST 날짜 시드로 서버가 고정 출제(/api/route/quiz). 기록은 이 브라우저(localStorage)에만 남는다. */

import Link from "next/link";
import { useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

interface QuizMap { id: number; name: string; region: string }
interface Round { from: QuizMap; to: QuizMap; moves: number; choices: number[] }
interface Step { map_id: number; name: string; region: string; via: string | null; label: string }
interface Saved { answers: number[]; solved: boolean; score: number }

const VIA_ICON: Record<string, string> = { portal: "🚪", ship: "🚢", instant: "🕊️" };

function storageKey(date: string) { return `route_quiz_${date}`; }

export default function RouteQuizPage() {
  const [date, setDate] = useState("");
  const [rounds, setRounds] = useState<Round[]>([]);
  const [answers, setAnswers] = useState<number[]>([]);
  const [paths, setPaths] = useState<Record<number, Step[]>>({});
  const [attempt, setAttempt] = useState(0);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    fetch(`${API_BASE}/api/route/quiz`)
      .then((r) => { if (!r.ok) throw new Error(); return r.json(); })
      .then((d: { date: string; rounds: Round[] }) => {
        setDate(d.date);
        setRounds(d.rounds);
        try {
          const saved: Saved | null = JSON.parse(localStorage.getItem(storageKey(d.date)) || "null");
          if (saved?.answers) setAnswers(saved.answers.slice(0, d.rounds.length));
        } catch { /* ignore */ }
      })
      .catch(() => setError("문제를 불러오지 못했습니다."));
  }, [attempt]);

  const idx = answers.length;
  const finished = rounds.length > 0 && idx >= rounds.length;
  const score = answers.filter((a, i) => rounds[i] && a === rounds[i].moves).length;

  // 답한 문제의 경로를 펼쳐 보여 준다
  useEffect(() => {
    answers.forEach((_, i) => {
      const r = rounds[i];
      if (!r || paths[i]) return;
      fetch(`${API_BASE}/api/route?from=${r.from.id}&to=${r.to.id}`)
        .then((res) => res.json())
        .then((d) => setPaths((prev) => ({ ...prev, [i]: d.steps || [] })))
        .catch(() => { /* 경로 표시는 선택 사항 */ });
    });
  }, [answers, rounds, paths]);

  const answer = (choice: number) => {
    if (finished) return;
    const next = [...answers, choice];
    setAnswers(next);
    const done = next.length >= rounds.length;
    const sc = next.filter((a, i) => a === rounds[i].moves).length;
    try { localStorage.setItem(storageKey(date), JSON.stringify({ answers: next, solved: done, score: sc } satisfies Saved)); } catch { /* ignore */ }
  };

  const share = () => {
    const marks = rounds.map((r, i) => (answers[i] === r.moves ? "🟩" : Math.abs(answers[i] - r.moves) <= 1 ? "🟨" : "🟥")).join("");
    const text = `🧭 몇 번 만에 갈까? ${date}\n${marks} ${score}/${rounds.length}\n${window.location.origin}/route-quiz`;
    navigator.clipboard.writeText(text).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500); }).catch(() => { /* ignore */ });
  };

  if (error) return <div className="max-w-2xl mx-auto pixel-panel p-6 text-sm" role="alert">{error} <button className="pixel-btn px-3 min-h-11" onClick={() => { setError(""); setAttempt((n) => n + 1); }}>다시 시도</button></div>;
  if (!rounds.length) return <p className="text-center py-12 text-dim">오늘의 문제를 불러오는 중…</p>;

  return (
    <div className="max-w-2xl mx-auto space-y-4">
      <header>
        <h1 className="font-pixel text-2xl">🧭 몇 번 만에 갈까?</h1>
        <p className="text-sm text-dim mt-1">출발 맵에서 도착 맵까지 가장 적게 움직이면 몇 번 만에 갈까요? 포털 한 번, 배 한 번 탑승, NPC 이동 한 번을 각각 1번으로 셉니다. 매일 5문제가 새로 나옵니다.</p>
      </header>

      <div className="flex gap-1" aria-label="진행">
        {rounds.map((r, i) => (
          <span key={i} className={`flex-1 h-2 ${i < idx ? (answers[i] === r.moves ? "bg-slime" : "bg-mush") : i === idx ? "bg-maple" : "bg-edge"}`} />
        ))}
      </div>

      {!finished && (
        <section className="pixel-panel p-5 space-y-4">
          <p className="text-xs text-dim font-pixel">{idx + 1} / {rounds.length}</p>
          <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3 text-center">
            <div className="pixel-card p-3"><div className="text-[11px] text-dim">{rounds[idx].from.region}</div><b className="text-ink">{rounds[idx].from.name}</b></div>
            <span className="text-2xl">→</span>
            <div className="pixel-card p-3"><div className="text-[11px] text-dim">{rounds[idx].to.region}</div><b className="text-ink">{rounds[idx].to.name}</b></div>
          </div>
          <div className="grid grid-cols-4 gap-2">
            {rounds[idx].choices.map((c) => (
              <button key={c} type="button" onClick={() => answer(c)} className="pixel-btn py-3 font-pixel text-lg">{c}번</button>
            ))}
          </div>
        </section>
      )}

      {finished && (
        <section className="pixel-panel p-5 text-center space-y-3">
          <p className="font-pixel text-xl">오늘 {score} / {rounds.length}</p>
          <p className="text-sm text-dim">{score === rounds.length ? "길 안내원으로 모시겠습니다!" : score >= 3 ? "메이플 월드 지리에 밝으시네요." : "내일 다시 도전해 보세요."}</p>
          <button type="button" onClick={share} className="pixel-btn px-4 py-2 text-sm">{copied ? "복사했어요" : "결과 복사"}</button>
        </section>
      )}

      {answers.map((a, i) => {
        const r = rounds[i];
        if (!r) return null;
        const ok = a === r.moves;
        return (
          <details key={i} className="pixel-panel p-4" open={i === answers.length - 1}>
            <summary className="cursor-pointer text-sm">
              <b className={ok ? "text-slime" : "text-mush"}>{ok ? "정답" : "오답"}</b> · {r.from.name} → {r.to.name} · 정답 <b>{r.moves}번</b>{!ok && <span className="text-dim"> (내 답 {a}번)</span>}
            </summary>
            <ol className="mt-3 space-y-1 text-sm">
              {(paths[i] || []).map((s, j) => (
                <li key={`${s.map_id}-${j}`} className="flex gap-2">
                  <span className="w-5 text-center">{j === 0 ? "S" : VIA_ICON[s.via || ""] || "·"}</span>
                  <Link href={`/maps/${s.map_id}`} className="text-ink hover:text-maple">{s.name}</Link>
                  {s.via && s.via !== "portal" && <span className="text-[11px] text-dim">{s.label}</span>}
                </li>
              ))}
            </ol>
            <Link href={`/route?from=${r.from.id}&to=${r.to.id}`} className="text-xs text-maple underline mt-2 inline-block">길찾기에서 보기</Link>
          </details>
        );
      })}

      <p className="text-xs text-dim">경로는 원작(GMS v92) 포털 데이터 기준 <Link href="/route" className="underline">길찾기</Link>와 같습니다. 귀환 주문서·택시는 세지 않습니다.</p>
    </div>
  );
}
