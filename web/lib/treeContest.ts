// 추억길드 크리스마스 트리 꾸미기 콘테스트 — API 타입·호출 (백엔드: api/routes/tree_contest.py)

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export interface ContestPhase {
  submit_open: boolean;
  vote_open: boolean;
  vote_ended: boolean;
  team_open?: boolean;
  now: string;
  /** 다른 팀 이미지 공개 여부 — 투표가 시작되면 true */
  images_open?: boolean;
}

export interface ContestSettings {
  team_deadline: string;
  submit_deadline: string;
  vote_open: string;
  vote_close: string;
  team_min: number;
  first_prize: string;
  entry_fee?: number;
  organizers?: string[];
  /** 관리자 화면에서 고치는 안내 문구 */
  host_label?: string;
  fee_note?: string;
  notice?: string;
  /** 범용 이벤트(/guild/contests): 규칙(한 줄에 하나) · 기능 스위치 */
  rules?: string;
  features?: ContestFeatures;
}

export interface ContestFeatures {
  teams: boolean;
  image: boolean;
  vote: boolean;
  fee: boolean;
}

export interface ContestTeam {
  id: number;
  name: string;
  /** 작품 제목 — 아직 볼 수 없는 다른 팀 것은 빈 값으로 온다 */
  title?: string;
  members: string[];
  leader: string | null;
  size: number;
  enough_members: boolean;
  has_image: boolean;
  image_at: string | null;
  fee_paid?: boolean;
  invite_code?: string;
}

export interface MyTeam extends ContestTeam {
  invite_code: string;
  is_leader: boolean;
  locked: boolean;
}

export interface ContestMe {
  logged_in: boolean;
  guild_member?: boolean;
  suggested_nickname?: string | null;
  nickname?: string | null;
  organizer?: boolean;
  team?: MyTeam | null;
  voted_team_id?: number | null;
}

export interface ContestResult {
  rank: number;
  team_id: number;
  name: string;
  votes: number;
  members: string[];
}

export interface PrizeSummary {
  first_prize: string;
  entry_fee: number;
  teams_registered: number;
  teams_paid: number;
  pool: number;
  second_exact: number;
  third_exact: number;
  second: number;
  third: number;
}

export interface ContestOverview {
  settings: ContestSettings;
  phase: ContestPhase;
  teams: ContestTeam[];
  total_votes: number;
  results: ContestResult[] | null;
  notice_photos?: NoticePhoto[];
  me: ContestMe;
}

/** 관리자가 올린 공지 사진(포스터 · 진행 사진) */
export interface NoticePhoto {
  id: number;
  caption: string;
}

export interface ContestPost {
  id: number;
  body: string;
  created_at: string;
  nickname: string;
  mine: boolean;
  photos?: number[];
}

export interface TeamBoard {
  team: string;
  posts: ContestPost[];
}

export interface ParticipantSpace {
  settings: ContestSettings;
  phase: ContestPhase;
  prize: PrizeSummary;
  teams: ContestTeam[];
  posts: ContestPost[];
  notice_photos?: NoticePhoto[];
  me: ContestMe;
}

export interface AdminView {
  settings: ContestSettings & { entry_fee: number; organizers: string[] };
  phase: ContestPhase;
  prize: PrizeSummary;
  teams: ContestTeam[];
  people: { nickname: string; user_id: number; username: string | null; global_name: string | null; team_id: number | null }[];
  total_votes: number;
  results: ContestResult[] | null;
  /** 투표 중 팀별 득표수 — 관리자 응답에만 있다 */
  tally?: ContestResult[] | null;
  notice_photos?: NoticePhoto[];
  /** 참가자 게시판 글(운영진이 지울 수 있음). 팀 게시판은 팀원만 봐서 오지 않는다 */
  posts?: AdminPost[];
}

/** 관리자 팀 작업 — title 은 글자, fee_paid 는 참/거짓을 값으로 보낸다 */
export type TeamAction = "fee_paid" | "title" | "reset_image" | "delete";

export type AdminPost = Omit<ContestPost, "mine">;

export interface LayoutItem {
  id: number;      // 아이템 ID (아이콘: /api/icon/item/{id})
  name: string;
  x: number;       // 무대 너비 기준 % (아이콘 중심)
  y: number;       // 무대 높이 기준 %
  s: number;       // 크기 배율 0.5~4 (1 = 세로 배경 너비의 8%, 가로 배경 3.7%)
}

export interface TreeLayout {
  bg: "map" | `room${number}` | "tree" | "bulb" | "plain"; // map = 11번 방
  items: LayoutItem[];
}

export interface TeamLayout {
  team: string;
  layout: TreeLayout | null;
  updated_at: string | null;
  updated_by: string | null;
}

export class ContestApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, { credentials: "same-origin", ...init });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ContestApiError(res.status, (body && body.detail) || `요청 실패 (${res.status})`);
  }
  return res.json() as Promise<T>;
}

/** 같은 참가·투표 엔진을 쓰는 API 묶음. base = "/api/tree-contest" 또는 "/api/guild-contests/{키}" */
export function makeContestApi(base: string) {
  const call = <T,>(path: string, init?: RequestInit) => request<T>(`${API_BASE}${base}${path}`, init);
  const post = <T,>(path: string, body?: unknown, headers?: Record<string, string>) =>
    call<T>(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...headers },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  return {
    overview: () => call<ContestOverview>(""),
    space: () => call<ParticipantSpace>("/space"),
    registerNickname: (nickname: string) => post<ContestMe>("/nickname", { nickname }),
    createTeam: (name: string) => post<ContestMe>("/teams", { name }),
    joinTeam: (code: string) => post<ContestMe>("/teams/join", { code }),
    leaveTeam: () => post<ContestMe>("/teams/leave"),
    kick: (nickname: string) => post<ContestMe>("/teams/kick", { nickname }),
    vote: (teamId: number) => post<ContestMe>("/vote", { team_id: teamId }),
    addPost: (body: string, photoIds: number[] = []) => post<{ ok: boolean }>("/posts", { body, photo_ids: photoIds }),
    deletePost: (id: number) => call<{ ok: boolean }>(`/posts/${id}`, { method: "DELETE" }),
    setTitle: (title: string) =>
      call<ContestMe>("/teams/title", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title }),
      }),
    uploadImage: (blob: Blob) =>
      call<ContestMe>("/teams/image", { method: "POST", headers: { "Content-Type": blob.type || "image/jpeg" }, body: blob }),
    teamPosts: () => call<TeamBoard>("/team-posts"),
    addTeamPost: (body: string, photoIds: number[] = []) => post<TeamBoard>("/team-posts", { body, photo_ids: photoIds }),
    /** 게시판에 붙일 사진을 먼저 올려 번호를 받는다 */
    uploadPhoto: (scope: "board" | "team", blob: Blob) =>
      call<{ id: number }>(`/photos?scope=${scope}`, { method: "POST", headers: { "Content-Type": blob.type || "image/jpeg" }, body: blob }),
    photoUrl: (id: number) => `${API_BASE}${base}/photos/${id}`,
    deleteTeamPost: (id: number) => call<TeamBoard>(`/team-posts/${id}`, { method: "DELETE" }),
    layout: () => call<TeamLayout>("/layout"),
    saveLayout: (layout: TreeLayout) =>
      call<TeamLayout>("/layout", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ layout }),
      }),
    imageUrl: (teamId: number, stamp?: string | null) =>
      `${API_BASE}${base}/teams/${teamId}/image${stamp ? `?v=${encodeURIComponent(stamp)}` : ""}`,
    admin: {
      view: (pw: string) => call<AdminView>("/admin", { headers: { "X-Admin-Password": pw } }),
      settings: (pw: string, settings: Partial<AdminView["settings"]>) =>
        call<{ settings: AdminView["settings"] }>("/admin/settings", {
          method: "PUT",
          headers: { "Content-Type": "application/json", "X-Admin-Password": pw },
          body: JSON.stringify({ settings }),
        }),
      team: (pw: string, teamId: number, action: TeamAction, value?: boolean | string) =>
        post<{ ok: boolean }>(`/admin/teams/${teamId}`, { action, value }, { "X-Admin-Password": pw }),
      removePerson: (pw: string, userId: number) =>
        call<{ ok: boolean }>(`/admin/people/${userId}`, { method: "DELETE", headers: { "X-Admin-Password": pw } }),
      ...noticePhotoAdmin((path, init) => call(path, init), "/admin/notice-photos"),
    },
  };
}

/** 관리자: 참가자 게시판 사진을 받아 온다. base = 관리 API 주소 앞부분 */
export async function fetchAdminBoardPhoto(base: string, pw: string, photoId: number): Promise<Blob> {
  const res = await fetch(`${API_BASE}${base}/board-photos/${photoId}`, { headers: { "X-Admin-Password": pw } });
  if (!res.ok) throw new ContestApiError(res.status, "사진을 불러오지 못했어요.");
  return res.blob();
}

export const deleteAdminPost = (base: string, pw: string, postId: number) =>
  request<{ posts: AdminPost[] }>(`${API_BASE}${base}/posts/${postId}`, { method: "DELETE", headers: { "X-Admin-Password": pw } });

type Caller = <T>(path: string, init?: RequestInit) => Promise<T>;

/** 관리자 공지 사진 API — 트리 콘테스트와 길드 이벤트가 같은 모양 */
function noticePhotoAdmin(call: Caller, prefix: string) {
  type Out = { notice_photos: NoticePhoto[] };
  return {
    addNoticePhoto: (pw: string, blob: Blob, caption = "") =>
      call<Out>(`${prefix}?caption=${encodeURIComponent(caption)}`, {
        method: "POST", headers: { "Content-Type": blob.type || "image/jpeg", "X-Admin-Password": pw }, body: blob,
      }).then((d) => d.notice_photos),
    updateNoticePhoto: (pw: string, id: number, caption: string) =>
      call<Out>(`${prefix}/${id}`, {
        method: "PUT", headers: { "Content-Type": "application/json", "X-Admin-Password": pw }, body: JSON.stringify({ caption }),
      }).then((d) => d.notice_photos),
    removeNoticePhoto: (pw: string, id: number) =>
      call<Out>(`${prefix}/${id}`, { method: "DELETE", headers: { "X-Admin-Password": pw } }).then((d) => d.notice_photos),
  };
}

export const contestApi = makeContestApi("/api/tree-contest");

// ── 길드 이벤트 플랫폼(/guild/contests) ─────────────────────
export type EventStatus = "draft" | "published" | "ended";

export interface EventSummary {
  key: string;
  title: string;
  summary: string;
  emoji: string;
  status: EventStatus;
  href: string;
  features: ContestFeatures;
  first_prize: string;
  submit_deadline: string;
  vote_close: string;
  phase: ContestPhase;
  updated_at: string;
}

export interface EventOverview extends ContestOverview {
  event: EventSummary;
}

export interface EventAdminView extends AdminView {
  event: EventSummary;
}

export interface EventMetaPatch {
  title?: string;
  summary?: string;
  emoji?: string;
  status?: EventStatus;
  settings?: Partial<AdminView["settings"]>;
}

const adminHeaders = (pw: string) => ({ "Content-Type": "application/json", "X-Admin-Password": pw });
const eventsUrl = (path: string) => `${API_BASE}/api/guild-contests${path}`;

export const eventsApi = {
  list: () => request<{ events: EventSummary[] }>(eventsUrl("")),
  /** 이벤트 하나의 참가·투표 API (팀 만들기 · 투표 · 이미지 …) */
  of: (key: string) => {
    const api = makeContestApi(`/api/guild-contests/${encodeURIComponent(key)}`);
    return { ...api, overview: () => request<EventOverview>(eventsUrl(`/${encodeURIComponent(key)}`)) };
  },
  admin: {
    list: (pw: string) => request<{ events: EventSummary[] }>(eventsUrl("/admin/list"), { headers: adminHeaders(pw) }),
    view: (pw: string, key: string) =>
      request<EventAdminView>(eventsUrl(`/admin/${encodeURIComponent(key)}`), { headers: adminHeaders(pw) }),
    create: (pw: string, body: { key: string; title: string; summary?: string; emoji?: string; settings?: EventMetaPatch["settings"] }) =>
      request<EventAdminView>(eventsUrl("/admin"), { method: "POST", headers: adminHeaders(pw), body: JSON.stringify(body) }),
    update: (pw: string, key: string, patch: EventMetaPatch) =>
      request<EventAdminView>(eventsUrl(`/admin/${encodeURIComponent(key)}`), {
        method: "PUT", headers: adminHeaders(pw), body: JSON.stringify(patch),
      }),
    remove: (pw: string, key: string) =>
      request<{ ok: boolean }>(eventsUrl(`/admin/${encodeURIComponent(key)}`), { method: "DELETE", headers: adminHeaders(pw) }),
    team: (pw: string, key: string, teamId: number, action: TeamAction, value?: boolean | string) =>
      request<{ ok: boolean }>(eventsUrl(`/admin/${encodeURIComponent(key)}/teams/${teamId}`), {
        method: "POST", headers: adminHeaders(pw), body: JSON.stringify({ action, value }),
      }),
    removePerson: (pw: string, key: string, userId: number) =>
      request<{ ok: boolean }>(eventsUrl(`/admin/${encodeURIComponent(key)}/people/${userId}`), {
        method: "DELETE", headers: adminHeaders(pw),
      }),
    /** 이벤트 하나의 공지 사진 관리 */
    photos: (key: string) =>
      noticePhotoAdmin(<T,>(path: string, init?: RequestInit) => request<T>(eventsUrl(path), init),
        `/admin/${encodeURIComponent(key)}/notice-photos`),
  },
};

export const STATUS_LABEL: Record<EventStatus, string> = { draft: "임시 저장", published: "진행 중", ended: "종료" };

export const LOGIN_URL = (next: string) => `/api/auth/discord/login?next=${encodeURIComponent(next)}`;

/** "2026-12-24T23:00:00" → "12/24(목) 23:00" */
export function fmtKst(iso: string): string {
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?/);
  if (!m) return iso;
  const [, y, mo, d, h, mi] = m;
  const dow = "일월화수목금토"[new Date(Number(y), Number(mo) - 1, Number(d)).getDay()];
  const time = `${h}:${mi}`; // 23:59:59 마감도 공지처럼 23:59로 보인다(그 분 끝까지 허용)
  return `${Number(mo)}/${Number(d)}(${dow}) ${time}`;
}

/** 큰 스크린샷을 긴 변 1920px JPEG로 줄인다(업로드 4MB 제한 · 저장 공간 절약). */
export async function shrinkImage(file: File, maxSide = 1920, quality = 0.9): Promise<Blob> {
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error("이미지를 읽지 못했습니다."));
      el.src = url;
    });
    const scale = Math.min(1, maxSide / Math.max(img.naturalWidth, img.naturalHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(img.naturalWidth * scale);
    canvas.height = Math.round(img.naturalHeight * scale);
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("이미지를 처리하지 못했습니다.");
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
    if (!blob) throw new Error("이미지를 변환하지 못했습니다.");
    return blob;
  } finally {
    URL.revokeObjectURL(url);
  }
}

/** 글자 수 · 장식 수 한도 — api/tree_contest.py 와 같은 값 */
export const TEAM_NAME_MAX = 100;
export const TITLE_MAX = 100;
export const POST_MAX = 3000;
export const CAPTION_MAX = 300;
export const LAYOUT_MAX_ITEMS = 200;

export const itemIconUrl = (id: number) => `${API_BASE}/api/icon/item/${id}`;

/** 관리자용 팀 이미지 — 투표 시작 전에도 본다. 비밀번호를 헤더로 보내야 해서 주소 링크 대신 받아서 보여 준다. */
export async function fetchAdminTeamImage(base: string, pw: string, teamId: number): Promise<Blob> {
  const res = await fetch(`${API_BASE}${base}/teams/${teamId}/image`, { headers: { "X-Admin-Password": pw }, cache: "no-store" });
  if (!res.ok) throw new ContestApiError(res.status, "이미지를 불러오지 못했어요.");
  return res.blob();
}
