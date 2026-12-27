"use client";

import { useCallback, useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

// 새 라운드로 넘어갈 때 이전 문제나 늦게 도착한 응답을 다시 표시하지 않는다.
export function useGameRound<T>(game: "map-guess" | "drop-chain" | "highlow") {
  const [round, setRound] = useState<T | null>(null);
  const [failed, setFailed] = useState(false);
  const [request, setRequest] = useState(0);
  const reload = useCallback(() => {
    setRound(null);
    setFailed(false);
    setRequest((n) => n + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_BASE}/api/playground/${game}/round`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then((data) => {
        if (!data) throw new Error();
        if (!controller.signal.aborted) setRound(data);
      })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [game, request]);

  return { round, failed, reload };
}
