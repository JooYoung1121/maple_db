"use client";

/* 디스코드 DM 알림 — 항목별로 본인이 켠 것만 받는다. 처음 켤 때 서버가 시험 DM을 보내 확인한다. */
import { useCallback, useEffect, useState } from "react";

const URL = `${process.env.NEXT_PUBLIC_API_URL || ""}/api/me/notifications`;
type Topic = { key: string; label: string; description: string; on: boolean };

export default function NotificationSettings() {
  const [topics, setTopics] = useState<Topic[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(() => {
    setFailed(false);
    fetch(URL, { credentials: "include", cache: "no-store" })
      .then(r => { if (!r.ok) throw new Error(); return r.json(); })
      .then(d => setTopics(d.topics))
      .catch(() => setFailed(true));
  }, []);
  useEffect(() => { load(); }, [load]);

  const toggle = async (topic: Topic) => {
    setBusy(topic.key); setError("");
    try {
      const res = await fetch(URL, {
        method: "PUT", credentials: "include", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic: topic.key, on: !topic.on }),
      });
      const data = await res.json().catch(() => null);
      if (res.ok) setTopics(data.topics);
      else setError(typeof data?.detail === "string" ? data.detail : "저장하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    } catch { setError("저장하지 못했습니다. 잠시 후 다시 시도해 주세요."); }
    setBusy("");
  };

  return <section id="notifications" className="pixel-panel p-5">
    <h2 className="font-pixel text-sm text-maple mb-1">🔔 디스코드 알림</h2>
    <p className="text-xs text-dim mb-4">켠 소식만 디스코드 DM으로 보내 드립니다. 처음 켤 때 확인용 DM이 하나 갑니다.</p>
    {error && <p role="alert" className="pixel-card mb-3 border-red-500 p-3 text-sm">{error}</p>}
    {failed ? <div className="flex items-center gap-3 text-sm"><span>알림 설정을 불러오지 못했습니다.</span>
      <button type="button" onClick={load} className="pixel-btn min-h-11 px-4">다시 시도</button></div>
      : !topics ? <p className="text-sm text-dim">불러오는 중…</p>
      : <ul className="divide-y divide-edge">
        {topics.map(t => <li key={t.key} className="flex min-h-14 items-center gap-3 py-2">
          <span className="min-w-0 flex-1"><span className="block text-sm font-semibold">{t.label}</span>
            <span className="block text-xs text-dim">{t.description}</span></span>
          <button type="button" role="switch" aria-checked={t.on} aria-label={`${t.label} 알림`} disabled={!!busy} onClick={() => toggle(t)}
            className={`min-h-11 w-20 shrink-0 border-2 text-sm font-semibold disabled:opacity-50 ${t.on ? "border-maple bg-surface2 text-maple" : "border-edge text-dim"}`}>
            {busy === t.key ? "확인 중" : t.on ? "켜짐" : "꺼짐"}
          </button>
        </li>)}
      </ul>}
    <p className="mt-3 text-xs text-dim">추억길드 디스코드 서버에 있어야 받을 수 있습니다. DM을 막아 두면 알림이 자동으로 꺼집니다.</p>
  </section>;
}
