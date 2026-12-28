"use client";

import { useEffect, useState } from "react";
import { fetchMe, mcpApi } from "@/lib/dataEdits";
import { LOGIN_URL } from "@/lib/treeContest";

export default function ApprovePage() {
  const [id, setId] = useState("");
  const [app, setApp] = useState<{ client_name: string; redirect_host: string; loopback: boolean } | null>(null);
  const [me, setMe] = useState<Awaited<ReturnType<typeof fetchMe>>>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const request = new URLSearchParams(window.location.search).get("request") || "";
    setId(request);
    if (!request) return setError("AI 앱에서 연결을 시작해 주세요.");
    Promise.all([mcpApi.request(request), fetchMe()])
      .then(([a, m]) => { setMe(m); setApp(a); })
      .catch((e) => setError((e as Error).message));
  }, []);

  const answer = async (allow: boolean) => {
    setBusy(true); setError("");
    try { window.location.assign((await mcpApi.answer(id, allow)).redirect); }
    catch (e) { setError((e as Error).message); setBusy(false); }
  };

  return (
    <div className="max-w-md mx-auto pixel-panel p-5 space-y-4">
      <h1 className="font-pixel text-xl font-bold text-ink">AI 앱 연결</h1>
      {!app && !error && <p className="text-sm text-dim">불러오는 중...</p>}
      {app && (
        <>
          <p className="text-sm leading-relaxed [overflow-wrap:anywhere]"><b className="text-ink">{app.client_name}</b> 앱이 내 길드 계정으로 연결하려고 합니다.</p>
          <dl className="text-sm"><dt className="text-dim">허용하면 돌아갈 곳</dt><dd className="font-mono text-ink">{app.redirect_host}</dd></dl>
          {app.loopback && <p className="text-sm text-red-700 dark:text-red-300">내 컴퓨터에서 실행 중인 앱입니다. 방금 직접 연결을 시작한 것이 아니면 거절하세요.</p>}
          <div className="text-sm leading-relaxed">
            <p>이 앱이 할 수 있는 일</p>
            <ul className="list-disc pl-5"><li>사이트 정보 찾아보기</li><li>내 이름으로 수정 제안하기와 취소하기</li><li>내 제안과 검토 결과 보기</li></ul>
            <p className="mt-2 text-dim">데이터를 바로 바꾸거나 제안을 승인할 수는 없습니다.</p>
          </div>
          {!me ? <a href={LOGIN_URL(`/mcp/approve?request=${encodeURIComponent(id)}`)} className="pixel-btn inline-flex items-center px-5 min-h-11 text-sm">디스코드 로그인</a>
            : me.guild_member !== 1 ? <p className="text-sm">추억길드 디스코드 서버 멤버만 연결할 수 있습니다.</p>
            : (
              <>
                <p className="text-sm text-dim">{me.display_name} 계정으로 연결합니다.</p>
                <div className="flex gap-2">
                  <button type="button" disabled={busy} onClick={() => answer(true)} className="pixel-btn px-5 min-h-11 text-sm disabled:opacity-60">허용</button>
                  <button type="button" disabled={busy} onClick={() => answer(false)} className="pixel-card px-5 min-h-11 text-sm">거절</button>
                </div>
              </>
            )}
        </>
      )}
      {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
    </div>
  );
}
