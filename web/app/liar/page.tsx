"use client";

/* 라이어게임 — 방 코드로 모여 각자 기기에서 진행한다.
 * 역할·제시어 판정은 전부 서버(api/routes/liar.py)가 하고, 화면은 내 카드만 받는다.
 * 1.5초마다 폴링하며, 바뀐 게 없으면 접속 표시만 갱신된다. */
import PageGuide from "@/components/PageGuide";
import { PAGE_GUIDES } from "@/lib/pageGuides";
import { useCallback, useEffect, useRef, useState } from "react";

const API = `${process.env.NEXT_PUBLIC_API_URL || ""}/api/liar`;
const RANDOM = "랜덤";

type Hint = { id: string; lap: number; text: string; skipped: boolean };
type Result = {
  winner: "liar" | "citizen" | null; reason: string; liar: string; word: string; fake: string | null; guess: string | null;
};
type Round = {
  no: number; mode: Mode; category: string; order: string[]; turn: number; lap: number; hints: Hint[];
  names: Record<string, string>; card: { role: "liar" | "citizen" | "unknown"; word: string | null } | null;
  my_vote: string | null; suspect: string | null; votes?: Record<string, string>; result: Result | null;
};
type Mode = "normal" | "fool";
type Room = {
  code: string; version: number; phase: "lobby" | "talk" | "vote" | "guess" | "result"; me: string; host: string;
  category: string; mode: Mode; min_players: number;
  recruit: "off" | "ready" | "sent"; players: { id: string; name: string; playing: boolean; voted: boolean }[]; round: Round | null;
};
type Reply = { changed: boolean; room?: Room; online: string[]; host_away: boolean };

class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

async function call(path: string, body?: unknown): Promise<Reply> {
  const res = await fetch(`${API}${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store", credentials: "include",
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(typeof data?.detail === "string" ? data.detail : "연결이 불안정합니다. 잠시 후 다시 시도해 주세요.", res.status);
  return data;
}

type Me = { name: string } | null;

/** 로그인한 계정의 표시 이름. 로그인하지 않았으면 null. */
async function fetchMe(): Promise<Me> {
  const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL || ""}/api/auth/me`, { cache: "no-store", credentials: "include" });
  if (!res.ok) throw new Error("auth");
  const { user } = await res.json();
  return user ? { name: String(user.display_name || "").trim().slice(0, 12) } : null;
}

const REASON: Record<string, string> = {
  tie: "표가 갈려 라이어를 지목하지 못했습니다.",
  wrong: "엉뚱한 사람을 지목했습니다.",
  caught: "라이어를 찾아냈습니다.",
  guessed: "라이어가 들켰지만 제시어를 맞혔습니다.",
  missed: "라이어를 찾아냈고, 라이어는 제시어를 맞히지 못했습니다.",
  liar_left: "라이어가 방을 나가 이번 판은 무효입니다.",
  short: "사람이 모자라 이번 판은 무효입니다.",
};

export default function LiarPage() {
  const [ready, setReady] = useState(false);
  const [me, setMe] = useState<Me>(null);
  const [session, setSession] = useState<string | null>(null); // 들어가 있는 방 코드
  const [room, setRoom] = useState<Room | null>(null);
  const [online, setOnline] = useState<string[]>([]);
  const [hostAway, setHostAway] = useState(false);
  const [error, setError] = useState("");
  const [offline, setOffline] = useState(false);
  const [name, setName] = useState("");
  const [codeInput, setCodeInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);
  const version = useRef(0);
  const lock = useRef(false);

  const apply = useCallback((reply: Reply) => {
    setOnline(reply.online); setHostAway(reply.host_away); setOffline(false);
    // 조작 응답보다 늦게 도착한 폴링 응답이 화면을 되돌리지 않게 한다
    if (reply.room && reply.room.version >= version.current) { version.current = reply.room.version; setRoom(reply.room); }
  }, []);

  const exit = useCallback((message = "") => {
    setSession(null); setRoom(null); version.current = 0; setError(message);
    window.history.replaceState(null, "", "/liar");
  }, []);

  const load = useCallback(async () => {
    setReady(false); setError("");
    const code = (new URLSearchParams(window.location.search).get("room") || "").toUpperCase().slice(0, 6);
    setCodeInput(code);
    try {
      const user = await fetchMe();
      setMe(user); setName(user?.name || "");
      if (user && code.length === 6) {
        // 이미 참가 중인 방이면 있던 자리로 바로 돌아간다. 아니면 입장 화면을 보여 준다.
        try { apply(await call(`/rooms/${code}`)); setSession(code); }
        catch (e) {
          if (!(e instanceof ApiError)) throw e;
          if (e.status !== 403) setError(e.message);
        }
      }
      setLoadFailed(false);
    } catch { setLoadFailed(true); }
    setReady(true);
  }, [apply]);
  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (!session) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      try {
        const reply = await call(`/rooms/${session}?since=${version.current}`);
        if (!stopped) apply(reply);
      } catch (e) {
        if (stopped) return;
        if (e instanceof ApiError && e.status === 401) { setMe(null); exit(); return; }
        if (e instanceof ApiError && (e.status === 404 || e.status === 403)) {
          exit(e.status === 404 ? "방이 끝났거나 없는 방입니다." : "방에서 나왔습니다. 다시 하려면 입장해 주세요.");
          return;
        }
        setOffline(true);
      }
      if (!stopped) timer = setTimeout(tick, 1500);
    };
    tick();
    return () => { stopped = true; clearTimeout(timer); };
  }, [session, apply, exit]);

  const run = async (job: () => Promise<void>) => {
    if (lock.current) return;
    lock.current = true; setBusy(true); setError("");
    try { await job(); } catch (e) { setError(e instanceof Error && e instanceof ApiError ? e.message : "연결이 불안정합니다. 잠시 후 다시 시도해 주세요."); }
    finally { lock.current = false; setBusy(false); }
  };

  const enter = (code: string) => run(async () => {
    const reply = await call(code ? `/rooms/${code}/join` : "/rooms", { name });
    const joined = reply.room!.code;
    version.current = 0; apply(reply); setSession(joined); setCodeInput(joined);
    window.history.replaceState(null, "", `/liar?room=${joined}`);
  });
  const act = (type: string, value = "") => run(async () => {
    if (!session) return;
    apply(await call(`/rooms/${session}/action`, { type, value }));
  });
  const recruit = () => run(async () => {
    if (session) apply(await call(`/rooms/${session}/recruit`, {}));
  });
  const leave = () => {
    if (!window.confirm("방에서 나갈까요?")) return;
    run(async () => {
      if (session) await call(`/rooms/${session}/action`, { type: "leave" });
      exit();
    });
  };

  return <div className="mx-auto max-w-3xl space-y-4">
    <header>
      <div className="flex flex-wrap items-center gap-2"><h1 className="font-pixel text-2xl">🤥 라이어게임</h1><PageGuide guide={PAGE_GUIDES["/liar"]} /></div>
      <p className="mt-1 text-sm text-dim">제시어를 모르는 한 명을 찾아내세요. 3명부터 20명까지, 각자 휴대폰이나 PC로 합니다.</p>
    </header>
    {error && <p role="alert" className="pixel-card border-red-500 p-3 text-sm">{error}</p>}
    {offline && <p role="status" className="pixel-card p-3 text-sm text-dim">연결이 끊겨 다시 접속하는 중입니다…</p>}
    {!ready || (session && !room) ? <div className="pixel-panel p-12 text-center text-dim">불러오는 중…</div>
      : room ? <GameRoom room={room} online={online} hostAway={hostAway} busy={busy} act={act} recruit={recruit} leave={leave} />
      : loadFailed ? <div className="pixel-panel space-y-4 p-8 text-center">
        <p className="text-sm">연결이 불안정해 불러오지 못했습니다.</p>
        <button type="button" onClick={load} className="pixel-btn min-h-11 px-5">다시 시도</button>
      </div>
      : !me ? <LoginNotice code={codeInput} />
      : <Entrance name={name} setName={setName} code={codeInput} setCode={setCodeInput} busy={busy} enter={enter} />}
  </div>;
}

function LoginNotice({ code }: { code: string }) {
  const next = code ? `/liar?room=${code}` : "/liar";
  return <div className="pixel-panel space-y-4 p-8 text-center">
    <p className="font-semibold">로그인하면 참가할 수 있습니다</p>
    <p className="text-sm text-dim">{code ? "로그인을 마치면 초대받은 방의 입장 화면으로 돌아옵니다." : "닉네임은 계정에 등록된 이름으로 채워지고, 입장 전에 바꿀 수 있습니다."}</p>
    <a href={`/api/auth/discord/login?next=${encodeURIComponent(next)}`} className="pixel-btn inline-flex min-h-11 items-center px-5">디스코드 로그인</a>
  </div>;
}

function Entrance({ name, setName, code, setCode, busy, enter }: {
  name: string; setName: (v: string) => void; code: string; setCode: (v: string) => void; busy: boolean; enter: (code: string) => void;
}) {
  const named = !!name.trim();
  const canJoin = named && code.length === 6 && !busy;
  return <div className="pixel-panel space-y-5 p-4 sm:p-6">
    <label className="block text-sm font-semibold">닉네임
      <input value={name} onChange={e => setName(e.target.value)} maxLength={12} placeholder="방에서 쓸 이름" autoComplete="off"
        onKeyDown={e => { if (e.key === "Enter" && !e.nativeEvent.isComposing && canJoin) enter(code); }}
        className="pixel-input mt-2 block min-h-11 w-full px-3 text-base" />
      <span className="mt-1 block text-xs font-normal text-dim">계정 이름으로 채워 두었습니다. 이 방에서만 쓸 이름으로 바꿔도 됩니다.</span>
    </label>
    <div className="grid gap-4 sm:grid-cols-2">
      <div className="pixel-card space-y-3 p-4">
        <h2 className="font-semibold">받은 코드로 입장</h2>
        <input aria-label="방 코드" value={code} maxLength={6} placeholder="6자리 코드" autoCapitalize="characters" autoComplete="off"
          onChange={e => setCode(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""))}
          onKeyDown={e => { if (e.key === "Enter" && !e.nativeEvent.isComposing && canJoin) enter(code); }}
          className="pixel-input block min-h-11 w-full px-3 text-center font-pixel text-lg tracking-widest" />
        <button type="button" disabled={!canJoin} onClick={() => enter(code)} className="pixel-btn min-h-11 w-full px-4 disabled:opacity-50">입장하기</button>
      </div>
      <div className="pixel-card flex flex-col gap-3 p-4">
        <h2 className="font-semibold">새 방 만들기</h2>
        <p className="flex-1 text-sm text-dim">방을 만든 사람이 방장이 됩니다. 링크를 톡방에 붙여 넣어 초대하세요.</p>
        <button type="button" disabled={!named || busy} onClick={() => enter("")} className="pixel-btn min-h-11 w-full px-4 disabled:opacity-50">방 만들기</button>
      </div>
    </div>
    {!named && <p className="text-sm text-dim">닉네임을 먼저 입력해 주세요.</p>}
  </div>;
}

type Act = (type: string, value?: string) => void;

function GameRoom({ room, online, hostAway, busy, act, recruit, leave }: {
  room: Room; online: string[]; hostAway: boolean; busy: boolean; act: Act; recruit: () => void; leave: () => void;
}) {
  const isHost = room.me === room.host;
  const round = room.round;
  return <>
    <div className="flex flex-wrap items-center gap-2">
      <span className="pixel-card px-3 py-2 font-pixel tracking-widest">{room.code}</span>
      <InviteButton code={room.code} />
      {isHost && room.recruit === "ready" && <button type="button" onClick={recruit} disabled={busy} className="pixel-btn min-h-11 px-3 text-sm disabled:opacity-50">디스코드에 모집 알리기</button>}
      {room.recruit === "sent" && <span className="px-1 text-sm text-dim">디스코드에 알렸습니다</span>}
      <button type="button" onClick={leave} disabled={busy} className="ml-auto min-h-11 px-3 text-sm text-dim underline">나가기</button>
    </div>
    {hostAway && !isHost && <div className="pixel-card flex flex-wrap items-center gap-3 p-3 text-sm">
      <span className="flex-1">방장이 자리를 비웠습니다.</span>
      <button type="button" disabled={busy} onClick={() => act("claim_host")} className="pixel-btn min-h-11 px-3">방장 이어받기</button>
    </div>}
    {round && room.phase !== "lobby" && round.card && room.phase !== "result" && <WordCard key={round.no} round={round} />}
    {round && room.phase !== "lobby" && !round.card && room.phase !== "result" &&
      <p className="pixel-card p-3 text-sm">지금은 구경 중입니다. 다음 판부터 함께합니다.</p>}
    {room.phase === "lobby" && <Lobby room={room} isHost={isHost} busy={busy} act={act} />}
    {round && room.phase === "talk" && <Talk key={`${round.no}-${round.lap}-${round.turn}`} room={room} round={round} isHost={isHost} busy={busy} act={act} />}
    {round && room.phase === "vote" && <Vote room={room} round={round} isHost={isHost} busy={busy} act={act} />}
    {round && room.phase === "guess" && <Guess room={room} round={round} isHost={isHost} busy={busy} act={act} />}
    {round?.result && room.phase === "result" && <ResultPanel room={room} round={round} result={round.result} isHost={isHost} busy={busy} act={act} />}
    {round && room.phase !== "lobby" && round.hints.length > 0 && <Hints round={round} />}
    <section className="pixel-panel p-4">
      <h2 className="mb-3 font-semibold">참가자 {room.players.length}명</h2>
      <ul className="grid gap-2 sm:grid-cols-2">
        {room.players.map(p => <li key={p.id} className="pixel-card flex min-h-11 items-center gap-2 px-3 text-sm">
          <span className={`inline-block size-2 shrink-0 ${online.includes(p.id) ? "bg-slime" : "bg-edge"}`} aria-hidden />
          <span className="min-w-0 truncate">{p.name}{p.id === room.me && " (나)"}</span>
          {p.id === room.host && <span className="shrink-0 text-xs text-maple">방장</span>}
          {!online.includes(p.id) && <span className="shrink-0 text-xs text-dim">자리 비움</span>}
          {isHost && p.id !== room.me && <button type="button" disabled={busy} aria-label={`${p.name} 내보내기`}
            onClick={() => { if (window.confirm(`${p.name} 님을 내보낼까요?`)) act("kick", p.id); }}
            className="ml-auto min-h-11 shrink-0 px-2 text-xs text-dim underline">내보내기</button>}
        </li>)}
      </ul>
    </section>
  </>;
}

function InviteButton({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);
  const [manual, setManual] = useState("");
  const copy = async () => {
    const url = `${window.location.origin}/liar?room=${code}`;
    try {
      await navigator.clipboard.writeText(`🤥 라이어게임 같이 해요! 방 코드 ${code}\n${url}`);
      setCopied(true); setTimeout(() => setCopied(false), 2000);
    } catch { setManual(url); }
  };
  return <>
    <button type="button" onClick={copy} className="pixel-btn min-h-11 px-3 text-sm">{copied ? "복사했습니다" : "초대 링크 복사"}</button>
    {manual && <input readOnly aria-label="초대 링크" value={manual} onFocus={e => e.target.select()} className="pixel-input min-h-11 w-full px-3 text-sm" />}
  </>;
}

function Lobby({ room, isHost, busy, act }: { room: Room; isHost: boolean; busy: boolean; act: Act }) {
  const [categories, setCategories] = useState<string[]>([]);
  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API}/categories`, { signal: controller.signal }).then(r => r.json()).then(d => setCategories(d.categories ?? [])).catch(() => { /* 랜덤으로는 시작할 수 있다 */ });
    return () => controller.abort();
  }, []);
  const short = room.min_players - room.players.length;
  if (!isHost) return <section className="pixel-panel space-y-2 p-5 text-center">
    <p className="font-pixel text-lg">방장이 시작하기를 기다리는 중</p>
    <p className="text-sm text-dim">카테고리 <b className="text-ink">{room.category === RANDOM ? "전체 랜덤" : room.category}</b> · {room.mode === "fool" ? "바보모드" : "일반 모드"}</p>
  </section>;
  return <section className="pixel-panel space-y-5 p-4 sm:p-6">
    <div>
      <h2 className="mb-3 font-semibold">🎲 카테고리를 정하세요</h2>
      <div className="flex flex-wrap gap-2">
        {[RANDOM, ...categories].map(c => <button key={c} type="button" disabled={busy} aria-pressed={room.category === c} onClick={() => act("category", c)}
          className={`min-h-11 border-2 px-3 text-sm ${room.category === c ? "border-maple bg-surface2 font-semibold text-maple" : "border-edge"}`}>{c === RANDOM ? "전체 랜덤" : c}</button>)}
      </div>
    </div>
    <div>
      <h2 className="mb-3 font-semibold">모드</h2>
      <div className="grid gap-2 sm:grid-cols-2">
        {([["normal", "일반", "라이어는 자기가 라이어인 걸 알고, 카테고리만 봅니다."], ["fool", "바보", "라이어는 다른 단어를 받고, 자기가 라이어인 줄 모릅니다."]] as const).map(([id, label, text]) =>
          <button key={id} type="button" disabled={busy} aria-pressed={room.mode === id} onClick={() => act("mode", id)}
            className={`border-2 p-3 text-left ${room.mode === id ? "border-maple bg-surface2" : "border-edge"}`}>
            <strong className={room.mode === id ? "text-maple" : ""}>{label}</strong><span className="mt-1 block text-sm text-dim">{text}</span>
          </button>)}
      </div>
    </div>
    <button type="button" disabled={busy || short > 0} onClick={() => act("start")} className="pixel-btn min-h-12 w-full px-4 disabled:opacity-50">
      {short > 0 ? `${short}명 더 모이면 시작할 수 있습니다` : `${room.players.length}명으로 시작`}
    </button>
  </section>;
}

function WordCard({ round }: { round: Round }) {
  const [open, setOpen] = useState(false);
  const card = round.card!;
  return <button type="button" aria-expanded={open} onClick={() => setOpen(v => !v)} className="pixel-panel block w-full p-5 text-center">
    <span className="block text-sm text-dim">{round.no}번째 판 · {round.category}{round.mode === "fool" && " · 바보모드"}</span>
    {!open ? <span className="mt-2 block font-pixel text-xl">눌러서 내 카드 보기</span>
      : card.role === "liar" ? <><span className="mt-2 block font-pixel text-2xl text-maple">당신은 라이어입니다</span><span className="mt-2 block text-sm">제시어를 아는 척하며 들키지 마세요.</span></>
      : <><span className="mt-2 block break-keep font-pixel text-2xl text-maple">{card.word}</span>
        <span className="mt-2 block text-sm">{card.role === "unknown" ? "누군가는 다른 단어를 받았습니다. 그게 나일 수도 있습니다." : "너무 쉽게 설명하면 라이어가 눈치챕니다."}</span></>}
    {open && <span className="mt-3 block text-xs text-dim">다시 누르면 가려집니다</span>}
  </button>;
}

type PhaseProps = { room: Room; round: Round; isHost: boolean; busy: boolean; act: Act };

function Talk({ room, round, isHost, busy, act }: PhaseProps) {
  const [text, setText] = useState("");
  const speaker = round.order[round.turn];
  const done = !speaker;
  const mine = speaker === room.me;
  const send = () => act("hint", text.trim());
  return <section className="pixel-panel space-y-4 p-4 sm:p-6">
    <h2 className="font-pixel text-lg" aria-live="polite">{done ? `${round.lap}바퀴 설명이 끝났습니다` : mine ? "내 차례입니다" : `${round.names[speaker]} 님 차례`}</h2>
    <ol className="flex flex-wrap gap-2 text-sm">
      {round.order.map((id, i) => <li key={id} className={`border-2 px-2 py-1 ${i === round.turn ? "border-maple font-semibold text-maple" : "border-edge"} ${i < round.turn ? "text-dim line-through" : ""}`}>{i + 1}. {round.names[id]}</li>)}
    </ol>
    {mine && <div className="space-y-2">
      <label className="block text-sm">제시어를 한 줄로 설명해 주세요.
        <input value={text} maxLength={60} autoComplete="off" onChange={e => setText(e.target.value)}
          onKeyDown={e => { if (e.key === "Enter" && !e.nativeEvent.isComposing && text.trim() && !busy) send(); }}
          className="pixel-input mt-2 block min-h-11 w-full px-3 text-base" />
      </label>
      <div className="flex flex-wrap gap-2">
        <button type="button" disabled={busy || !text.trim()} onClick={send} className="pixel-btn min-h-11 flex-1 px-4 disabled:opacity-50">설명 보내기</button>
        <button type="button" disabled={busy || !!text.trim()} onClick={() => act("hint")} className="min-h-11 border-2 border-edge px-4 text-sm disabled:opacity-50">말로 했어요</button>
      </div>
    </div>}
    {isHost ? <div className="flex flex-wrap gap-2 border-t-2 border-edge pt-4">
      {done ? <button type="button" disabled={busy} onClick={() => act("lap")} className="min-h-11 border-2 border-edge px-4 text-sm">한 바퀴 더</button>
        : !mine && <button type="button" disabled={busy} onClick={() => act("skip", speaker)} className="min-h-11 border-2 border-edge px-4 text-sm">이 차례 넘기기</button>}
      <button type="button" disabled={busy} onClick={() => { if (done || window.confirm("아직 설명하지 않은 사람이 있습니다. 투표를 시작할까요?")) act("open_vote"); }}
        className={`min-h-11 px-4 text-sm ${done ? "pixel-btn" : "border-2 border-edge"}`}>투표 시작</button>
    </div> : done && <p className="text-sm text-dim">방장이 한 바퀴 더 할지, 투표할지 정합니다.</p>}
  </section>;
}

function Hints({ round }: { round: Round }) {
  return <section className="pixel-panel p-4">
    <h2 className="mb-3 font-semibold">지금까지 나온 설명</h2>
    <ul className="space-y-2 text-sm">
      {round.hints.map((h, i) => <li key={i} className="flex gap-3 border-b border-edge pb-2 last:border-0">
        <span className="w-24 shrink-0 truncate font-semibold">{round.names[h.id]}</span>
        <span className={`min-w-0 [overflow-wrap:anywhere] ${h.text ? "" : "text-dim"}`}>{h.text || (h.skipped ? "차례를 넘겼습니다" : "말로 설명했습니다")}</span>
        {round.lap > 1 && <span className="ml-auto shrink-0 text-xs text-dim">{h.lap}바퀴</span>}
      </li>)}
    </ul>
  </section>;
}

function Vote({ room, round, isHost, busy, act }: PhaseProps) {
  const playing = round.order.includes(room.me);
  const voted = room.players.filter(p => p.playing && p.voted).length;
  return <section className="pixel-panel space-y-4 p-4 sm:p-6">
    <div><h2 className="font-pixel text-lg">누가 라이어일까요?</h2>
      <p className="mt-1 text-sm text-dim" aria-live="polite">{round.order.length}명 중 {voted}명 투표 · 모두 투표하면 바로 공개됩니다.{round.my_vote && " 그 전까지는 바꿀 수 있습니다."}</p></div>
    {playing && <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
      {round.order.filter(id => id !== room.me).map(id => <button key={id} type="button" disabled={busy} aria-pressed={round.my_vote === id} onClick={() => act("vote", id)}
        className={`min-h-12 truncate border-2 px-3 text-sm ${round.my_vote === id ? "border-maple bg-surface2 font-semibold text-maple" : "border-edge"}`}>{round.names[id]}</button>)}
    </div>}
    {isHost && voted > 0 && <button type="button" disabled={busy} onClick={() => { if (window.confirm("투표하지 않은 사람을 빼고 결과를 볼까요?")) act("close_vote"); }}
      className="min-h-11 border-2 border-edge px-4 text-sm">지금 투표 마감</button>}
  </section>;
}

function Guess({ room, round, isHost, busy, act }: PhaseProps) {
  const [text, setText] = useState("");
  const mine = round.card?.role === "liar";
  const suspect = round.suspect ? round.names[round.suspect] : "";
  const send = () => act("guess", text.trim());
  return <section className="pixel-panel space-y-4 p-4 text-center sm:p-6">
    <h2 className="font-pixel text-lg">{mine ? "들켰습니다!" : `${suspect} 님이 라이어였습니다!`}</h2>
    {mine ? <div className="space-y-3">
      <label className="block text-sm">제시어를 맞히면 역전승입니다. 기회는 한 번입니다.
        <input value={text} maxLength={60} autoComplete="off" onChange={e => setText(e.target.value)}
          onKeyDown={e => { if (e.key === "Enter" && !e.nativeEvent.isComposing && text.trim() && !busy) send(); }}
          className="pixel-input mt-2 block min-h-11 w-full px-3 text-center text-base" />
      </label>
      <button type="button" disabled={busy || !text.trim()} onClick={send} className="pixel-btn min-h-11 w-full px-4 disabled:opacity-50">정답 말하기</button>
    </div> : <p className="text-sm text-dim">라이어가 제시어를 맞히면 역전승입니다. 답을 기다리는 중입니다.</p>}
    {isHost && !mine && <button type="button" disabled={busy} onClick={() => { if (window.confirm("라이어가 답하지 못한 것으로 하고 끝낼까요?")) act("close_guess"); }}
      className="min-h-11 border-2 border-edge px-4 text-sm">기다리지 않고 끝내기</button>}
  </section>;
}

function ResultPanel({ room, round, result, isHost, busy, act }: PhaseProps & { result: Result }) {
  const iAmLiar = room.me === result.liar;
  const count: Record<string, string[]> = {};
  Object.entries(round.votes ?? {}).forEach(([from, to]) => { (count[to] ??= []).push(round.names[from]); });
  const votes = Object.entries(count).sort((a, b) => b[1].length - a[1].length);
  return <section className="pixel-panel space-y-4 p-4 sm:p-6">
    <div className="text-center">
      <h2 className="font-pixel text-2xl text-maple">{result.winner === "liar" ? "라이어 승리" : result.winner === "citizen" ? "시민 승리" : "무효"}</h2>
      <p className="mt-2 text-sm">{REASON[result.reason]}</p>
      {iAmLiar && round.mode === "fool" && <p className="mt-2 text-sm font-semibold">사실은 당신이 라이어였습니다!</p>}
    </div>
    <dl className="grid gap-2 text-center sm:grid-cols-2">
      <div className="pixel-card p-3"><dt className="text-xs text-dim">라이어</dt><dd className="mt-1 font-semibold">{round.names[result.liar]}</dd>
        {result.fake && <dd className="mt-1 text-sm text-dim">받은 단어: {result.fake}</dd>}{result.guess && <dd className="mt-1 text-sm text-dim">말한 정답: {result.guess}</dd>}</div>
      <div className="pixel-card p-3"><dt className="text-xs text-dim">제시어 ({round.category})</dt><dd className="mt-1 font-semibold">{result.word}</dd></div>
    </dl>
    {votes.length > 0 && <ul className="space-y-1 text-sm">{votes.map(([to, from]) => <li key={to}><b>{round.names[to]}</b> {from.length}표 <span className="text-dim">({from.join(", ")})</span></li>)}</ul>}
    {isHost ? <div className="flex flex-wrap gap-2">
      <button type="button" disabled={busy || room.players.length < room.min_players} onClick={() => act("start")} className="pixel-btn min-h-11 flex-1 px-4 disabled:opacity-50">한 판 더</button>
      <button type="button" disabled={busy} onClick={() => act("lobby")} className="min-h-11 border-2 border-edge px-4 text-sm">카테고리 바꾸기</button>
    </div> : <p className="text-center text-sm text-dim">방장이 다음 판을 준비합니다.</p>}
  </section>;
}
