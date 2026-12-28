"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import ProposalCard from "@/components/ProposalCard";
import { editsApi, fetchMe, mcpApi, type McpConnection, type Proposal } from "@/lib/dataEdits";
import { LOGIN_URL, shrinkImage } from "@/lib/treeContest";

type Me = Awaited<ReturnType<typeof fetchMe>>;

export default function EditsPage() {
  const [me, setMe] = useState<Me | undefined>(undefined);
  const [error, setError] = useState("");
  useEffect(() => { fetchMe().then(setMe).catch((e) => setError((e as Error).message)); }, []);
  const member = me?.guild_member === 1;

  return (
    <div className="max-w-3xl mx-auto space-y-8">
      <header>
        <h1 className="font-pixel text-2xl font-bold text-ink">✏️ 데이터 수정 제안</h1>
        <p className="mt-2 text-sm leading-relaxed">
          <Link href="/mobs" className="text-maple underline">몬스터</Link>나 <Link href="/items" className="text-maple underline">아이템</Link> 화면
          아래의 「틀린 정보 고치기」를 누르면 됩니다. 운영진이 승인하면 사이트에 바로 반영됩니다.
        </p>
      </header>

      {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {me === null && (
        <div className="pixel-panel p-4 flex flex-wrap items-center gap-3">
          <p className="text-sm">로그인하면 내 제안을 보고 AI 앱을 연결할 수 있습니다.</p>
          <a href={LOGIN_URL("/edits")} className="pixel-btn inline-flex items-center px-4 min-h-11 text-sm">디스코드 로그인</a>
        </div>
      )}
      {me && !member && <p className="pixel-panel p-4 text-sm">추억길드 디스코드 서버 멤버만 수정을 제안할 수 있습니다.</p>}

      {member && <Mine />}
      <Connect member={member} />
    </div>
  );
}

function Mine() {
  const [rows, setRows] = useState<Proposal[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(0);
  const load = useCallback(() => editsApi.mine().then((d) => setRows(d.proposals)).catch((e) => setError((e as Error).message)), []);
  useEffect(() => { load(); }, [load]);

  const run = async (id: number, work: () => Promise<unknown>) => {
    setBusy(id); setError("");
    try { await work(); await load(); } catch (e) { setError((e as Error).message); } finally { setBusy(0); }
  };

  return (
    <section className="space-y-3">
      <h2 className="font-pixel text-lg font-semibold text-ink">내 제안</h2>
      {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {rows === null ? !error && <p className="text-sm text-dim">불러오는 중...</p>
        : rows.length === 0 ? <p className="text-sm text-dim">아직 보낸 제안이 없습니다.</p>
        : rows.map((p) => (
          <ProposalCard key={p.id} p={p}>
            {(p.has_image || p.status === "pending") && (
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
                {p.has_image && <a href={editsApi.imageUrl(p.id)} target="_blank" rel="noreferrer" className="inline-flex items-center min-h-11 text-maple underline">붙인 사진 보기</a>}
                {p.status === "pending" && (
                  <>
                    <label className="inline-flex items-center min-h-11 cursor-pointer text-maple underline focus-within:outline-2 focus-within:outline-maple">
                      {p.has_image ? "사진 바꾸기" : "사진 붙이기"}
                      <input type="file" accept="image/*" disabled={busy === p.id} className="sr-only" onChange={(e) => {
                        const file = e.target.files?.[0];
                        e.target.value = "";
                        if (file) run(p.id, async () => editsApi.attach(p.id, await shrinkImage(file, 1600, 0.85)));
                      }} />
                    </label>
                    <button type="button" disabled={busy === p.id} onClick={() => window.confirm("이 제안을 취소할까요?") && run(p.id, () => editsApi.withdraw(p.id))}
                      className="min-h-11 text-dim underline hover:text-red-500">제안 취소</button>
                  </>
                )}
              </div>
            )}
          </ProposalCard>
        ))}
    </section>
  );
}

const day = (t: number) => new Date(t * 1000).toLocaleDateString("ko-KR", { timeZone: "Asia/Seoul", month: "long", day: "numeric" });

function Connect({ member }: { member: boolean }) {
  const [url, setUrl] = useState("");
  const [rows, setRows] = useState<McpConnection[]>([]);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const load = useCallback(() => mcpApi.connections().then((d) => { setUrl(d.url); setRows(d.connections); }).catch((e) => setError((e as Error).message)), []);
  useEffect(() => { setUrl(`${window.location.origin}/api/mcp`); if (member) load(); }, [member, load]);

  const copy = async () => {
    try { await navigator.clipboard.writeText(url); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch { /* 주소를 길게 눌러 복사 */ }
  };

  return (
    <section className="space-y-4">
      <div>
        <h2 className="font-pixel text-lg font-semibold text-ink">AI 앱 연결 (MCP)</h2>
        <p className="mt-1 text-sm leading-relaxed">
          Claude에 우리 사이트를 연결하면 대화로 정보를 찾고 수정을 제안할 수 있습니다. AI가 낸 제안도 운영진이 승인해야 반영됩니다.
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <code className="pixel-card min-w-0 flex-1 basis-64 px-3 py-3 text-sm [overflow-wrap:anywhere]">{url}</code>
        <button type="button" onClick={copy} className="pixel-btn px-4 min-h-11 text-sm">{copied ? "복사됨" : "주소 복사"}</button>
      </div>
      <ol className="list-decimal space-y-2 pl-5 text-sm leading-relaxed">
        <li><a href="https://claude.ai/customize/connectors" target="_blank" rel="noreferrer" className="text-maple underline">Claude의 커넥터 설정</a>에서 추가 → 커스텀 커넥터 추가를 고릅니다.</li>
        <li>위 주소를 붙여 넣고 추가한 뒤 연결을 누릅니다.</li>
        <li>우리 사이트가 열리면 디스코드로 로그인하고 허용을 누릅니다.</li>
        <li>「추억길드 DB에서 돼지 드롭 알려줘」, 「달팽이 HP가 다르게 나와, 수정 제안해 줘」처럼 말하면 됩니다.</li>
      </ol>
      <p className="text-sm text-dim leading-relaxed">Claude 무료 요금제는 커스텀 커넥터를 1개까지 추가할 수 있습니다. 회사 계정은 관리자만 추가할 수 있습니다.</p>
      {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {rows.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-ink">연결된 앱</h3>
          <ul className="mt-1 divide-y divide-edge/40 border-y border-edge/40 text-sm">
            {rows.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center gap-x-3 py-1">
                <span className="font-semibold text-ink [overflow-wrap:anywhere]">{c.client_name}</span>
                <span className="text-dim">{day(c.created_at)} 연결{c.last_used_at ? ` · ${day(c.last_used_at)} 사용` : ""}</span>
                <button type="button" className="ml-auto min-h-11 px-2 text-dim underline hover:text-red-500"
                  onClick={() => window.confirm(`${c.client_name} 연결을 끊을까요?`) && mcpApi.disconnect(c.id).then(load).catch((e) => setError((e as Error).message))}>연결 끊기</button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
