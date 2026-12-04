"use client";

// 타이머 공통 알림 유틸 — 함정·보스·배 시간표가 함께 쓴다.
import { useEffect, useRef, type MutableRefObject } from "react";

/** 사각파 비프 1회. AudioContext는 ref에 한 번만 만들고 재사용한다. */
export function playBeep(
  audioCtxRef: MutableRefObject<AudioContext | null>,
  frequency: number,
  duration: number,
  volume: number,
) {
  try {
    if (!audioCtxRef.current) audioCtxRef.current = new AudioContext();
    const ctx = audioCtxRef.current;
    if (ctx.state === "suspended") ctx.resume();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "square";
    osc.frequency.value = frequency;
    gain.gain.value = volume;
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + duration);
  } catch {
    // audio not supported
  }
}

/** 브라우저(OS) 알림 권한 요청. 결과가 granted면 true. */
export async function requestNotifyPermission(): Promise<boolean> {
  try {
    if (typeof Notification === "undefined") return false;
    if (Notification.permission === "granted") return true;
    if (Notification.permission === "denied") return false;
    return (await Notification.requestPermission()) === "granted";
  } catch {
    return false;
  }
}

/** 권한이 있으면 OS 알림 1회(8초 후 자동 닫힘). 같은 tag는 브라우저가 하나로 합친다. */
export function showSystemNotification(title: string, body: string, tag: string) {
  try {
    if (typeof Notification === "undefined" || Notification.permission !== "granted") return;
    const n = new Notification(title, { body, tag });
    setTimeout(() => {
      try { n.close(); } catch { /* ignore */ }
    }, 8000);
  } catch {
    // notification not supported
  }
}

/**
 * 백그라운드 틱 보강 — 숨긴 탭에선 window 타이머가 최대 1분까지 지연(크롬 intensive throttling)되므로
 * 스로틀이 없는 워커 타이머로 주기 틱을 유지한다. active일 때만 워커를 띄운다.
 */
export function useWorkerTick(active: boolean, onTick: () => void, intervalMs = 1000) {
  const cb = useRef(onTick);
  cb.current = onTick;
  useEffect(() => {
    if (!active) return;
    let worker: Worker | null = null;
    let url = "";
    try {
      const blob = new Blob([`setInterval(function(){postMessage(0)},${Math.max(50, intervalMs)})`], { type: "text/javascript" });
      url = URL.createObjectURL(blob);
      worker = new Worker(url);
      worker.onmessage = () => cb.current();
    } catch {
      // 워커 생성 실패(CSP 등) 시 페이지 자체 틱만 사용
    }
    return () => {
      worker?.terminate();
      if (url) URL.revokeObjectURL(url);
    };
  }, [active, intervalMs]);
}

/** 타이머가 도는 동안 화면 꺼짐 방지(Screen Wake Lock). 탭을 다시 보면 재요청한다. 미지원 브라우저는 무시. */
export function useWakeLock(active: boolean) {
  useEffect(() => {
    if (!active || typeof navigator === "undefined" || !("wakeLock" in navigator)) return;
    let lock: { release: () => Promise<void> } | null = null;
    let cancelled = false;
    const acquire = async () => {
      try {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const next = await (navigator as any).wakeLock.request("screen");
        if (cancelled) next.release().catch(() => {});
        else lock = next;
      } catch {
        // 권한 거부·배터리 절약 모드 등
      }
    };
    const onVisible = () => {
      if (document.visibilityState === "visible") acquire();
    };
    acquire();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      cancelled = true;
      document.removeEventListener("visibilitychange", onVisible);
      lock?.release().catch(() => {});
    };
  }, [active]);
}
