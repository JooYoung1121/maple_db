"use client";

// 만료음·10초 전 음성·OS 알림을 한곳에서 낸다.
// 카드 안에 두면 탭을 바꾸거나 패널을 접었을 때(언마운트) 알림이 끊기므로 화면 표시와 분리했다.
import { useEffect, useRef } from "react";
import { playBeep, showSystemNotification } from "@/lib/timerAlert";
import { allMembers, EXP_JOB_SKILLS, timerState, type Expedition, type TimerSection } from "./shared";

const EXPIRE_WINDOW = 60; // 초 — 이보다 오래전에 끝난 타이머는 늦게 열었을 때 다시 울리지 않는다
const fired = new Set<string>();

function once(key: string, run: () => void) {
  if (fired.has(key)) return;
  fired.add(key);
  run();
}

function speak(label: string) {
  try {
    // 라벨의 괄호 설명은 읽지 않는다
    const u = new SpeechSynthesisUtterance(`${label.replace(/\s*\([^)]*\)\s*/g, " ").trim()} 10초 전`);
    u.lang = "ko-KR";
    u.rate = 1.15;
    window.speechSynthesis.speak(u);
  } catch {
    // speech not supported
  }
}

interface Item {
  key: string; // 같은 실행(endAt)·회차당 한 번만 울리기 위한 키
  label: string;
  duration: number;
  remaining: number;
  done: boolean;
  body: string;
}

export default function TimerAlerts({ sections, expedition, now, muted, tts, sysNotify }: {
  sections: TimerSection[];
  expedition: Expedition | null; // 원정대를 쓰지 않는 탭(사냥)은 null
  now: number;
  muted: boolean;
  tts: boolean;
  sysNotify: boolean;
}) {
  const audioCtx = useRef<AudioContext | null>(null);

  useEffect(() => {
    if (!now) return;
    const items: Item[] = [];
    for (const t of sections.flatMap((s) => s.timers)) {
      if (t.endAt === null) continue;
      const st = timerState(t, now);
      const justCycled = st.cycle > 0 && t.duration - st.remaining < 2;
      items.push({
        key: `${t.id}-${t.endAt}-${st.cycle}`, label: t.label, duration: t.duration, remaining: st.remaining,
        done: justCycled || (st.expired && st.overdue < EXPIRE_WINDOW), body: st.repeatOn ? `${t.label} — 다음 주기 시작` : t.label,
      });
      // 반복 경계 직후엔 remaining이 다시 커져 있으므로 아래 10초 전 음성과 겹치지 않는다
    }
    for (const { member: m } of expedition ? allMembers(expedition) : []) {
      const skill = EXP_JOB_SKILLS[m.job];
      const add = (endAt: number | null, kind: string, label: string, duration: number, body: string) => {
        if (endAt === null) return;
        const remaining = (endAt - now) / 1000;
        items.push({ key: `${m.id}-${kind}-${endAt}`, label, duration, remaining, done: remaining <= 0 && remaining > -EXPIRE_WINDOW, body });
      };
      add(m.deathEndAt, "death", `${m.name} 복귀`, 900, `${m.name} 복귀 가능`);
      if (skill) add(m.skillEndAt, "skill", `${m.name} ${skill.label}`, skill.duration, `${m.name} ${skill.label} 쿨타임 완료`);
    }
    for (const it of items) {
      if (it.done) {
        if (!muted) once(`b-${it.key}`, () => {
          playBeep(audioCtx, 1100, 0.25, 0.5);
          setTimeout(() => playBeep(audioCtx, 1400, 0.35, 0.5), 300);
        });
        if (sysNotify) once(`n-${it.key}`, () => showSystemNotification("⏰ 보스 타이머", it.body, it.key));
      } else if (tts && it.duration >= 30 && it.remaining <= 10 && it.remaining > 2) {
        once(`t-${it.key}`, () => speak(it.label));
      }
    }
  }, [sections, expedition, now, muted, tts, sysNotify]);

  return null;
}
