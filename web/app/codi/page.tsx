"use client";

import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { hideIconOnError } from "@/lib/icons";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

/* ── 타입 ── */
interface Part { id: number; name: string; icon: string; level: number }
interface GalleryPost {
  id: number;
  nickname: string;
  title: string;
  likes: number;
  created_at: string;
  outfit: { skin: number } & Partial<Record<SlotKey, { id: number; name: string }>>;
}
type SlotKey = "hair" | "face" | "hat" | "faceAcc" | "eyeDec" | "earring" | "overall" | "top" | "bottom" | "shoes" | "glove" | "cape" | "shield" | "weapon";
type Outfit = { skin: number; pets?: number[] } & Partial<Record<SlotKey, Part>>;

/* 메랜 확인 펫 (커뮤니티·캐시샵 조사 기준) — 아이콘은 maplestory.io 아이템 아이콘
 * themes: 멀티펫 3마리 테마 이펙트 그룹 (StrategyWiki MapleStory/Pets#Multipet 원작 기준) */
const PETS: { id: number; name: string; themes?: string[] }[] = [
  { id: 5000000, name: "갈색 고양이", themes: ["수다"] },
  { id: 5000004, name: "검은 고양이", themes: ["수다"] },
  { id: 5000001, name: "갈색 강아지", themes: ["얌얌"] },
  { id: 5000006, name: "허스키", themes: ["겨울"] },
  { id: 5000008, name: "팬더", themes: ["얌얌"] },
  { id: 5000009, name: "디노보이", themes: ["수다"] },
  { id: 5000010, name: "디노걸", themes: ["수다"] },
  { id: 5000002, name: "핑크 토끼", themes: ["정글"] },
  { id: 5000005, name: "흰 토끼", themes: ["정글", "겨울", "수다"] },
  { id: 5000003, name: "미니카고", themes: ["보스"] },
  { id: 5000011, name: "원숭이", themes: ["정글"] },
  { id: 5000007, name: "검은 돼지", themes: ["얌얌"] },
  { id: 5000025, name: "황금 돼지", themes: ["얌얌"] },
  { id: 5000012, name: "백호", themes: ["정글"] },
  { id: 5000020, name: "미니예티", themes: ["보스"] },
  { id: 5000023, name: "펭귄", themes: ["겨울"] },
  { id: 5000024, name: "발록", themes: ["보스"] },
  { id: 5000026, name: "손오공", themes: ["수다"] },
  { id: 5000022, name: "칠면조", themes: ["수다"] },
  { id: 5000039, name: "고슴도치", themes: ["정글"] },
  { id: 5000014, name: "루돌프", themes: ["겨울"] },
  { id: 5000042, name: "키노" },
  { id: 5000036, name: "리퍼", themes: ["수다"] },
  { id: 5000054, name: "달팽이 (이벤트)" },
];
const THEME_ICON: Record<string, string> = { 정글: "🌴", 겨울: "❄️", 수다: "💬", 얌얌: "🍖", 보스: "👹" };
const petName = (id: number) => PETS.find((p) => p.id === id)?.name || `#${id}`;
const petIcon = (id: number) => `https://maplestory.io/api/gms/92/item/${id}/icon`;

/* 3마리가 공통 테마에 속하면 해당 이펙트 발동 */
function petComboThemes(pets: number[] | undefined): string[] {
  if (!pets || pets.length < 3) return [];
  const sets = pets.map((id) => new Set(PETS.find((p) => p.id === id)?.themes || []));
  return [...sets[0]].filter((t) => sets.every((s) => s.has(t)));
}

const SLOTS: { key: SlotKey; label: string }[] = [
  { key: "hair", label: "헤어" },
  { key: "face", label: "성형" },
  { key: "hat", label: "모자" },
  { key: "faceAcc", label: "얼굴장식" },
  { key: "eyeDec", label: "눈장식" },
  { key: "earring", label: "귀고리" },
  { key: "overall", label: "한벌옷" },
  { key: "top", label: "상의" },
  { key: "bottom", label: "하의" },
  { key: "shoes", label: "신발" },
  { key: "glove", label: "장갑" },
  { key: "cape", label: "망토" },
  { key: "shield", label: "방패" },
  { key: "weapon", label: "무기" },
];

const SKINS = [
  { id: 2000, label: "피부 1" }, { id: 2001, label: "피부 2" }, { id: 2002, label: "피부 3" },
  { id: 2003, label: "피부 4" }, { id: 2004, label: "피부 5" },
];

const POSES = [
  { key: "stand1", label: "서기" },
  { key: "walk1", label: "걷기" },
  { key: "jump", label: "점프" },
  { key: "alert", label: "전투" },
  { key: "sit", label: "앉기" },
];

const DEFAULT_OUTFIT: Outfit = { skin: 2000 };
const PRESET_COUNT = 4;
const PRESET_STORAGE = "codi_presets_v1";

/* 캐릭터 렌더 URL — maplestory.io GMS v92 */
function renderUrl(outfit: Outfit, pose = "stand1", zoom = 3): string {
  // 몸(2000번대)과 머리(12000번대)는 별도 파트 — 둘 다 넣어야 머리·헤어·모자가 렌더된다
  const ids: number[] = [outfit.skin, outfit.skin + 10000];
  for (const { key } of SLOTS) {
    const p = outfit[key];
    if (p) ids.push(p.id);
  }
  const entries = ids
    .map((id) => encodeURIComponent(JSON.stringify({ itemId: id, region: "GMS", version: "92" })))
    .join(",");
  return `https://maplestory.io/api/character/${entries}/${pose}/0?resize=${zoom}`;
}

function outfitToQuery(outfit: Outfit): string {
  const parts: string[] = [`skin=${outfit.skin}`];
  for (const { key } of SLOTS) {
    const p = outfit[key];
    if (p) parts.push(`${key}=${p.id}`);
  }
  if (outfit.pets?.length) parts.push(`pets=${outfit.pets.join(",")}`);
  return parts.join("&");
}

function CodiContent() {
  const searchParams = useSearchParams();
  const [outfit, setOutfit] = useState<Outfit>(DEFAULT_OUTFIT);
  const [activeSlot, setActiveSlot] = useState<SlotKey | "pet">("hair");
  const [pose, setPose] = useState("stand1");
  const [parts, setParts] = useState<Part[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [gender, setGender] = useState<"all" | "m" | "f">("all");
  const [loadingParts, setLoadingParts] = useState(false);
  const [presets, setPresets] = useState<(Outfit | null)[]>(Array(PRESET_COUNT).fill(null));
  const [view, setView] = useState<"sim" | "compare" | "gallery">("sim");
  const [copied, setCopied] = useState(false);
  /* 갤러리 */
  const [posts, setPosts] = useState<GalleryPost[]>([]);
  const [gallerySort, setGallerySort] = useState<"latest" | "likes">("latest");
  const [galleryLoading, setGalleryLoading] = useState(false);
  const [showBragForm, setShowBragForm] = useState(false);
  const [bragNickname, setBragNickname] = useState("");
  const [bragTitle, setBragTitle] = useState("");
  const [bragBusy, setBragBusy] = useState(false);
  const [likedIds, setLikedIds] = useState<Set<number>>(new Set());
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const perPage = 60;

  /* URL 공유 복원 + 프리셋 로드 */
  useEffect(() => {
    try {
      const saved = localStorage.getItem(PRESET_STORAGE);
      if (saved) setPresets(JSON.parse(saved));
    } catch { /* ignore */ }
    const skin = parseInt(searchParams.get("skin") || "", 10);
    if (skin >= 2000 && skin <= 2004) {
      const o: Outfit = { skin };
      const loads: Promise<void>[] = [];
      for (const { key } of SLOTS) {
        const id = parseInt(searchParams.get(key) || "", 10);
        if (id > 0) {
          // 이름·아이콘은 몰라도 렌더는 되므로 placeholder로 채우고 표시명만 lazy
          o[key] = { id, name: `#${id}`, icon: `https://maplestory.io/api/gms/92/item/${id}/icon`, level: 0 };
        }
      }
      const pets = (searchParams.get("pets") || "")
        .split(",").map((x) => parseInt(x, 10))
        .filter((x) => x >= 5000000 && x < 5001000).slice(0, 3);
      if (pets.length) o.pets = pets;
      void loads;
      setOutfit(o);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* 파트 목록 로드 */
  useEffect(() => {
    if (activeSlot === "pet") return; // 펫은 로컬 목록
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      setLoadingParts(true);
      fetch(`${API_BASE}/api/codi/parts?type=${activeSlot}&page=${page}&per_page=${perPage}${gender !== "all" ? `&gender=${gender}` : ""}${query.trim() ? `&q=${encodeURIComponent(query.trim())}` : ""}`)
        .then((r) => r.json())
        .then((d) => { setParts(d.parts || []); setTotal(d.total || 0); })
        .catch(() => setParts([]))
        .finally(() => setLoadingParts(false));
    }, 200);
  }, [activeSlot, page, query, gender]);

  useEffect(() => { setPage(1); setQuery(""); }, [activeSlot]);
  useEffect(() => { setPage(1); }, [gender]);

  // 같은 펫 중복 소환 허용 — 클릭은 항상 추가(최대 3), 해제는 소환 슬롯의 ✕로
  const addPet = useCallback((id: number) => {
    setOutfit((prev) => {
      const cur = prev.pets || [];
      if (cur.length >= 3) return prev; // 최대 3마리
      return { ...prev, pets: [...cur, id] };
    });
  }, []);

  const removePetAt = useCallback((idx: number) => {
    setOutfit((prev) => {
      const cur = prev.pets || [];
      const pets = cur.filter((_, i) => i !== idx);
      return { ...prev, pets: pets.length ? pets : undefined };
    });
  }, []);

  const equip = useCallback((p: Part) => {
    if (activeSlot === "pet") return;
    setOutfit((prev) => {
      const next = { ...prev, [activeSlot]: p };
      // 한벌옷 ↔ 상/하의 상호 배타
      if (activeSlot === "overall") { delete next.top; delete next.bottom; }
      if (activeSlot === "top" || activeSlot === "bottom") delete next.overall;
      return next;
    });
  }, [activeSlot]);

  const unequip = useCallback((key: SlotKey) => {
    setOutfit((prev) => {
      const next = { ...prev };
      delete next[key];
      return next;
    });
  }, []);

  const savePreset = useCallback((idx: number) => {
    setPresets((prev) => {
      const next = [...prev];
      next[idx] = JSON.parse(JSON.stringify(outfit));
      try { localStorage.setItem(PRESET_STORAGE, JSON.stringify(next)); } catch { /* ignore */ }
      return next;
    });
  }, [outfit]);

  const clearPreset = useCallback((idx: number) => {
    setPresets((prev) => {
      const next = [...prev];
      next[idx] = null;
      try { localStorage.setItem(PRESET_STORAGE, JSON.stringify(next)); } catch { /* ignore */ }
      return next;
    });
  }, []);

  const share = useCallback(() => {
    const url = `${window.location.origin}/codi?${outfitToQuery(outfit)}`;
    navigator.clipboard.writeText(url).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  }, [outfit]);

  /* ── 갤러리 ── */
  const loadGallery = useCallback((sort: "latest" | "likes") => {
    setGalleryLoading(true);
    fetch(`${API_BASE}/api/codi/posts?sort=${sort}&per_page=48`)
      .then((r) => r.json())
      .then((d) => setPosts(d.posts || []))
      .catch(() => setPosts([]))
      .finally(() => setGalleryLoading(false));
  }, []);

  useEffect(() => {
    if (view === "gallery") loadGallery(gallerySort);
  }, [view, gallerySort, loadGallery]);

  const [authState, setAuthState] = useState<"unknown" | "anon" | "member">("unknown");
  useEffect(() => {
    try {
      const n = localStorage.getItem("boss_timer_nickname") || localStorage.getItem("codi_nickname") || "";
      if (n) setBragNickname(n);
    } catch { /* ignore */ }
    // 로그인 상태면 계정 닉네임을 프리필, 아니면 유도 배너 표시용 상태만 기록
    fetch(`${API_BASE}/api/auth/me`)
      .then((r) => r.json())
      .then(async (d) => {
        if (d.user) {
          setAuthState("member");
          setBragNickname((prev) => prev || d.user.display_name || "");
        } else {
          const cfg = await fetch(`${API_BASE}/api/auth/config`).then((r) => r.json()).catch(() => ({ enabled: false }));
          setAuthState(cfg.enabled ? "anon" : "unknown");
        }
      })
      .catch(() => {});
  }, []);

  const submitBrag = useCallback(() => {
    if (bragBusy) return;
    const worn = SLOTS.some(({ key }) => outfit[key]);
    if (!worn) { alert("한 가지 이상 착용한 코디만 등록할 수 있어요."); return; }
    if (!bragNickname.trim() || !bragTitle.trim()) { alert("닉네임과 코디 이름을 입력하세요."); return; }
    setBragBusy(true);
    fetch(`${API_BASE}/api/codi/posts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nickname: bragNickname.trim(), title: bragTitle.trim(), outfit }),
    })
      .then(async (r) => {
        if (!r.ok) throw new Error((await r.json()).detail || "등록 실패");
        try { localStorage.setItem("codi_nickname", bragNickname.trim()); } catch { /* ignore */ }
        setShowBragForm(false);
        setBragTitle("");
        setGallerySort("latest");
        setView("gallery");
      })
      .catch((e) => alert(String(e.message || e)))
      .finally(() => setBragBusy(false));
  }, [outfit, bragNickname, bragTitle, bragBusy]);

  const likePost = useCallback((id: number) => {
    if (likedIds.has(id)) return;
    fetch(`${API_BASE}/api/codi/posts/${id}/like`, { method: "POST" })
      .then(async (r) => {
        if (!r.ok) throw new Error((await r.json()).detail || "실패");
        return r.json();
      })
      .then((d) => {
        setLikedIds((prev) => new Set(prev).add(id));
        setPosts((prev) => prev.map((p) => (p.id === id ? { ...p, likes: d.likes } : p)));
      })
      .catch((e) => {
        setLikedIds((prev) => new Set(prev).add(id)); // 409(이미 누름)도 눌림 처리
        void e;
      });
  }, [likedIds]);

  const wearPost = useCallback((p: GalleryPost) => {
    const o: Outfit = { skin: p.outfit.skin };
    for (const { key } of SLOTS) {
      const it = p.outfit[key];
      if (it) o[key] = { id: it.id, name: it.name || `#${it.id}`, icon: `https://maplestory.io/api/gms/92/item/${it.id}/icon`, level: 0 };
    }
    setOutfit(o);
    setView("sim");
  }, []);

  const [failedPreview, setFailedPreview] = useState<string | null>(null);
  const previewUrl = useMemo(() => renderUrl(outfit, pose), [outfit, pose]);
  const savedPresets = presets.map((p, i) => ({ p, i })).filter((x) => x.p !== null);

  return (
    <div className="max-w-6xl mx-auto">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
        <h1 className="font-pixel text-2xl font-bold">🎨 코디 시뮬레이터</h1>
        <div className="flex gap-1.5">
          {view !== "sim" && (
            <button onClick={() => setView("sim")} className="px-3 py-1.5 text-xs font-pixel border-2 border-edge text-dim hover:text-maple hover:border-maple transition-colors">
              시뮬레이터
            </button>
          )}
          <button
            onClick={() => setView(view === "compare" ? "sim" : "compare")}
            disabled={view !== "compare" && savedPresets.length < 2}
            className={`px-3 py-1.5 text-xs font-pixel border-2 transition-colors disabled:opacity-40 ${
              view === "compare" ? "border-maple text-maple" : "border-edge text-dim hover:text-maple hover:border-maple"
            }`}
          >
            프리셋 비교 ({savedPresets.length})
          </button>
          <button
            onClick={() => setView(view === "gallery" ? "sim" : "gallery")}
            className={`px-3 py-1.5 text-xs font-pixel border-2 transition-colors ${
              view === "gallery" ? "border-maple text-maple" : "border-edge text-dim hover:text-maple hover:border-maple"
            }`}
          >
            👑 길드 코디 자랑
          </button>
        </div>
      </div>
      <p className="text-sm text-dim mb-4">
        헤어 1,668종 · 성형 576종 · 메랜 장비 전체를 입혀보고, 프리셋에 저장해 나란히 비교하세요.
      </p>

      {view === "gallery" ? (
        /* ── 길드 코디 자랑 갤러리 ── */
        <div>
          <div className="flex items-center justify-between mb-3">
            <div className="flex gap-1.5">
              {(["latest", "likes"] as const).map((s) => (
                <button key={s} onClick={() => setGallerySort(s)}
                  className={`px-2.5 py-1 text-xs font-pixel border-2 transition-colors ${gallerySort === s ? "border-maple text-maple" : "border-edge text-dim hover:text-maple"}`}>
                  {s === "latest" ? "최신순" : "좋아요순"}
                </button>
              ))}
            </div>
            <div className="flex gap-1.5">
              {POSES.map((po) => (
                <button key={po.key} onClick={() => setPose(po.key)}
                  className={`px-2 py-1 text-[11px] font-pixel border-2 transition-colors ${pose === po.key ? "border-maple text-maple" : "border-edge text-dim hover:text-maple"}`}>
                  {po.label}
                </button>
              ))}
            </div>
          </div>
          {galleryLoading ? (
            <div className="text-center py-12 text-dim text-sm">로딩 중...</div>
          ) : posts.length === 0 ? (
            <div className="pixel-panel p-10 text-center">
              <p className="text-sm text-dim mb-3">아직 등록된 코디가 없어요 — 첫 번째 자랑의 주인공이 되어보세요!</p>
              <button onClick={() => setView("sim")} className="pixel-btn px-4 py-2 text-sm">코디 만들러 가기</button>
            </div>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
              {posts.map((p) => (
                <div key={p.id} className="pixel-panel p-3 text-center flex flex-col">
                  <div className="h-36 flex items-center justify-center bg-[#0d0f14] mb-2">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={renderUrl({ skin: p.outfit.skin, ...Object.fromEntries(SLOTS.map(({ key }) => [key, p.outfit[key] ? { id: p.outfit[key]!.id, name: "", icon: "", level: 0 } : undefined]).filter(([, v]) => v)) } as Outfit, pose)}
                      alt={p.title}
                      className="max-h-32 object-contain"
                      style={{ imageRendering: "pixelated" }}
                      loading="lazy"
                    />
                  </div>
                  <p className="text-sm font-semibold truncate">{p.title}</p>
                  <p className="text-[11px] text-dim mb-2">by {p.nickname}</p>
                  <div className="mt-auto flex items-center justify-center gap-2">
                    <button
                      onClick={() => likePost(p.id)}
                      className={`px-2.5 py-1 text-xs border-2 transition-colors ${likedIds.has(p.id) ? "border-maple text-maple" : "border-edge text-dim hover:text-maple hover:border-maple"}`}
                    >
                      ❤️ {p.likes}
                    </button>
                    <button onClick={() => wearPost(p)} className="px-2.5 py-1 text-xs border-2 border-edge text-dim hover:text-maple hover:border-maple transition-colors">
                      따라 입기
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : view === "compare" ? (
        /* ── 프리셋 비교 뷰 ── */
        <div>
          <div className={`grid gap-3 ${savedPresets.length <= 2 ? "grid-cols-2" : "grid-cols-2 lg:grid-cols-4"}`}>
            {savedPresets.map(({ p, i }) => (
              <div key={i} className="pixel-panel p-4 text-center">
                <p className="font-pixel text-xs text-maple mb-2">프리셋 {i + 1}</p>
                <div className="h-40 flex items-center justify-center bg-[#0d0f14] mb-2">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={renderUrl(p!, pose)} alt={`프리셋 ${i + 1}`} className="max-h-36 object-contain" style={{ imageRendering: "pixelated" }} />
                </div>
                <div className="text-left space-y-0.5">
                  {SLOTS.map(({ key, label }) => {
                    const item = p![key];
                    return item ? (
                      <p key={key} className="text-[11px] text-dim truncate">
                        <span className="text-ink">{label}</span> {item.name}{item.level > 0 ? ` (Lv.${item.level})` : ""}
                      </p>
                    ) : null;
                  })}
                </div>
                <div className="flex justify-center gap-2 mt-2">
                  <button onClick={() => { setOutfit(p!); setView("sim"); }} className="text-[11px] text-dim hover:text-maple">불러오기</button>
                  <button onClick={() => clearPreset(i)} className="text-[11px] text-dim hover:text-red-500">삭제</button>
                </div>
              </div>
            ))}
          </div>
          <div className="flex items-center justify-center gap-2 mt-4">
            {POSES.map((po) => (
              <button key={po.key} onClick={() => setPose(po.key)}
                className={`px-2.5 py-1 text-xs font-pixel border-2 transition-colors ${pose === po.key ? "border-maple text-maple" : "border-edge text-dim hover:text-maple"}`}>
                {po.label}
              </button>
            ))}
          </div>
        </div>
      ) : (
        /* ── 시뮬레이터 뷰 ── */
        <div className="grid grid-cols-1 lg:grid-cols-[320px_1fr] gap-4">
          {/* 왼쪽: 미리보기 + 착용 목록 */}
          <div>
            <div className="pixel-panel p-4 text-center sticky top-4">
              <div className="h-52 flex items-end justify-center gap-2 bg-[#0d0f14] mb-3 pb-3">
                {(outfit.pets || []).slice(0, 1).map((id, i) => (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img key={`${id}-${i}`} src={petIcon(id)} alt={petName(id)} title={petName(id)} className="w-10 h-10 object-contain" style={{ imageRendering: "pixelated" }} />
                ))}
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {failedPreview === previewUrl ? (
                  <button type="button" onClick={() => setFailedPreview(null)}
                    className="pixel-card min-h-11 px-3 py-2 text-sm text-ink">미리보기 다시 불러오기</button>
                ) : (
                  <img key={previewUrl} src={previewUrl} alt="캐릭터 미리보기" onError={() => setFailedPreview(previewUrl)}
                    className="max-h-44 object-contain" style={{ imageRendering: "pixelated" }} />
                )}
                {(outfit.pets || []).slice(1, 3).map((id, i) => (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img key={`${id}-${i + 1}`} src={petIcon(id)} alt={petName(id)} title={petName(id)} className="w-10 h-10 object-contain" style={{ imageRendering: "pixelated" }} />
                ))}
              </div>
              {(outfit.pets?.length ?? 0) >= 3 && (
                petComboThemes(outfit.pets).length > 0 ? (
                  <p className="text-[10px] text-maple mb-2">
                    {petComboThemes(outfit.pets).map((t) => `${THEME_ICON[t] || "✨"} ${t} 이펙트 발동!`).join(" · ")} — 인게임에서 캐릭터 뒤에 대형 이펙트가 뜹니다
                  </p>
                ) : (
                  <p className="text-[10px] text-dim mb-2">3마리 소환 중 — 같은 테마 조합이 아니라 이펙트는 없어요</p>
                )
              )}
              <div className="flex flex-wrap items-center justify-center gap-1.5 mb-3">
                {POSES.map((po) => (
                  <button key={po.key} onClick={() => setPose(po.key)}
                    className={`px-2 py-1 text-[11px] font-pixel border-2 transition-colors ${pose === po.key ? "border-maple text-maple" : "border-edge text-dim hover:text-maple"}`}>
                    {po.label}
                  </button>
                ))}
              </div>
              <div className="flex flex-wrap items-center justify-center gap-1.5 mb-3">
                {SKINS.map((s) => (
                  <button key={s.id} onClick={() => setOutfit((prev) => ({ ...prev, skin: s.id }))}
                    className={`px-2 py-1 text-[11px] font-pixel border-2 transition-colors ${outfit.skin === s.id ? "border-maple text-maple" : "border-edge text-dim hover:text-maple"}`}>
                    {s.label}
                  </button>
                ))}
              </div>

              {/* 착용 중 */}
              <div className="text-left space-y-1 mb-3 min-h-[60px]">
                {SLOTS.map(({ key, label }) => {
                  const item = outfit[key];
                  return item ? (
                    <div key={key} className="flex items-center gap-1.5 text-xs">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src={item.icon} alt="" className="w-5 h-5 object-contain" onError={hideIconOnError} />
                      <span className="text-dim shrink-0">{label}</span>
                      <span className="flex-1 truncate">{item.name}</span>
                      <button onClick={() => unequip(key)} className="text-dim hover:text-red-500 shrink-0">✕</button>
                    </div>
                  ) : null;
                })}
                {SLOTS.every(({ key }) => !outfit[key]) && (
                  <p className="text-xs text-dim text-center py-3">오른쪽에서 파트를 골라 입혀보세요</p>
                )}
              </div>

              <div className="flex flex-wrap justify-center gap-1.5">
                <button onClick={share} className="pixel-btn px-3 py-1.5 text-xs">{copied ? "복사됨!" : "코디 링크 공유"}</button>
                <button onClick={() => setShowBragForm(!showBragForm)} className="px-3 py-1.5 text-xs font-pixel border-2 border-maple text-maple hover:brightness-110 transition-colors">
                  👑 자랑하기
                </button>
                {Array.from({ length: PRESET_COUNT }, (_, i) => (
                  <button key={i} onClick={() => savePreset(i)}
                    title={presets[i] ? "덮어쓰기" : "저장"}
                    className={`px-2.5 py-1.5 text-xs font-pixel border-2 transition-colors ${presets[i] ? "border-maple text-maple" : "border-edge text-dim hover:text-maple"}`}>
                    {i + 1}
                  </button>
                ))}
              </div>
              <p className="text-[10px] text-dim mt-1.5">숫자 = 프리셋 슬롯 저장 · 2개 이상 저장하면 비교 가능</p>

              {/* 자랑 등록 폼 */}
              {showBragForm && (
                <div className="mt-3 pt-3 border-t border-edge/60 space-y-1.5 text-left">
                  {authState === "anon" && (
                    <p className="text-[10px] text-dim">
                      🔐 <a href="/api/auth/discord/login?next=/codi" className="text-maple underline">디스코드 로그인</a>하면 닉네임이 자동 입력되고 내 코디를 관리할 수 있어요
                    </p>
                  )}
                  <input
                    type="text" value={bragNickname}
                    onChange={(e) => setBragNickname(e.target.value.slice(0, 12))}
                    placeholder="닉네임"
                    className="w-full pixel-input px-2 py-1.5 text-xs"
                  />
                  <input
                    type="text" value={bragTitle}
                    onChange={(e) => setBragTitle(e.target.value.slice(0, 40))}
                    onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && submitBrag()}
                    placeholder="코디 이름 (예: 리스항구 갬성룩)"
                    className="w-full pixel-input px-2 py-1.5 text-xs"
                  />
                  <div className="flex gap-1.5">
                    <button onClick={submitBrag} disabled={bragBusy} className="pixel-btn flex-1 px-3 py-1.5 text-xs disabled:opacity-50">
                      {bragBusy ? "등록 중..." : "갤러리에 등록"}
                    </button>
                    <button onClick={() => setShowBragForm(false)} className="px-3 py-1.5 text-xs text-dim hover:text-maple">취소</button>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* 오른쪽: 파트 선택 */}
          <div>
            <div className="flex flex-wrap gap-1 mb-3">
              {SLOTS.map(({ key, label }) => (
                <button key={key} onClick={() => setActiveSlot(key)}
                  className={`px-3 py-1.5 text-xs font-pixel border-2 transition-colors ${activeSlot === key ? "border-maple text-maple bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)]" : "border-edge text-dim hover:text-maple"}`}>
                  {label}
                </button>
              ))}
              <button onClick={() => setActiveSlot("pet")}
                className={`px-3 py-1.5 text-xs font-pixel border-2 transition-colors ${activeSlot === "pet" ? "border-maple text-maple bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)]" : "border-edge text-dim hover:text-maple"}`}>
                🐾 펫 {(outfit.pets?.length ?? 0) > 0 ? `(${outfit.pets!.length}/3)` : ""}
              </button>
            </div>

            {activeSlot === "pet" && (
              <>
                <p className="text-xs text-dim mb-3">
                  최대 3마리 — 클릭할 때마다 추가되고 <span className="text-ink">같은 펫 중복 소환도 가능</span> (예: 발록×3).
                  해제는 아래 소환 슬롯의 ✕. 메랜 확인 펫 {PETS.length}종.
                  <span className="text-maple"> 같은 테마 아이콘 3마리를 모으면 이펙트 발동!</span>
                </p>
                {(outfit.pets?.length ?? 0) > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 mb-3">
                    <span className="text-[10px] font-pixel text-dim">소환 중:</span>
                    {(outfit.pets || []).map((id, i) => (
                      <button key={`slot-${id}-${i}`} onClick={() => removePetAt(i)}
                        title="클릭하면 해제"
                        className="pixel-badge flex items-center gap-1 text-[10px] border-2 border-maple text-ink hover:text-red-500 px-1.5 py-0.5">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img src={petIcon(id)} alt="" className="w-4 h-4 object-contain" style={{ imageRendering: "pixelated" }} />
                        {petName(id)} ✕
                      </button>
                    ))}
                  </div>
                )}
                <div className="grid grid-cols-4 sm:grid-cols-6 md:grid-cols-8 gap-1.5 mb-4">
                  {PETS.map((p) => {
                    const count = (outfit.pets || []).filter((id) => id === p.id).length;
                    return (
                      <button key={p.id} onClick={() => addPet(p.id)}
                        title={`${p.name}${p.themes?.length ? ` — 테마: ${p.themes.join("·")}` : ""}`}
                        className={`pixel-card relative p-1.5 flex flex-col items-center gap-1 hover:border-maple transition-colors ${count > 0 ? "border-maple" : ""}`}>
                        {count > 0 && (
                          <span className="absolute top-0.5 right-0.5 text-[9px] font-pixel text-maple">×{count}</span>
                        )}
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img src={petIcon(p.id)} alt={p.name} className="w-8 h-8 object-contain" style={{ imageRendering: "pixelated" }} loading="lazy" />
                        <span className="text-[9px] leading-tight text-center text-dim line-clamp-2 w-full">{p.name}</span>
                        <span className="text-[9px] leading-none">{(p.themes || []).map((t) => THEME_ICON[t]).join("")}</span>
                      </button>
                    );
                  })}
                </div>
                <div className="pixel-panel p-4 text-xs text-dim space-y-1.5">
                  <p className="font-pixel text-maple">🐾 멀티펫 알아두기</p>
                  <p>· 2.0부터 <span className="text-ink">최대 3마리 동시 소환</span> — 별도 조건 없이 펫 보유·착용이면 됩니다 (각 30일, 생명의 물로 연장)</p>
                  <p>
                    · <span className="text-ink">테마 이펙트</span>: 같은 테마 펫 3마리를 소환하면 캐릭터 뒤에 대형 이펙트가 뜹니다 (원작 고증) —
                    {" "}🌴정글(고슴도치·원숭이·백호·토끼) · ❄️겨울(루돌프·허스키·펭귄·흰토끼) · 💬수다(고양이·디노·손오공·칠면조·리퍼) · 🍖얌얌(강아지·돼지·팬더) · 👹보스(발록·미니예티·미니카고)
                  </p>
                  <p>· 스탯을 주는 세트 효과는 아닙니다(시각 이펙트) — 실질 이득은 <span className="text-ink">자동버프 슬롯 펫당 1개(최대 3개)</span> · 줍기 처리량 · 펫장비 이속/점프 중첩</p>
                  <p>· 펫장비: 공용(모자류)과 전용(디노보이 등 특정 펫)이 있고, 이동속도·점프력 주문서로 강화합니다</p>
                  <p className="text-[10px]">※ 테마 조합표는 원작(StrategyWiki) 기준 — 메랜 구현은 발록×3(보스 이펙트) 등 커뮤니티 실증 사례 기반이며, 조합별로 안 뜨는 경우 제보 주세요</p>
                </div>
              </>
            )}

            {activeSlot !== "pet" && (
            <>
            <div className="flex items-center gap-1.5 mb-2">
              <span className="text-[10px] font-pixel text-dim shrink-0">성별</span>
              {([["all", "전체"], ["m", "남자"], ["f", "여자"]] as const).map(([key, label]) => (
                <button key={key} onClick={() => setGender(key)}
                  className={`px-2.5 py-1 text-[11px] font-pixel border-2 transition-colors ${gender === key ? "border-maple text-maple bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)]" : "border-edge text-dim hover:text-maple"}`}>
                  {label}
                </button>
              ))}
              {gender !== "all" && (
                <span className="text-[10px] text-dim">공용 장비는 양쪽 모두 표시</span>
              )}
            </div>
            <input
              type="text" value={query}
              onChange={(e) => { setQuery(e.target.value); setPage(1); }}
              placeholder={`${SLOTS.find((s) => s.key === activeSlot)?.label} 검색 (예: 토벤, 검은색)`}
              className="w-full pixel-input px-3 py-2 text-sm mb-3"
            />
            {loadingParts ? (
              <div className="text-center py-10 text-dim text-sm">로딩 중...</div>
            ) : (
              <>
                <div className="grid grid-cols-4 sm:grid-cols-6 md:grid-cols-8 gap-1.5">
                  {parts.map((p) => (
                    <button key={p.id} onClick={() => equip(p)}
                      title={`${p.name}${p.level > 0 ? ` (Lv.${p.level})` : ""}`}
                      className={`pixel-card p-1.5 flex flex-col items-center gap-1 hover:border-maple transition-colors ${outfit[activeSlot]?.id === p.id ? "border-maple" : ""}`}>
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src={p.icon} alt={p.name} className="w-8 h-8 object-contain" loading="lazy" onError={hideIconOnError} />
                      <span className="text-[9px] leading-tight text-center text-dim line-clamp-2 w-full">{p.name}</span>
                    </button>
                  ))}
                </div>
                {total > perPage && (
                  <div className="flex items-center justify-center gap-3 mt-3 text-sm">
                    <button disabled={page <= 1} onClick={() => setPage(page - 1)} className="pixel-btn px-3 py-1 text-xs disabled:opacity-40">이전</button>
                    <span className="text-xs text-dim">{page} / {Math.ceil(total / perPage)}</span>
                    <button disabled={page >= Math.ceil(total / perPage)} onClick={() => setPage(page + 1)} className="pixel-btn px-3 py-1 text-xs disabled:opacity-40">다음</button>
                  </div>
                )}
              </>
            )}
            </>
            )}
          </div>
        </div>
      )}

      {/* 미용실 안내 */}
      <section className="pixel-panel p-5 mt-8">
        <h2 className="font-pixel text-lg font-semibold mb-3">💇 미용실 · 성형 안내</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5 text-sm">
          <div>
            <h3 className="font-pixel text-xs text-maple mb-2">미용실이 있는 마을</h3>
            <ul className="space-y-1 text-dim text-xs">
              <li>헤네시스 — 나탈리 · 브리트니 <span className="text-ink">(염색: 검정·빨강·보라·주황·초록)</span></li>
              <li>커닝시티 — 돈 지오바네 · 안드레아 <span className="text-ink">(염색: 검정·주황·노랑·파랑)</span> · 헤어만 가능</li>
              <li>오르비스 — 미노 · 린스 <span className="text-ink">(염색: 검정·빨강·노랑·초록·파랑)</span></li>
              <li>루디브리엄 — 미유 · 미니 <span className="text-ink">(염색: 검정·주황·노랑·파랑·초록)</span></li>
              <li>무릉 — 루오 할아범 · 리리슈슈</li>
              <li>야시장 · 아리안트 — 헤어샵 있음</li>
            </ul>
            <p className="text-[11px] text-dim mt-2">엘리니아·페리온·엘나스·리스항구에는 미용실이 없습니다.</p>
          </div>
          <div>
            <h3 className="font-pixel text-xs text-maple mb-2">쿠폰 시스템</h3>
            <ul className="space-y-1 text-dim text-xs">
              <li>캐시샵 &gt; 기타 &gt; <span className="text-ink">뷰티샵</span>에서 마을별 쿠폰 구매</li>
              <li><span className="text-ink">일반 쿠폰 = 무작위</span> · <span className="text-ink">고급 쿠폰 = 원하는 스타일 선택</span></li>
              <li>헤어 3,500 MP · 염색 2,000 MP · 성형 2,500 MP</li>
              <li>성형·피부: 헤네시스 · 오르비스 · 루디브리엄 · 야시장 · 무릉 <span className="text-ink">(종류는 전 마을 동일)</span></li>
            </ul>
            <p className="text-[11px] text-dim mt-2">
              ※ 마을별 제공 헤어스타일 목록은 커뮤니티 자료가 이미지 형태뿐이라 수집 중 — 확보되면 헤어 선택 시 마을 배지로 표시할 예정입니다.
            </p>
          </div>
        </div>
      </section>

      <p className="text-[11px] text-dim mt-4">
        ※ 렌더는 원작(GMS v92) 데이터 기준 — 메랜 전용 신규 파트(2026 아이돌·로얄 헤어 등)는 누락될 수 있습니다.
        장비 목록에는 캐시샵 코디를 포함한 전체 외형이 나오며, 일부는 메랜에서 아직 판매/획득이 불가능할 수 있습니다.
        미용실 정보 출처: 메랜DB 2024 스냅샷(mapledb.kr) 맵/NPC 데이터 · 커뮤니티 정리글 (2.0 뷰티샵 개편 기준).
      </p>
    </div>
  );
}

export default function CodiPage() {
  return (
    <Suspense fallback={<div className="text-center py-12 text-dim">로딩 중...</div>}>
      <CodiContent />
    </Suspense>
  );
}
