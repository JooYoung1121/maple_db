export interface SkillAcquisitionGuide {
  id: string;
  title: string;
  jobs: string[];
  method: string;
  level: number;
  start: string;
  requirements: string;
  party: string;
  prerequisites: string[];
  steps: string[];
  notes: string[];
  evidence: string;
  sources: { label: string; url: string }[];
  skills: { id: number; skill_name: string; job_class: string }[];
  books: { id: number; href: string }[];
  db_quests: { id: number; name: string; start_npc: string | null; requirements: { id?: number; name?: string; raw: string; href: string | null }[] }[];
}

export interface SkillAcquisitionCatalog {
  reviewed_at: string;
  scope: string;
  notice: string;
  job_groups: Record<string, string[]>;
  guides: SkillAcquisitionGuide[];
  quest_database_available: boolean;
}

export interface Item {
  /** false = 메랜 도감에 없는 원작 아이템 */
  in_mapleland?: boolean;
  catalog_notes?: EquipmentCatalogNotes | null;
  drop_count?: number;
  drop_sources?: { mob_id: number; mob_name: string; mob_name_kr?: string | null; level: number }[];
  id: number;
  name: string;
  category: string | null;
  subcategory: string | null;
  level_req: number;
  job_req: string | null;
  stats: string | null;
  description: string | null;
  icon_url: string | null;
  source_url: string | null;
  attack_speed?: string | null;
  price?: number;
  upgrade_slots?: number;
  overall_category?: string | null;
  names_en?: NameEn[];
  name_kr?: string | null;
  /** 메이플랜드 현행 수치 — 메팁·로그지지·mapledb 스냅샷·운영자 확인을 병합 (상세 API만 채운다) */
  mapleland?: MaplelandItemStats | null;
  /** 목록 API(with_mapleland=true)가 붙이는 요약 — 병합 옵션(incXXX)과 요구 스탯(reqXXX) */
  mapleland_stats?: { stats: Record<string, number>; level: number | null; tuc: number | null } | null;
}

/** 아이템 수치 다중 출처 병합 결과 (api/routes/items.py → crawler/item_sources.resolve) */
export interface MaplelandStatLine { key: string; value: number; source: string; min: number | null; max: number | null; conflict: boolean }
export interface MaplelandConflict { key: string; values: Record<string, number> }
export interface MaplelandItemDiff { key: string; mapleland: number; original: number }
export interface MaplelandSourceMeta { label: string; short: string; url: string | null }
export interface MaplelandItemStats {
  primary?: string;                 // 1순위 출처 (override | matip | maplelog | mapledb)
  sources_used?: string[];
  name_kr?: string | null;
  level?: number | null;
  jobs?: string[] | null;           // 착용 직업 (null = 공용)
  jobs_known?: boolean;             // false 면 어떤 출처도 직업을 주지 않음 → DB job_req 사용
  gender?: string | null;
  category?: string | null;
  subcategory?: string | null;      // 인게임 '장비분류' (한손 검 · 모자 …)
  req?: Record<string, number>;     // STR/DEX/INT/LUK/POP
  stats?: MaplelandStatLine[];      // 표시 순서대로. 없으면 출처 없이 오버라이드 메모만 있는 경우
  price?: number | null;
  attack_speed?: string | null;
  tuc?: number | null;
  description?: string | null;
  conflicts?: MaplelandConflict[];  // 출처끼리 값이 다른 옵션 (0 = 그 출처엔 없음)
  level_conflict?: Record<string, number> | null;
  job_conflict?: Record<string, string[] | null> | null;
  diff?: MaplelandItemDiff[];       // 병합값 vs 원작(GMS v92 크롤)
  notes?: Record<string, string>;   // 출처가 남긴 메모 (로그지지 주석 · 오버라이드 source_note)
  source_meta?: Record<string, MaplelandSourceMeta>;
  override_note?: string | null;
  fetched_at?: Record<string, string>;
  resolved?: null;
}

export interface EquipmentCatalogNotes {
  name_kr: string;
  acquisition: string;
  steps?: string[];
  note: string;
  variation_status?: "unverified" | "verified";
  stat_ranges?: Record<string, { min: number; max: number }>;
  sources: { label: string; url: string }[];
}

export interface Mob {
  field_evidence?: import("@/components/FieldEvidence").FieldEvidenceEntry[];
  id: number;
  name: string;
  level: number;
  hp: number;
  mp: number;
  exp: number;
  defense: number;
  accuracy: number;
  evasion: number;
  is_boss: number;
  physical_damage?: number;
  magic_damage?: number;
  magic_defense?: number;
  speed?: number;
  is_undead?: number;
  spawn_time?: string | null;
  icon_url: string | null;
  source_url: string | null;
  names_en?: NameEn[];
  name_kr?: string | null;
}

export interface NHitMobPreset {
  id: number;
  name: string;
  name_kr?: string | null;
  level: number;
  hp: number;
  wdef: number;
  mdef: number;
  exp: number;
  is_boss: number;
  is_undead?: number;
  speed?: number;
}

export interface MobDrop {
  id: number;
  name: string;
  name_kr?: string | null;
  category?: string | null;
  drop_rate: number | null;
  drop_rate_source?: string | null;
  matip_rate?: number | null;       // 메팁 드롭 테이블 값(대조용)
  rate_min?: number | null;         // 메랜DB와 메팁이 2배 넘게 다를 때의 범위
  rate_max?: number | null;
  patch_note?: { date: string; text: string; url: string } | null; // 패치로 바뀌었지만 새 수치가 미공개
  unverified?: number | boolean | null; // 메팁 드롭 테이블에만 있는 연결(메랜DB·블로그·실측 미확인)
}

export interface MobSpawn {
  id: number;
  name: string;
  name_kr?: string | null;
  street_name?: string | null;
  area?: string | null;
  spawn_count?: number | null;
}

export interface MapMobSpawn {
  mob_id: number;
  mob_name: string;
  mob_name_kr?: string | null;
  level: number;
  hp?: number | null;
  is_boss?: number | null;
  icon_url?: string | null;
  spawn_count?: number | null;
  /** maplestory.io 스폰 포인트 기준 정확한 젠 수 */
  spawn_points?: number | null;
  in_reference?: boolean;
}

/** map_details 기반 맵 구조 데이터 — 숫자 배열은 [mob_id,x,y] / [x1,y1,x2,y2] / [x,y1,y2,isLadder] */
export interface MapDetailData {
  spawns: [number, number, number][];
  npcs: [number, number, number][];
  footholds: [number, number, number, number][];
  ropes: [number, number, number, number][];
  minimap: {
    canvas: string;
    width: number;
    height: number;
    centerX: number;
    centerY: number;
    magnification: number;
  } | null;
  vr: [number, number, number, number] | null;
  bgm: string | null;
  is_swim: boolean;
}

export interface MapDrop {
  item_id: number;
  item_name: string;
  item_name_kr?: string | null;
  category: string | null;
  icon_url: string | null;
  mob_ids: number[];
  sources?: {
    mob_id: number;
    rate: number | null;
    drop_rate_source?: string | null;
    rate_min?: number | null;
    rate_max?: number | null;
    patch_note?: { date: string; text: string; url: string } | null;
  }[];
  max_rate?: number | null;
  unverified?: boolean;             // 이 맵의 연결이 전부 메팁 단독이면 true
}

export interface MapData {
  id: number;
  name: string;
  street_name: string | null;
  area: string | null;
  return_map_id: number | null;
  source_url: string | null;
  is_town?: number;
  mob_rate?: number | null;
  portals?: Portal[];
  names_en?: NameEn[];
  name_kr?: string | null;
  region_kr?: string | null;
  original_name_kr?: string | null;
  original_data_conflict?: boolean;
}

export interface Portal {
  portalName?: string;
  toMap?: number;
  toName?: string;
  to_name_kr?: string;
  type?: number;
  x?: number;
  y?: number;
}

export interface Npc {
  id: number;
  name: string;
  map_id: number | null;
  map_name: string | null;
  description: string | null;
  icon_url: string | null;
  source_url: string | null;
  is_shop?: number;
  dialogue?: string | null;
  found_at?: string | null;
  locations?: { map_id: number; name: string }[];
  related_quests_detail?: { id: number; name: string; level_req: number }[];
  names_en?: NameEn[];
  name_kr?: string | null;
}

export interface Quest {
  data_status?: "unconfirmed" | "needs_review";
  data_warnings?: string[];
  data_sources?: string[];
  id: number;
  name: string;
  level_req: number;
  area: string;
  start_location?: string | null;
  quest_conditions?: string[] | null;
  exp_reward?: number | null;
  meso_reward?: number | null;
  item_reward?: string | null;
  extra_reward?: string | null;
  note?: string | null;
  tip?: string | null;
  difficulty?: string | null;
  is_chain?: number;
  chain_parent?: string | null;
  quest_type?: string | null;
  is_mapleland?: number;
  // Detail page extras
  chain_quests?: { id: number; name: string; level_req: number }[];
}

export interface QuestChainNode {
  id: number;
  name: string;
  level_req: number;
}

export interface Skill {
  id: number;
  job_class: string;
  job_branch: string | null;
  skill_name: string;
  master_level: number | null;
  skill_type: string | null;
  description: string | null;
  level_data: string | null;
  level_data_parsed?: { level: number; effect: string }[] | null;
  source_post_url: string | null;
  /** 스킬 시뮬 아이콘(/skill-icons/{id}.png) — 이름·직업 매칭 실패 시 null */
  icon_path?: string | null;
}

export interface Boss extends Mob {
  drop_count?: number;
  spawn_map?: string | null;
}

export interface NameEn {
  name_en: string;
  source: string;
}

export interface SearchResult {
  entity_type: string;
  entity_id: number;
  name: string;
  name_kr: string | null;
  snippet: string;
  variant_count?: number;
}

export interface SearchSuggestion {
  entity_type: string;
  entity_id: number;
  name: string;
  name_kr: string | null;
  icon_url: string | null;
  variant_count?: number;
}

export interface AdminMob extends Mob {
  is_hidden: number;
  drop_count: number;
  spawn_count: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  per_page: number;
}

export interface MapleLandPost {
  id: number;
  post_id: string;
  source?: "main" | "tespia" | string;
  board: string;
  category: string | null;
  title: string;
  content: string | null;
  content_html: string | null;
  url: string | null;
  published_at: string | null;
  created_at: string;
  updated_at?: string | null;
  summary: string | null;
}

export interface TespiaPatchSummary {
  post_id: string;
  title: string;
  category: string | null;
  published_at: string | null;
  version: string | null;
  url: string | null;
  summary_lines: string[];
}

/* ── 메이커(Maker) ─────────────────────────────────────── */
export interface MakerMaterial {
  name: string;
  qty: number;
  note?: string;
}
export interface MakerSkillQuest {
  skill_level: number;
  name: string;
  req_level: number;
  cost_meso: number;
  npc?: string;
  location?: string;
  flow?: string[];
  materials: MakerMaterial[];
  reward_exp: number;
  note?: string;
}
export interface MakerGem {
  name: string;
  kind: string;
  stat: string;
  values: Record<string, number>;
  weapon_only: boolean;
}
export interface MakerMonsterCrystal {
  grade: string;
  sub: string;
  level_min: number;
  level_max: number;
  loot_qty: number;
}
export interface MakerScroll {
  name: string;
  effect: string;
  fee: number;
  req_quest?: string;
  materials: MakerMaterial[];
}
export interface MakerEquipGrade {
  stats: Record<string, number>;
  fee: number;
  materials: MakerMaterial[];
}
export interface MakerEquipment {
  name: string;
  slot: string;
  job: string;
  reverse?: MakerEquipGrade;
  timeless?: MakerEquipGrade;
}
export interface MakerData {
  meta: { source: string; note: string; updated: string; sources: string[]; tespia_functions?: string[] };
  skill_quests: MakerSkillQuest[];
  gem_process: { fee: number; input: MakerMaterial; grades: Record<string, number>; note: string };
  gem_refine: { from: string; to: string; input_qty: number; fee: number; fail_loss: number; note: string }[];
  gems: MakerGem[];
  monster_crystals: MakerMonsterCrystal[];
  scrolls: MakerScroll[];
  equipment: MakerEquipment[];
  material_sources: { name: string; how: string }[];
}
export interface MakerMobSource {
  id: number;
  name: string;
  name_kr: string;
  level: number;
  is_boss: number;
}

/* ── 주간 메랜 (주간 뉴스) ─────────────────────────── */
export interface SpriteRef {
  type: "mob" | "npc" | "item";
  id: number;
}

export interface ResolvedSprite extends SpriteRef {
  name: string;
  icon_url: string;
}

export interface WeeklyArticleSource {
  label: string;
  url: string;
}

export interface WeeklyArticleMetrics {
  recommends?: number;
  views?: number;
  comments?: number;
}

export interface WeeklyArticle {
  title: string;
  paragraphs?: string[];
  sources?: WeeklyArticleSource[];
  sprites?: SpriteRef[];
  tag?: string;
  metrics?: WeeklyArticleMetrics;
  card?: Record<string, unknown>;
  card_slot?: string;
}

export interface WeeklySection {
  empty_reason?: string;
  id: string;
  heading: string;
  articles: WeeklyArticle[];
}

export interface WeeklyIssueContent {
  issue_no?: number;
  title?: string;
  subtitle?: string;
  week_start?: string;
  week_end?: string;
  weather?: string;
  tldr?: string[];
  cover?: Record<string, unknown>;
  sections: WeeklySection[];
  credits?: string;
}

export interface WeeklyIssueSummary {
  id: number;
  issue_no: number;
  title: string;
  week_start: string;
  week_end: string;
  status: string;
  published_at: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface WeeklyIssue extends WeeklyIssueSummary {
  content: WeeklyIssueContent | null;
}
