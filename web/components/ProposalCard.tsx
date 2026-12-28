import Link from "next/link";
import type { EditLine, Proposal } from "@/lib/dataEdits";

const STATUS_CLASS: Record<string, string> = {
  pending: "text-maple", approved: "text-emerald-700 dark:text-emerald-300", rejected: "text-red-700 dark:text-red-300",
};

export function EditLines({ lines }: { lines: EditLine[] }) {
  return (
    <ul className="divide-y divide-edge/40 border-y border-edge/40 text-sm">
      {lines.map((l) => (
        <li key={l.label} className="py-2 sm:flex sm:items-baseline sm:gap-3">
          <span className="block text-dim sm:w-52 sm:shrink-0 [overflow-wrap:anywhere]">{l.label}</span>
          <span className="[overflow-wrap:anywhere]"><del className="text-dim">{l.old}</del> <span aria-hidden>→</span> <b className="text-ink">{l.new}</b></span>
        </li>
      ))}
    </ul>
  );
}

/** 제안 하나 — 내 제안과 승인 화면이 같이 쓴다. children 은 버튼·사진 자리 */
export default function ProposalCard({ p, by, children }: { p: Proposal; by?: string; children?: React.ReactNode }) {
  return (
    <article className="pixel-panel p-4 space-y-3">
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h3 className="font-semibold text-ink [overflow-wrap:anywhere]">
          <Link href={`/${p.entity_type}s/${p.entity_id}`} className="underline decoration-edge underline-offset-4 hover:text-maple">{p.entity_name}</Link>
        </h3>
        <span className="text-sm text-dim">{p.kind_label}</span>
        <span className={`ml-auto text-sm font-semibold ${STATUS_CLASS[p.status] ?? "text-dim"}`}>{p.status_label}</span>
      </header>
      <EditLines lines={p.lines} />
      <div className="text-sm space-y-1">
        <p className="[overflow-wrap:anywhere]"><span className="text-dim">{p.evidence_label}: </span>{p.evidence}</p>
        {p.sample && <p className="text-dim">{p.sample.kills.toLocaleString()}마리를 잡아 {p.sample.drops.toLocaleString()}개</p>}
        {p.evidence_url && (
          <p><a href={p.evidence_url} target="_blank" rel="noopener noreferrer nofollow" className="text-maple underline [overflow-wrap:anywhere]">{p.evidence_url}</a></p>
        )}
        {p.note && <p className="[overflow-wrap:anywhere]"><span className="text-dim">운영진: </span>{p.note}</p>}
      </div>
      <p className="text-xs text-dim">{by && `${by} · `}{p.created_at.slice(0, 16)}{p.via === "mcp" && " · AI 앱으로 제안"}</p>
      {children}
    </article>
  );
}
