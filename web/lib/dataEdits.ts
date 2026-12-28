/** 데이터 수정 제안 · AI 앱(MCP) 연결 API */
import { ContestApiError } from "./treeContest";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export type EntityType = "mob" | "item";
export type ProposalStatus = "pending" | "approved" | "rejected" | "withdrawn" | "reverted";

export interface EditLine { label: string; old: string; new: string }

export interface Proposal {
  id: number;
  kind: string;
  kind_label: string;
  via: "site" | "mcp";
  entity_type: EntityType;
  entity_id: number;
  entity_name: string;
  lines: EditLine[];
  evidence_label: string;
  evidence: string;
  evidence_url: string | null;
  sample: { kills: number; drops: number } | null;
  warnings: string[];
  has_image: boolean;
  status: ProposalStatus;
  status_label: string;
  note: string | null;
  created_at: string;
  decided_at: string | null;
}

export interface AdminProposal extends Proposal {
  author: string;
  client_name: string | null;
  /** 제안한 뒤 사이트 값이 바뀌어 승인할 수 없다 */
  stale: boolean;
  /** 승인한 뒤 원본이 다른 값으로 바뀌어 지금은 원본이 보인다 */
  conflict: boolean;
  conflict_lines?: EditLine[];
}

export interface EditForm {
  values: Record<string, number> | null;
  fields: { key: string; label: string; min: number; max: number }[];
  evidence: Record<string, string>;
  min_kills: number;
}

export interface McpConnection { id: number; client_name: string; created_at: number; last_used_at: number | null }

export type AdminFilter = "pending" | "conflict" | "approved" | "rejected" | "reverted" | "all";
export type AdminAction = "approve" | "reject" | "revert" | "reapply";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api${path}`, { credentials: "same-origin", cache: "no-store", ...init });
  } catch {
    throw new ContestApiError(0, "연결이 끊겼습니다. 잠시 뒤 다시 시도해 주세요.");
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = body?.detail;
    throw new ContestApiError(res.status, typeof detail === "string" ? detail : `처리하지 못했습니다 (${res.status}).`);
  }
  return body as T;
}

const post = <T,>(path: string, body?: unknown, headers?: Record<string, string>) =>
  call<T>(path, { method: "POST", headers: { "Content-Type": "application/json", ...headers }, body: JSON.stringify(body ?? {}) });

export const editsApi = {
  form: (type: EntityType, id: number) => call<EditForm>(`/data-edits/form?type=${type}&id=${id}`),
  submit: (body: Record<string, unknown>) => post<Proposal>("/data-edits", body),
  attach: (id: number, blob: Blob) =>
    call<Proposal>(`/data-edits/${id}/image`, { method: "POST", headers: { "Content-Type": blob.type || "image/jpeg" }, body: blob }),
  mine: () => call<{ proposals: Proposal[] }>("/data-edits/mine"),
  withdraw: (id: number) => post<Proposal>(`/data-edits/${id}/withdraw`),
  imageUrl: (id: number) => `${API_BASE}/api/data-edits/${id}/image`,
  search: (type: EntityType, q: string) =>
    call<{ results: { entity_id: number; name: string; name_kr: string | null }[] }>(`/search?type=${type}&per_page=8&q=${encodeURIComponent(q)}`),
  admin: {
    list: (pw: string, status: AdminFilter) =>
      call<{ proposals: AdminProposal[]; counts: Record<string, number> }>(`/data-edits/admin?status=${status}`, { headers: { "X-Admin-Password": pw } }),
    decide: (pw: string, id: number, action: AdminAction, note: string) =>
      post<Proposal>(`/data-edits/admin/${id}`, { action, note }, { "X-Admin-Password": pw }),
    image: async (pw: string, id: number) => {
      const res = await fetch(`${API_BASE}/api/data-edits/admin/${id}/image`, { headers: { "X-Admin-Password": pw } });
      if (!res.ok) throw new ContestApiError(res.status, "사진을 불러오지 못했습니다.");
      return res.blob();
    },
  },
};

export const mcpApi = {
  connections: () => call<{ url: string; connections: McpConnection[] }>("/mcp-connections"),
  disconnect: (id: number) => call<{ ok: boolean }>(`/mcp-connections/${id}`, { method: "DELETE" }),
  request: (id: string) => call<{ client_name: string; redirect_host: string; loopback: boolean }>(`/oauth/requests/${encodeURIComponent(id)}`),
  answer: (id: string, allow: boolean) => post<{ redirect: string }>(`/oauth/requests/${encodeURIComponent(id)}`, { allow }),
};

/** 로그인한 길드원인지. null = 로그인 안 함 */
export async function fetchMe(): Promise<{ display_name: string; guild_member: number } | null> {
  return (await call<{ user: { display_name: string; guild_member: number } | null }>("/auth/me")).user;
}
