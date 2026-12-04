"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { formatCountdown, formatKstClock, nextDepartures } from "@/lib/shipSchedule";
import { playBeep, requestNotifyPermission, showSystemNotification, useWorkerTick } from "@/lib/timerAlert";

// ─── 정기 노선 (타이머 적용) ───
interface ShipRoute {
  id: string;
  from: string;
  to: string;
  intervalMinutes: number;
  durationMinutes: number;
  cost: string;
  vehicle: string;
  note?: string;
  group: "victoria-orbis" | "orbis-other";
}

// ─── 즉시 이동 수단 ───
interface InstantRoute {
  id: string;
  from: string;
  to: string;
  cost: string;
  vehicle: string;
  note?: string;
}

const SHIP_ROUTES: ShipRoute[] = [
  // 빅토리아 <-> 오르비스
  {
    id: "ellinia-orbis",
    from: "엘리니아",
    to: "오르비스",
    intervalMinutes: 15,
    durationMinutes: 10,
    cost: "5,000 메소 (티켓)",
    vehicle: "배",
    note: "탑승 시작: 출발 10분 전 / 출발 1분 전 마감 / 크림슨 발록 출현 가능",
    group: "victoria-orbis",
  },
  {
    id: "orbis-ellinia",
    from: "오르비스",
    to: "엘리니아",
    intervalMinutes: 15,
    durationMinutes: 10,
    cost: "5,000 메소 (티켓)",
    vehicle: "배",
    note: "탑승 시작: 출발 10분 전 / 출발 1분 전 마감 / 크림슨 발록 출현 가능",
    group: "victoria-orbis",
  },
  // 오르비스 <-> 기타 지역
  {
    id: "orbis-leafre",
    from: "오르비스",
    to: "리프레",
    intervalMinutes: 10,
    durationMinutes: 5,
    cost: "6,000 메소 (티켓)",
    vehicle: "배",
    note: "Lv.15 이상 탑승 가능",
    group: "orbis-other",
  },
  {
    id: "leafre-orbis",
    from: "리프레",
    to: "오르비스",
    intervalMinutes: 10,
    durationMinutes: 5,
    cost: "6,000 메소 (티켓)",
    vehicle: "배",
    group: "orbis-other",
  },
  {
    id: "orbis-ludi",
    from: "오르비스",
    to: "루디브리엄",
    intervalMinutes: 10,
    durationMinutes: 5,
    cost: "6,000 메소 (티켓)",
    vehicle: "장난감 열차",
    group: "orbis-other",
  },
  {
    id: "ludi-orbis",
    from: "루디브리엄",
    to: "오르비스",
    intervalMinutes: 10,
    durationMinutes: 5,
    cost: "6,000 메소 (티켓)",
    vehicle: "장난감 열차",
    group: "orbis-other",
  },
  {
    id: "orbis-ariant",
    from: "오르비스",
    to: "아리안트",
    intervalMinutes: 10,
    durationMinutes: 5,
    cost: "6,000 메소 (티켓)",
    vehicle: "배",
    note: "Lv.10 이상 탑승 가능",
    group: "orbis-other",
  },
  {
    id: "ariant-orbis",
    from: "아리안트",
    to: "오르비스",
    intervalMinutes: 10,
    durationMinutes: 5,
    cost: "6,000 메소 (티켓)",
    vehicle: "배",
    group: "orbis-other",
  },
];

const INSTANT_ROUTES: InstantRoute[] = [
  {
    id: "orbis-mureung",
    from: "오르비스",
    to: "무릉",
    cost: "6,000 메소",
    vehicle: "학 (鶴)",
    note: "NPC에게 말 걸면 탑승, 약 1분 소요",
  },
  {
    id: "mureung-orbis",
    from: "무릉",
    to: "오르비스",
    cost: "6,000 메소",
    vehicle: "학 (鶴)",
    note: "NPC에게 말 걸면 탑승, 약 1분 소요",
  },
  {
    id: "mureung-herbtown",
    from: "무릉",
    to: "백초마을",
    cost: "500 메소",
    vehicle: "학 (鶴)",
  },
  {
    id: "herbtown-mureung",
    from: "백초마을",
    to: "무릉",
    cost: "500 메소",
    vehicle: "학 (鶴)",
  },
  {
    id: "herbtown-aquarium",
    from: "백초마을",
    to: "아쿠아리움",
    cost: "10,000 메소",
    vehicle: "돌고래 택시",
    note: "아쿠아리움 가는 유일한 루트",
  },
  {
    id: "aquarium-herbtown",
    from: "아쿠아리움",
    to: "백초마을",
    cost: "10,000 메소",
    vehicle: "돌고래 택시",
  },
  {
    id: "ariant-magatia",
    from: "아리안트",
    to: "마가티아",
    cost: "1,500 메소",
    vehicle: "낙타 택시",
  },
  {
    id: "magatia-ariant",
    from: "마가티아",
    to: "아리안트",
    cost: "1,500 메소",
    vehicle: "낙타 택시",
  },
];

// ─── 유틸 ───
const ALARM_LEAD_SECONDS = 120; // 출발 2분 전 알림 (탑승 마감은 출발 1분 전)
const OFFSET_KEY = "ship_clock_offset_v1";
const ALARMS_KEY = "ship_alarms_v1";

interface ShipClock {
  now: number;
  ready: boolean;
  offset: number;
  alarms: Set<string>;
  toggleAlarm: (route: ShipRoute) => void;
}

const ShipClockContext = createContext<ShipClock>({ now: 0, ready: false, offset: 0, alarms: new Set(), toggleAlarm: () => {} });

function getStatusColor(secondsLeft: number): { bg: string; text: string; label: string } {
  if (secondsLeft < 120) {
    return { bg: "bg-green-100 dark:bg-green-900/40", text: "text-green-700 dark:text-green-400", label: "곧 출발" };
  }
  if (secondsLeft < 300) {
    return { bg: "bg-yellow-100 dark:bg-yellow-900/40", text: "text-yellow-700 dark:text-yellow-400", label: "대기 중" };
  }
  return { bg: "bg-surface2", text: "text-dim", label: "대기 중" };
}

function useRouteTimer(route: ShipRoute) {
  const { now, ready, offset, alarms, toggleAlarm } = useContext(ShipClockContext);
  const deps = nextDepartures(route.intervalMinutes, now, offset, 3);
  return {
    deps,
    countdown: ready ? formatCountdown(deps[0].secondsLeft) : "--:--",
    status: getStatusColor(deps[0].secondsLeft),
    alarmOn: alarms.has(route.id),
    toggle: () => toggleAlarm(route),
    upcoming: ready ? deps.map((d) => formatKstClock(d.at, offset)).join(" · ") : "",
  };
}

function AlarmButton({ on, onClick, label }: { on: boolean; onClick: () => void; label: string }) {
  return (
    <button
      onClick={onClick}
      aria-pressed={on}
      title={on ? "출발 2분 전 알림 끄기" : "출발 2분 전 알림 켜기"}
      aria-label={`${label} 출발 알림 ${on ? "끄기" : "켜기"}`}
      className={`border-2 px-1.5 py-0.5 text-xs ${on ? "border-maple text-maple" : "border-edge text-dim hover:text-ink"}`}
    >
      {on ? "🔔" : "🔕"}
    </button>
  );
}

// ─── 정기 노선 행 ───
function RouteRow({ route }: { route: ShipRoute }) {
  const { countdown, status, alarmOn, toggle, upcoming } = useRouteTimer(route);

  return (
    <tr className="border-t border-edge/40 hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)] transition-colors">
      <td className="px-4 py-3">
        <div className="font-medium text-sm">{route.from}</div>
      </td>
      <td className="px-2 py-3 text-center text-dim">
        <svg className="w-4 h-4 inline" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 5l7 7m0 0l-7 7m7-7H3" />
        </svg>
      </td>
      <td className="px-4 py-3">
        <div className="font-medium text-sm">{route.to}</div>
      </td>
      <td className="px-4 py-3 text-sm text-dim hidden sm:table-cell">
        {route.vehicle}
      </td>
      <td className="px-4 py-3 text-sm text-dim hidden sm:table-cell">
        매 {route.intervalMinutes}분
      </td>
      <td className="px-4 py-3 text-sm text-dim hidden sm:table-cell">
        약 {route.durationMinutes}분
      </td>
      <td className="px-4 py-3 text-sm text-dim hidden md:table-cell">
        {route.cost}
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-2">
          <span className={`text-xs px-2 py-0.5 rounded font-medium ${status.bg} ${status.text}`}>
            {status.label}
          </span>
          <span className="text-sm font-mono font-bold text-ink min-w-[4rem]">
            {countdown}
          </span>
          <AlarmButton on={alarmOn} onClick={toggle} label={`${route.from}→${route.to}`} />
        </div>
        <div className="text-[11px] text-dim font-mono mt-0.5">{upcoming}</div>
      </td>
    </tr>
  );
}

// ─── 정기 노선 모바일 카드 ───
function RouteCard({ route }: { route: ShipRoute }) {
  const { countdown, status, alarmOn, toggle, upcoming } = useRouteTimer(route);

  return (
    <div className="pixel-panel p-4">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className="font-medium text-sm">{route.from}</span>
          <svg className="w-4 h-4 text-dim" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 5l7 7m0 0l-7 7m7-7H3" />
          </svg>
          <span className="font-medium text-sm">{route.to}</span>
        </div>
        <div className="flex items-center gap-2">
          <span className={`text-xs px-2 py-0.5 rounded font-medium ${status.bg} ${status.text}`}>
            {status.label}
          </span>
          <AlarmButton on={alarmOn} onClick={toggle} label={`${route.from}→${route.to}`} />
        </div>
      </div>
      <div className="flex items-center justify-between">
        <div className="text-xs text-dim">
          {route.vehicle} / 매 {route.intervalMinutes}분 / 약 {route.durationMinutes}분 / {route.cost}
        </div>
        <div className="text-lg font-mono font-bold text-maple">
          {countdown}
        </div>
      </div>
      <div className="text-[11px] text-dim font-mono mt-1">다음 출발 {upcoming}</div>
      {route.note && (
        <p className="text-xs text-maple mt-1.5">{route.note}</p>
      )}
    </div>
  );
}

// ─── 메인 ───
export default function ShipPage() {
  // 서버 렌더와 시각이 어긋나지 않도록 마운트 후에만 시각을 채운다
  const [now, setNow] = useState<number | null>(null);
  const [offset, setOffset] = useState(0);
  const [alarms, setAlarms] = useState<Set<string>>(() => new Set());
  const audioCtxRef = useRef<AudioContext | null>(null);
  const firedRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    try {
      const o = Number(localStorage.getItem(OFFSET_KEY));
      if (Number.isFinite(o)) setOffset(Math.max(-300, Math.min(300, Math.round(o))));
      const a = JSON.parse(localStorage.getItem(ALARMS_KEY) || "[]");
      if (Array.isArray(a)) setAlarms(new Set(a.filter((id) => SHIP_ROUTES.some((r) => r.id === id))));
    } catch {
      // 저장값이 없거나 깨졌으면 기본값
    }
  }, []);

  useEffect(() => {
    setNow(Date.now());
    const interval = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(interval);
  }, []);
  // 알림이 켜져 있으면 숨긴 탭에서도 1초 틱 유지
  useWorkerTick(alarms.size > 0, () => setNow(Date.now()));

  // 출발 2분 전 알림 — 회차당 한 번
  useEffect(() => {
    if (now === null) return;
    for (const route of SHIP_ROUTES) {
      if (!alarms.has(route.id)) continue;
      const [next] = nextDepartures(route.intervalMinutes, now, offset, 1);
      if (next.secondsLeft > ALARM_LEAD_SECONDS || next.secondsLeft <= 0) continue;
      const key = `${route.id}-${next.at}`;
      if (firedRef.current.has(key)) continue;
      firedRef.current.add(key);
      playBeep(audioCtxRef, 880, 0.2, 0.4);
      setTimeout(() => playBeep(audioCtxRef, 1175, 0.3, 0.4), 250);
      showSystemNotification(
        `🚢 ${route.from} → ${route.to}`,
        `${formatKstClock(next.at, offset)} 출발 · ${formatCountdown(next.secondsLeft)} 남음 (탑승 마감 1분 전)`,
        key,
      );
    }
  }, [now, offset, alarms]);

  const toggleAlarm = useCallback((route: ShipRoute) => {
    const turningOn = !alarms.has(route.id);
    if (turningOn) {
      // 클릭(사용자 제스처) 시점에 오디오를 깨우고 OS 알림 권한을 요청한다
      playBeep(audioCtxRef, 660, 0.08, 0.2);
      requestNotifyPermission();
      // 이미 2분 안쪽인 회차는 켜자마자 울리지 않게 표시
      const [dep] = nextDepartures(route.intervalMinutes, Date.now(), offset, 1);
      firedRef.current.add(`${route.id}-${dep.at}`);
    }
    const next = new Set(alarms);
    if (turningOn) next.add(route.id);
    else next.delete(route.id);
    setAlarms(next);
    try { localStorage.setItem(ALARMS_KEY, JSON.stringify([...next])); } catch { /* ignore */ }
  }, [alarms, offset]);

  const changeOffset = (value: number) => {
    const v = Math.max(-300, Math.min(300, Math.round(value) || 0));
    setOffset(v);
    try { localStorage.setItem(OFFSET_KEY, String(v)); } catch { /* ignore */ }
  };

  const victoriaRoutes = useMemo(
    () => SHIP_ROUTES.filter((r) => r.group === "victoria-orbis"),
    []
  );
  const otherRoutes = useMemo(
    () => SHIP_ROUTES.filter((r) => r.group === "orbis-other"),
    []
  );

  return (
    <ShipClockContext.Provider value={{ now: now ?? 0, ready: now !== null, offset, alarms, toggleAlarm }}>
    <div className="max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold mb-1 font-pixel">배 시간표</h1>
      <p className="text-sm text-dim mb-6">
        메이플랜드 배/이동수단 실시간 출발 타이머 · 한국 시간(KST) 기준
      </p>

      {/* 현재 시간 */}
      <div className="pixel-panel p-4 mb-6 text-center">
        <p className="text-xs text-dim mb-0.5">현재 게임 시간 (KST{offset ? `, 보정 ${offset > 0 ? "+" : ""}${offset}초` : ""})</p>
        <p className="text-2xl font-mono font-bold text-ink">{now === null ? "--:--:--" : formatKstClock(now, offset, true)}</p>
        <div className="mt-2 flex flex-wrap items-center justify-center gap-2 text-xs text-dim">
          <span>게임 시계와 다르면 보정</span>
          <button className="border-2 border-edge px-1.5 hover:text-ink" onClick={() => changeOffset(offset - 5)} aria-label="5초 늦추기">−5초</button>
          <input
            type="number"
            value={offset}
            onChange={(e) => changeOffset(Number(e.target.value))}
            className="pixel-input w-16 px-1 text-center text-ink"
            aria-label="게임 시계 보정(초)"
          />
          <button className="border-2 border-edge px-1.5 hover:text-ink" onClick={() => changeOffset(offset + 5)} aria-label="5초 앞당기기">+5초</button>
          {offset !== 0 && (
            <button className="hover:text-ink underline" onClick={() => changeOffset(0)}>초기화</button>
          )}
        </div>
        <p className="text-xs text-dim mt-1">
          🔔를 누르면 출발 2분 전에 알림음과 브라우저 알림이 울립니다(탑승 마감 1분 전).
        </p>
      </div>

      {/* 빅토리아 <-> 오르비스 */}
      <ScheduledRouteGroup title="빅토리아 아일랜드 ↔ 오르비스" routes={victoriaRoutes} />

      {/* 오르비스 <-> 기타 */}
      <ScheduledRouteGroup title="오르비스 ↔ 기타 지역" routes={otherRoutes} />

      {/* 즉시 이동수단 */}
      <div className="mb-6">
        <h2 className="font-bold text-lg mb-3 font-pixel">즉시 이동수단 (대기 없음)</h2>

        {/* Desktop table */}
        <div className="hidden sm:block pixel-panel overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-surface2 text-dim text-xs">
                <th className="text-left px-4 py-2.5 font-medium">출발지</th>
                <th className="px-2 py-2.5" />
                <th className="text-left px-4 py-2.5 font-medium">도착지</th>
                <th className="text-left px-4 py-2.5 font-medium">이동수단</th>
                <th className="text-left px-4 py-2.5 font-medium">비용</th>
                <th className="text-left px-4 py-2.5 font-medium">비고</th>
              </tr>
            </thead>
            <tbody>
              {INSTANT_ROUTES.map((route) => (
                <tr key={route.id} className="border-t border-edge/40 hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)] transition-colors">
                  <td className="px-4 py-3 font-medium text-sm">{route.from}</td>
                  <td className="px-2 py-3 text-center text-dim">
                    <svg className="w-4 h-4 inline" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 5l7 7m0 0l-7 7m7-7H3" />
                    </svg>
                  </td>
                  <td className="px-4 py-3 font-medium text-sm">{route.to}</td>
                  <td className="px-4 py-3 text-sm text-dim">{route.vehicle}</td>
                  <td className="px-4 py-3 text-sm text-dim">{route.cost}</td>
                  <td className="px-4 py-3 text-sm text-dim">{route.note || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Mobile cards */}
        <div className="sm:hidden space-y-2">
          {INSTANT_ROUTES.map((route) => (
            <div key={route.id} className="pixel-panel p-4">
              <div className="flex items-center gap-2 mb-1.5">
                <span className="font-medium text-sm">{route.from}</span>
                <svg className="w-4 h-4 text-dim" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 5l7 7m0 0l-7 7m7-7H3" />
                </svg>
                <span className="font-medium text-sm">{route.to}</span>
                <span className="ml-auto text-xs px-2 py-0.5 rounded font-medium bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-400">
                  즉시
                </span>
              </div>
              <div className="text-xs text-dim">
                {route.vehicle} / {route.cost}
              </div>
              {route.note && (
                <p className="text-xs text-maple mt-1">{route.note}</p>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* 아쿠아리움 가는 법 안내 */}
      <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-xl p-5 mb-6">
        <h3 className="font-bold text-blue-800 dark:text-blue-300 mb-2">아쿠아리움 가는 방법</h3>
        <p className="text-sm text-blue-700 dark:text-blue-400 mb-2">
          오르비스에서 아쿠아리움으로 가는 직행 배편은 없습니다. 다음 경로를 이용하세요:
        </p>
        <div className="flex flex-wrap items-center gap-1.5 text-sm font-medium text-blue-800 dark:text-blue-300">
          <span className="bg-blue-100 dark:bg-blue-800/50 px-2 py-0.5 rounded">오르비스</span>
          <span className="text-blue-400">→ 학 6,000메소 →</span>
          <span className="bg-blue-100 dark:bg-blue-800/50 px-2 py-0.5 rounded">무릉</span>
          <span className="text-blue-400">→ 학 500메소 →</span>
          <span className="bg-blue-100 dark:bg-blue-800/50 px-2 py-0.5 rounded">백초마을</span>
          <span className="text-blue-400">→ 돌고래 10,000메소 →</span>
          <span className="bg-blue-100 dark:bg-blue-800/50 px-2 py-0.5 rounded">아쿠아리움</span>
        </div>
        <p className="text-xs text-blue-600 dark:text-blue-500 mt-2">총 비용: 16,500 메소 / 모두 즉시 이동 (대기 없음)</p>
      </div>

      {/* 참고사항 */}
      <div className="pixel-panel p-5">
        <h2 className="font-bold mb-3 font-pixel">참고사항</h2>
        <ul className="space-y-1.5">
          <li className="text-sm text-dim flex gap-2">
            <span className="text-maple flex-shrink-0">-</span>
            엘리니아↔오르비스 배 탑승 중 <strong className="text-red-500">크림슨 발록</strong>이 출현할 수 있습니다 (출발 후 약 1분 뒤, 미출현 시 해당 회차 없음).
          </li>
          <li className="text-sm text-dim flex gap-2">
            <span className="text-maple flex-shrink-0">-</span>
            정기 노선은 출발 시간 전에 탑승장에 도착해야 합니다. 출발 후에는 탑승 불가합니다.
          </li>
          <li className="text-sm text-dim flex gap-2">
            <span className="text-maple flex-shrink-0">-</span>
            티켓은 각 탑승장 근처 NPC에서 구매할 수 있습니다.
          </li>
          <li className="text-sm text-dim flex gap-2">
            <span className="text-maple flex-shrink-0">-</span>
            비용은 메이플랜드 기준이며, 실제 게임 내 가격과 다를 수 있습니다.
          </li>
          <li className="text-sm text-dim flex gap-2">
            <span className="text-maple flex-shrink-0">-</span>
            <span className="inline-flex items-center gap-1">
              <span className="w-2 h-2 rounded-full bg-green-500 inline-block" /> 곧 출발 (2분 이내)
              <span className="w-2 h-2 rounded-full bg-yellow-500 inline-block ml-2" /> 대기 중 (2~5분)
              <span className="w-2 h-2 rounded-full bg-dim inline-block ml-2" /> 대기 중 (5분+)
              <span className="w-2 h-2 rounded-full bg-blue-500 inline-block ml-2" /> 즉시 이동
            </span>
          </li>
        </ul>
      </div>
    </div>
    </ShipClockContext.Provider>
  );
}

// ─── 정기 노선 그룹 ───
function ScheduledRouteGroup({ title, routes }: { title: string; routes: ShipRoute[] }) {
  return (
    <div className="mb-6">
      <h2 className="font-bold text-lg mb-3 font-pixel">{title}</h2>

      {/* Desktop table */}
      <div className="hidden sm:block pixel-panel overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-surface2 text-dim text-xs">
              <th className="text-left px-4 py-2.5 font-medium">출발지</th>
              <th className="px-2 py-2.5" />
              <th className="text-left px-4 py-2.5 font-medium">도착지</th>
              <th className="text-left px-4 py-2.5 font-medium hidden sm:table-cell">이동수단</th>
              <th className="text-left px-4 py-2.5 font-medium hidden sm:table-cell">간격</th>
              <th className="text-left px-4 py-2.5 font-medium hidden sm:table-cell">소요</th>
              <th className="text-left px-4 py-2.5 font-medium hidden md:table-cell">비용</th>
              <th className="text-left px-4 py-2.5 font-medium">다음 출발</th>
            </tr>
          </thead>
          <tbody>
            {routes.map((route) => (
              <RouteRow key={route.id} route={route} />
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile cards */}
      <div className="sm:hidden space-y-2">
        {routes.map((route) => (
          <RouteCard key={route.id} route={route} />
        ))}
      </div>
    </div>
  );
}
