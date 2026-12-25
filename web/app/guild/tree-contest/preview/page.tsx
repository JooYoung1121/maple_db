"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { getItems } from "@/lib/api";
import type { Item } from "@/lib/types";
import {
  contestApi,
  itemIconUrl,
  LAYOUT_MAX_ITEMS,
  type ContestMe,
  type LayoutItem,
  type TeamLayout,
  type TreeLayout,
} from "@/lib/treeContest";
import { ContestHeader, ErrorText, GuideHint } from "../Shared";
import { TeamBoard } from "../TeamBoard";
import OriginalBadge from "@/components/OriginalBadge";

// 트리 배치 미리보기 — 게임에서 아이템을 드롭해 꾸미기 전에 위치를 맞춰 보는 도구.
// 배치는 이 기기(localStorage)에 자동 저장되고, 팀원이면 팀 공유 배치로 저장·불러오기를 할 수 있다.

const STORAGE_KEY = "tree-contest-preview-v1";
type Inv = "all" | "equip" | "use" | "setup" | "etc" | "letter";
// 메이플 인벤토리 탭 = 아이템 ID 앞자리(1 장비 · 2 소비 · 3 설치 · 4 기타). 게임에서 떨어뜨릴 수 있는 건 전부 고를 수 있다.
const INV_TABS: { key: Inv; label: string }[] = [
  { key: "all", label: "전체" },
  { key: "equip", label: "장비" },
  { key: "use", label: "소비" },
  { key: "setup", label: "설치" },
  { key: "etc", label: "기타" },
  { key: "letter", label: "글자" },
];
// 알파벳 · 숫자 — 원작 설치 아이템(3990000~3991051). 메랜 도감에는 없어서 "메랜 도감에 있는 것만"을 켜면 검색 API로 안 나온다.
// 메랜은 이벤트에서 몬스터가 알파벳을 드롭했다(maple.land 2025-01-24 · 2026-01-23 이벤트 공지). 메랜 것과 색·모양이 같은지는 미확인.
type Prop = Pick<Item, "id" | "name" | "in_mapleland"> & { name_kr?: string | null };
const LETTERS: Prop[] = [["빨간색", 3991000, 3990000], ["초록색", 3991026, 3990010]].flatMap(([color, alpha, digit]) => [
  ...Array.from("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (c, i) => ({ id: Number(alpha) + i, name: `${color} 알파벳 ${c}` })),
  ...Array.from("1234567890", (c, i) => ({ id: Number(digit) + i, name: `${color} 숫자 ${c}` })),
]).concat([
  { id: 3990020, name: "빨간색 더하기" }, { id: 3990021, name: "빨간색 빼기" },
  { id: 3990022, name: "초록색 더하기" }, { id: 3990023, name: "초록색 빼기" },
]);
/** "알파벳" · "빨간색 A" · "7" 처럼 띄어쓴 말이 모두 들어간 글자를 찾는다. 한 글자(A · 7)는 그 글자만 */
const findLetters = (text: string) => {
  const words = text.toUpperCase().split(/\s+/).filter(Boolean);
  return LETTERS.filter((l) => words.every((w) => (/^[A-Z0-9]$/.test(w) ? l.name.endsWith(` ${w}`) : l.name.includes(w))));
};
// 글자는 메랜 이벤트에서 나온 적이 있어 "원작" 표시 대신 따로 안내한다
const LETTER_IDS = new Set(LETTERS.map((l) => l.id));
const isOriginal = (it: Prop) => it.in_mapleland === false && !LETTER_IDS.has(it.id);
const PAGE_SIZE = 40;
const SUGGEST = ["알파벳", "트리", "선물", "루돌프", "눈사람", "눈송이", "사탕", "케이크", "하트", "별", "방울", "전구"];

// 배경: 실제 게임 맵 「크리스마스의 언덕」. 만드는 법은 scripts/build_tree_contest_bg.py.
// 크리스마스의 언덕은 방이 15개이고 방마다 모양이 다르다. 리본 · 전구 트리(세로)는 트리만 크게 잘라 낸 것.
// w·h = PNG 크기이자 무대 비율, icon = 크기 1일 때 무대 너비의 몇 %인지, tree = 트리가 차지하는 자리(%).
// 배경을 바꾸면 tree 를 기준으로 장식을 옮겨서 트리 위 같은 자리에 붙어 있게 한다.
const round2 = (v: number) => Math.round(v * 100) / 100;
type Rect = { x: number; y: number; w: number; h: number };
type Background = { key: TreeLayout["bg"]; label: string; src: string | null; w: number; h: number; icon: number; tree: Rect };
const PORTRAIT = { w: 900, h: 1200, icon: 8 };
const BULB_TREE: Rect = { x: 8.4, y: 17, w: 78.6, h: 57.4 };
// [방, 그림 너비, 큰 트리 x · y · w · h(%)] — 스크립트가 출력한 값. 11번 방은 먼저 만든 "map"(저장된 배치가 쓰는 키)이다.
const ROOM_H = 949;
const ROOMS: [number, number, number, number, number, number][] = [
  [1, 1456, 26.3, 15.8, 45.0, 67.2],
  [2, 1573, 39.2, 10.9, 41.6, 67.2],
  [3, 1418, 25.1, 13.0, 46.2, 67.2],
  [4, 1456, 26.3, 13.0, 45.0, 67.2],
  [5, 1456, 34.4, 10.9, 45.0, 67.2],
  [6, 1575, 33.8, 25.4, 35.1, 63.5],
  [7, 1652, 20.5, 25.4, 33.4, 63.5],
  [8, 1529, 22.4, 25.5, 36.1, 63.5],
  [9, 1569, 35.1, 25.3, 35.2, 63.5],
  [10, 1452, 40.7, 25.5, 38.0, 63.5],
  [12, 1652, 36.6, 10.9, 39.6, 67.2],
  [13, 992, 29.7, 10.9, 66.0, 67.2],
  [14, 1685, 38.2, 10.9, 38.8, 67.2],
  [15, 1768, 34.2, 10.9, 37.0, 67.2],
];
const ROOM_KEYS: { n: number; key: TreeLayout["bg"] }[] = Array.from({ length: 15 }, (_, i) => ({ n: i + 1, key: i === 10 ? "map" : `room${i + 1}` }));
const BACKGROUNDS: Background[] = [
  { key: "map", label: "11번 방", src: "/tree-contest/bg-map.webp", w: 1800, h: 949, icon: 3.7, tree: { x: 38.5, y: 10.9, w: 36.4, h: 67.2 } },
  ...ROOMS.map(([n, w, x, y, tw, th]): Background => ({
    key: `room${n}`, label: `${n}번 방`, src: `/tree-contest/rooms/${n}.webp`, w, h: ROOM_H, icon: round2((3.7 * 1800) / w), tree: { x, y, w: tw, h: th },
  })),
  { key: "tree", label: "리본 트리", src: "/tree-contest/bg-ribbon.webp?v=2", ...PORTRAIT, tree: { x: 9, y: 7.9, w: 80.5, h: 55 } },
  { key: "bulb", label: "전구 트리", src: "/tree-contest/bg-bulb.webp?v=2", ...PORTRAIT, tree: BULB_TREE },
  { key: "plain", label: "빈 배경", src: null, ...PORTRAIT, tree: BULB_TREE },
];
const CLOSEUPS = BACKGROUNDS.filter((b) => b.key === "tree" || b.key === "bulb" || b.key === "plain");
const bgOf = (key: TreeLayout["bg"]) => BACKGROUNDS.find((b) => b.key === key) ?? BACKGROUNDS[0];
const isWide = (b: Background) => b.w > b.h;
/** 트리 위 같은 자리로 옮긴다. 새 배경 밖으로 나가는 장식도 값은 그대로 둬서, 되돌리면 원래 자리로 온다 */
const moveToBg = (items: LayoutItem[], from: Rect, to: Rect) =>
  items.map((it) => ({
    ...it,
    x: round2(to.x + ((it.x - from.x) / from.w) * to.w),
    y: round2(to.y + ((it.y - from.y) / from.h) * to.h),
  }));

const EMPTY: TreeLayout = { bg: "map", items: [] };
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(src));
    img.src = src;
  });
}

export default function TreePreviewPage() {
  const [layout, setLayout] = useState<TreeLayout>(EMPTY);
  const [loaded, setLoaded] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);
  const [customBg, setCustomBg] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Prop[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [inv, setInv] = useState<Inv>("all");
  const [catalogOnly, setCatalogOnly] = useState(false); // 끄면 메랜 도감에 없는 원작 아이템(의자 · 장식 등)까지 찾는다
  const [found, setFound] = useState<{ q: string; inv: Inv; page: number; total: number } | null>(null);
  const [me, setMe] = useState<ContestMe | null>(null);
  const [team, setTeam] = useState<TeamLayout | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const drag = useRef<{ idx: number; dx: number; dy: number } | null>(null);

  // 이 기기에 저장된 배치 불러오기
  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as TreeLayout;
        // 아직 아무것도 안 놓았으면 저장된 배경 대신 기본 배경(실제 맵)으로 시작한다
        if (parsed && Array.isArray(parsed.items) && parsed.items.length) {
          setLayout({ bg: BACKGROUNDS.some((b) => b.key === parsed.bg) ? parsed.bg : "tree", items: parsed.items });
        }
      }
    } catch { /* 저장 불가 환경 */ }
    setLoaded(true);
  }, []);
  useEffect(() => {
    if (!loaded) return;
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(layout)); } catch { /* 저장 불가 환경 */ }
  }, [layout, loaded]);

  // 휴대폰에서 가로 배경은 옆으로 밀어서 본다 — 트리가 가운데 오게 맞춰 둔다
  useEffect(() => {
    const box = scrollRef.current;
    if (!box) return;
    const { tree } = bgOf(layout.bg);
    box.scrollLeft = (box.scrollWidth * (tree.x + tree.w / 2)) / 100 - box.clientWidth / 2;
  }, [layout.bg, loaded]);

  // 모바일은 도구가 트리 아래에 있어서, 바뀐 모습이 보이도록 트리로 올려 준다
  const showStage = () => {
    if (window.matchMedia("(max-width: 767px)").matches) {
      scrollRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  };

  const changeBg = (key: TreeLayout["bg"]) => {
    showStage();
    setCustomBg(null);
    const items = moveToBg(layout.items, bgOf(layout.bg).tree, bgOf(key).tree);
    setLayout({ bg: key, items });
    const outside = items.filter((it) => it.x < 0 || it.x > 100 || it.y < 0 || it.y > 100).length;
    setMsg(outside ? `장식 ${outside}개는 이 배경 밖에 있어서 안 보여요. 이전 배경으로 돌아가면 다시 보여요.` : null);
  };

  // 팀원이면 팀 공유 배치 정보
  const loadTeam = useCallback(async () => {
    try {
      const ov = await contestApi.overview();
      setMe(ov.me);
      setTeam(ov.me.team ? await contestApi.layout() : null);
    } catch { /* 로그인 전 · 오프라인이어도 도구는 쓸 수 있다 */ }
  }, []);
  useEffect(() => { loadTeam(); }, [loadTeam]);

  useEffect(() => () => { if (customBg) URL.revokeObjectURL(customBg); }, [customBg]);

  const updateItem = (idx: number, patch: Partial<LayoutItem>) =>
    setLayout((l) => ({ ...l, items: l.items.map((it, i) => (i === idx ? { ...it, ...patch } : it)) }));

  const addItem = (item: Prop) => {
    if (layout.items.length >= LAYOUT_MAX_ITEMS) {
      setError(`장식은 ${LAYOUT_MAX_ITEMS}개까지 놓을 수 있어요.`);
      return;
    }
    const { tree } = bgOf(layout.bg);
    const spot = (start: number, size: number, at: number) => round2(start + size * (at + (Math.random() - 0.5) * 0.25));
    const name = item.name_kr || item.name;
    setSelected(layout.items.length);
    setLayout((l) => ({ ...l, items: [...l.items, { id: item.id, name, x: spot(tree.x, tree.w, 0.5), y: spot(tree.y, tree.h, 0.55), s: 1 }] }));
    setMsg(`'${name}'을(를) 트리에 놓았어요. ${isOriginal(item) ? "메랜 도감에 없는 원작 아이템이라 메랜에 없을 수 있어요. 게임에서 확인해 주세요." : "끌어서 자리를 잡아 주세요."}`);
    showStage();
  };

  const removeSelected = () => {
    if (selected === null) return;
    setLayout((l) => ({ ...l, items: l.items.filter((_, i) => i !== selected) }));
    setSelected(null);
  };

  const duplicateSelected = () => {
    if (selected === null) return;
    setLayout((l) => {
      const src = l.items[selected];
      if (!src || l.items.length >= LAYOUT_MAX_ITEMS) return l;
      setSelected(l.items.length);
      return { ...l, items: [...l.items, { ...src, x: clamp(src.x + 4, 0, 100), y: clamp(src.y + 4, 0, 100) }] };
    });
  };

  const bringToFront = () => {
    if (selected === null) return;
    setLayout((l) => {
      const src = l.items[selected];
      if (!src) return l;
      setSelected(l.items.length - 1);
      return { ...l, items: [...l.items.filter((_, i) => i !== selected), src] };
    });
  };

  /** 검색어가 없으면 고른 탭의 아이템을 차례로 둘러본다. more = 다음 페이지 이어 붙이기 */
  const search = async (q: string, tab: Inv = inv, more = false, only = catalogOnly) => {
    const text = q.trim();
    setQuery(q);
    setInv(tab);
    if (!text && tab === "all") { setResults(null); setFound(null); return; }
    if (tab === "letter") {
      const letters = findLetters(text);
      setError(null);
      setResults(letters);
      setFound({ q: text, inv: tab, page: 1, total: letters.length });
      return;
    }
    // 전체 · 설치 탭에서 검색하면 글자도 맨 앞에 함께 보여 준다
    const letters = text && (tab === "all" || tab === "setup") ? findLetters(text) : [];
    const page = more && found ? found.page + 1 : 1;
    setSearching(!more);
    setError(null);
    try {
      const res = await getItems({ q: text || undefined, inv: tab === "all" ? undefined : tab, per_page: PAGE_SIZE, page, mapleland_only: only });
      setResults((prev) => {
        const head = more && prev ? prev : letters;
        const seen = new Set(head.map((i) => i.id));
        return [...head, ...res.items.filter((i) => !seen.has(i.id))];
      });
      // 도감 밖까지 찾을 때는 글자도 검색 결과에 이미 들어 있다
      setFound({ q: text, inv: tab, page, total: only ? res.total + letters.length : res.total });
    } catch {
      setError("아이템 검색에 실패했어요. 잠시 뒤 다시 해 주세요.");
    } finally {
      setSearching(false);
    }
  };

  // 끌어서 옮기기 (마우스 · 터치 공통)
  const pointFromEvent = (e: React.PointerEvent) => {
    const r = stageRef.current!.getBoundingClientRect();
    return { x: ((e.clientX - r.left) / r.width) * 100, y: ((e.clientY - r.top) / r.height) * 100 };
  };
  const onItemDown = (e: React.PointerEvent<HTMLButtonElement>, idx: number) => {
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    const p = pointFromEvent(e);
    const it = layout.items[idx];
    drag.current = { idx, dx: p.x - it.x, dy: p.y - it.y };
    setSelected(idx);
  };
  const onItemMove = (e: React.PointerEvent<HTMLButtonElement>) => {
    const d = drag.current;
    if (!d) return;
    const p = pointFromEvent(e);
    updateItem(d.idx, { x: Math.round(clamp(p.x - d.dx, 0, 100) * 100) / 100, y: Math.round(clamp(p.y - d.dy, 0, 100) * 100) / 100 });
  };
  const onItemUp = () => { drag.current = null; };
  const onItemKey = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    const it = layout.items[idx];
    const step = e.shiftKey ? 5 : 1;
    const moves: Record<string, [number, number]> = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
    if (moves[e.key]) {
      e.preventDefault();
      updateItem(idx, { x: clamp(it.x + moves[e.key][0], 0, 100), y: clamp(it.y + moves[e.key][1], 0, 100) });
    } else if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      removeSelected();
    }
  };

  const pickBg = (file: File | undefined) => {
    if (!file) return;
    setCustomBg(URL.createObjectURL(file));
  };

  const saveTeam = async () => {
    if (!window.confirm("팀원 모두가 보는 팀 배치를 지금 화면으로 바꿀까요?")) return;
    setError(null);
    try {
      setTeam(await contestApi.saveLayout(layout));
      setMsg("팀 배치에 저장했어요. 팀원이 이 페이지에서 불러올 수 있어요.");
    } catch (e) {
      setError(String((e as Error).message));
    }
  };

  const loadTeamLayout = async () => {
    setError(null);
    try {
      const t = await contestApi.layout();
      setTeam(t);
      if (!t.layout) {
        setMsg("아직 팀에 저장된 배치가 없어요.");
        return;
      }
      if (layout.items.length && !window.confirm("지금 화면의 배치를 팀 배치로 바꿀까요?")) return;
      setLayout(t.layout);
      setSelected(null);
      setMsg(`${t.updated_by ?? "팀원"}님이 저장한 팀 배치를 불러왔어요.`);
    } catch (e) {
      setError(String((e as Error).message));
    }
  };

  const exportPng = async () => {
    setError(null);
    const { src, w: outW, h: outH, icon } = bgOf(layout.bg);
    const canvas = document.createElement("canvas");
    canvas.width = outW;
    canvas.height = outH;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.imageSmoothingEnabled = false;
    try {
      if (customBg) {
        const bg = await loadImage(customBg);
        const scale = Math.max(outW / bg.naturalWidth, outH / bg.naturalHeight);
        const w = bg.naturalWidth * scale;
        const h = bg.naturalHeight * scale;
        ctx.drawImage(bg, (outW - w) / 2, (outH - h) / 2, w, h);
      } else if (src) {
        ctx.drawImage(await loadImage(src), 0, 0, outW, outH);
      } else {
        ctx.fillStyle = "#1d1814";
        ctx.fillRect(0, 0, outW, outH);
      }
    } catch {
      setError("배경을 불러오지 못했어요.");
      return;
    }
    let missing = 0;
    for (const it of layout.items) {
      try {
        const img = await loadImage(itemIconUrl(it.id));
        const w = (outW * icon * it.s) / 100;
        const h = (w * img.naturalHeight) / img.naturalWidth;
        ctx.drawImage(img, (it.x / 100) * outW - w / 2, (it.y / 100) * outH - h / 2, w, h);
      } catch {
        missing += 1;
      }
    }
    canvas.toBlob((blob) => {
      if (!blob) {
        setError("이미지로 저장하지 못했어요. 화면을 캡처해 주세요.");
        return;
      }
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "tree-preview.png";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      setMsg(missing ? `PNG로 저장했어요. 아이콘 ${missing}개는 불러오지 못해 빠졌어요.` : "PNG로 저장했어요.");
    }, "image/png");
  };

  const sel = selected !== null ? layout.items[selected] : null;
  const stage = bgOf(layout.bg);
  const bgSrc = customBg ?? stage.src;

  return (
    <div className="max-w-5xl mx-auto">
      <ContestHeader active="preview" />
      <GuideHint />

      <div className="pixel-panel p-4 mb-4 text-sm text-dim leading-relaxed">
        🎨 게임에서는 루디가 파는 장식이나 내 아이템을 트리 앞에 <span className="text-ink font-semibold">드롭해서</span> 꾸며요.
        드롭하기 전에 어떤 아이템을 어디에 놓을지 여기서 먼저 맞춰 보세요.
        <span className="block mt-1 text-xs">
          이 화면은 계획용이에요. 콘테스트 제출 이미지는 게임에서 꾸민 트리 스크린샷으로 올립니다.
        </span>
      </div>

      <div className="grid gap-4 grid-cols-[minmax(0,1fr)] md:grid-cols-[minmax(0,1fr)_340px]">
        {/* 무대 */}
        <div>
          <div className={`mx-auto w-full ${isWide(stage) ? "" : "max-w-md"}`}>
            <div ref={scrollRef} className="overflow-x-auto rounded border border-edge">
            <div
              ref={stageRef}
              className={`relative overflow-hidden bg-surface select-none ${isWide(stage) ? "w-[var(--stage-w)] min-w-full md:w-full" : "w-full"}`}
              style={{ aspectRatio: `${stage.w} / ${stage.h}`, "--stage-w": `${stage.w * 0.4}px` } as React.CSSProperties}
              onPointerDown={(e) => { if (e.target === e.currentTarget || (e.target as HTMLElement).dataset.bg) setSelected(null); }}
            >
              {bgSrc && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={bgSrc} alt="" data-bg="1" draggable={false} className="absolute inset-0 w-full h-full object-cover" />
              )}
              {layout.items.map((it, i) => (
                <button
                  key={i}
                  type="button"
                  onPointerDown={(e) => onItemDown(e, i)}
                  onPointerMove={onItemMove}
                  onPointerUp={onItemUp}
                  onPointerCancel={onItemUp}
                  onKeyDown={(e) => onItemKey(e, i)}
                  onFocus={() => setSelected(i)}
                  aria-label={`${it.name || "장식"} (끌어서 옮기기)`}
                  title={it.name}
                  className={`absolute touch-none cursor-grab active:cursor-grabbing ${selected === i ? "ring-2 ring-maple rounded-sm" : ""}`}
                  style={{ left: `${it.x}%`, top: `${it.y}%`, width: `${stage.icon * it.s}%`, transform: "translate(-50%, -50%)" }}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={itemIconUrl(it.id)} alt="" draggable={false} className="w-full h-auto pointer-events-none [image-rendering:pixelated]" />
                </button>
              ))}
              {layout.items.length === 0 && (
                <p
                  className="absolute bottom-3 w-[300px] max-w-full -translate-x-1/2 text-center text-xs text-white pointer-events-none [text-shadow:0_0_4px_#000,0_0_4px_#000]"
                  style={{ left: `${stage.tree.x + stage.tree.w / 2}%` }}
                >
                  오른쪽(모바일은 아래)에서 아이템을 검색해 눌러 보세요
                </p>
              )}
            </div>
            </div>
            {isWide(stage) && <p className="text-xs text-dim mt-1 md:hidden">↔ 배경을 옆으로 밀면 맵 전체를 볼 수 있어요.</p>}

            {/* 선택한 장식 도구 */}
            <div className="pixel-panel p-3 mt-3 text-sm">
              {sel ? (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-ink font-semibold mr-auto truncate max-w-[10rem]">{sel.name || "장식"}</span>
                  <button onClick={() => updateItem(selected!, { s: clamp(Math.round((sel.s - 0.25) * 100) / 100, 0.5, 4) })} className="pixel-btn px-3 py-1.5 text-sm" aria-label="작게">－</button>
                  <span className="text-xs text-dim w-10 text-center">×{sel.s}</span>
                  <button onClick={() => updateItem(selected!, { s: clamp(Math.round((sel.s + 0.25) * 100) / 100, 0.5, 4) })} className="pixel-btn px-3 py-1.5 text-sm" aria-label="크게">＋</button>
                  <button onClick={duplicateSelected} className="pixel-btn px-3 py-1.5 text-sm">복제</button>
                  <button onClick={bringToFront} className="pixel-btn px-3 py-1.5 text-sm">맨 앞</button>
                  <button onClick={removeSelected} className="pixel-btn px-3 py-1.5 text-sm">삭제</button>
                </div>
              ) : (
                <p className="text-xs text-dim">장식을 누르면 크기 조절 · 복제 · 삭제를 할 수 있어요. 끌어서 옮기고, 키보드 방향키로도 움직여요.</p>
              )}
            </div>
            <div aria-live="polite">
              {msg && <p className="text-xs text-maple mt-2">{msg}</p>}
              <ErrorText text={error} />
            </div>
          </div>
        </div>

        {/* 도구 */}
        <div className="space-y-4">
          <div className="pixel-panel p-4">
            <h2 className="font-pixel font-bold mb-1">🔍 아이템 고르기</h2>
            <p className="text-xs text-dim mb-2">장비 · 소비 · 설치 · 기타 아이템 전부 놓을 수 있어요. 탭을 누르면 검색 없이 둘러볼 수 있어요.</p>
            <div className="flex flex-wrap gap-1.5 mb-2">
              {INV_TABS.map((t) => (
                <button
                  key={t.key}
                  onClick={() => search(query, t.key)}
                  className={`pixel-btn px-2.5 py-1 text-xs ${inv === t.key ? "" : "opacity-60"}`}
                >
                  {t.label}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && search(query)}
                placeholder="아이템 이름 (예: 선물, 엘릭서, 의자)"
                className="pixel-input px-3 py-2 text-sm flex-1 min-w-0"
              />
              <button onClick={() => search(query)} className="pixel-btn px-3 py-2 text-sm shrink-0">검색</button>
            </div>
            <label className="flex items-start gap-1.5 mt-2 text-xs text-dim cursor-pointer">
              <input
                type="checkbox"
                checked={catalogOnly}
                onChange={(e) => { setCatalogOnly(e.target.checked); search(query, inv, false, e.target.checked); }}
                className="mt-0.5"
              />
              <span>메랜 도감에 있는 아이템만 보기 — 끄면 원작 아이템(의자 · 장식 등)도 뒤쪽에 나와요. <OriginalBadge /> 표시는 메랜에 없을 수 있으니 게임에서 확인해 주세요.</span>
            </label>
            <div className="flex flex-wrap gap-1.5 mt-2">
              {SUGGEST.map((w) => (
                <button key={w} onClick={() => search(w)} className="pixel-card px-2 py-0.5 text-xs hover:text-maple">{w}</button>
              ))}
            </div>
            <div className="mt-3">
              {searching ? (
                <p className="text-xs text-dim">찾는 중…</p>
              ) : results === null ? (
                <p className="text-xs text-dim">드롭할 아이템 이름을 검색하거나, 위 탭에서 종류를 골라 둘러보세요.</p>
              ) : results.length === 0 ? (
                <p className="text-xs text-dim">찾은 아이템이 없어요.</p>
              ) : (
                <>
                {results.some((r) => r.id >= 3990000 && r.id <= 3991051) && (
                  <p className="text-xs text-dim mb-1.5">알파벳 · 숫자는 원작 그림이에요. 메랜에서는 이벤트 때 얻을 수 있었으니, 가지고 있는지 게임에서 먼저 확인해 주세요.</p>
                )}
                {found && <p className="text-xs text-dim mb-1.5">{found.total.toLocaleString()}개 중 {results.length}개</p>}
                <div className="grid grid-cols-5 sm:grid-cols-6 md:grid-cols-5 gap-1.5 max-h-72 overflow-y-auto">
                  {results.map((it) => (
                    <button
                      key={it.id}
                      onClick={() => addItem(it)}
                      title={`${it.name_kr || it.name} 놓기${isOriginal(it) ? " (원작 — 메랜에 없을 수 있음)" : ""}`}
                      className="relative pixel-card aspect-square flex items-center justify-center p-1 hover:ring-2 hover:ring-maple"
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={itemIconUrl(it.id)}
                        alt={it.name_kr || it.name}
                        loading="lazy"
                        onError={(e) => { (e.currentTarget.parentElement as HTMLElement).style.display = "none"; }}
                        className="max-w-full max-h-full [image-rendering:pixelated]"
                      />
                      {isOriginal(it) && <OriginalBadge className="absolute bottom-0 right-0" />}
                    </button>
                  ))}
                  {found && found.inv !== "letter" && found.page * PAGE_SIZE < found.total && (
                    <button
                      onClick={() => search(found.q, found.inv, true)}
                      className="pixel-card col-span-full py-1.5 text-xs hover:text-maple"
                    >
                      더 보기
                    </button>
                  )}
                </div>
                </>
              )}
            </div>
          </div>

          <div className="pixel-panel p-4 text-sm space-y-3">
            <h2 className="font-pixel font-bold">🖼️ 배경</h2>
            <p className="text-xs text-dim">「크리스마스의 언덕」은 방이 15개이고 방마다 모양이 달라요. 우리 팀 방과 똑같이 생긴 그림을 골라 주세요.</p>
            <div className="grid grid-cols-3 gap-1.5">
              {ROOM_KEYS.map(({ n, key }) => {
                const on = !customBg && layout.bg === key;
                return (
                  <button
                    key={key}
                    onClick={() => changeBg(key)}
                    aria-pressed={on}
                    aria-label={`${n}번 방`}
                    className={`relative overflow-hidden rounded border ${on ? "border-maple ring-2 ring-maple" : "border-edge hover:border-maple"}`}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={`/tree-contest/rooms/${n}-s.webp`} alt="" loading="lazy" className="block aspect-[9/5] w-full bg-black object-contain" />
                    <span className="absolute left-0 top-0 rounded-br bg-black/75 px-1.5 text-xs font-bold text-white">{n}</span>
                  </button>
                );
              })}
            </div>
            <div className="flex flex-wrap gap-2">
              {CLOSEUPS.map((b) => (
                <button
                  key={b.key}
                  onClick={() => changeBg(b.key)}
                  className={`pixel-btn px-3 py-1.5 text-sm ${!customBg && layout.bg === b.key ? "" : "opacity-60"}`}
                >
                  {b.label}
                </button>
              ))}
              <label className={`pixel-btn px-3 py-1.5 text-sm cursor-pointer ${customBg ? "" : "opacity-60"}`}>
                내 스크린샷
                <input type="file" accept="image/*" className="hidden" onChange={(e) => pickBg(e.target.files?.[0])} />
              </label>
            </div>
            <p className="text-xs text-dim">번호는 원작 맵 순서라 게임에서 부르는 번호와 다를 수 있으니 모양으로 찾아 주세요. 11번 · 15번 방은 메랜 화면과 맞춰 봤고, 나머지는 원작 자료로 만들어 조금 다를 수 있어요. 리본 · 전구 트리는 트리만 크게 본 거예요. 배경을 바꿔도 장식은 트리 위 같은 자리에 붙어 있어요. 우리가 꾸밀 트리를 직접 찍은 스크린샷을 깔 수도 있어요(이 기기에서만 보이고 서버에 올라가지 않아요).</p>
          </div>

          <div className="pixel-panel p-4 text-sm space-y-3">
            <h2 className="font-pixel font-bold">💾 저장 · 공유</h2>
            <p className="text-xs text-dim">배치는 이 기기에 자동 저장돼요.</p>
            <div className="flex flex-wrap gap-2">
              <button onClick={exportPng} className="pixel-btn px-3 py-1.5 text-sm">PNG로 저장</button>
              <button
                onClick={() => { if (window.confirm("놓은 장식을 모두 지울까요?")) { setLayout((l) => ({ ...l, items: [] })); setSelected(null); } }}
                className="pixel-btn px-3 py-1.5 text-sm"
              >
                전체 지우기
              </button>
            </div>
            {me?.team ? (
              <div className="border-t border-edge/60 pt-3 space-y-2">
                <p className="text-xs text-dim">
                  👥 <span className="text-ink font-semibold">{me.team.name}</span> 팀원끼리 배치를 공유해요. 다른 팀은 볼 수 없어요.
                  {team?.updated_at && <> 마지막 저장: {team.updated_by} · {team.updated_at.slice(5, 16)}</>}
                </p>
                <div className="flex flex-wrap gap-2">
                  <button onClick={saveTeam} className="pixel-btn px-3 py-1.5 text-sm">팀에 저장</button>
                  <button onClick={loadTeamLayout} className="pixel-btn px-3 py-1.5 text-sm">팀 배치 불러오기</button>
                </div>
                {customBg && <p className="text-xs text-dim">내 스크린샷 배경은 팀에 공유되지 않고, 장식 위치만 공유돼요.</p>}
              </div>
            ) : (
              <p className="text-xs text-dim border-t border-edge/60 pt-3">
                팀에 들어가면 팀원끼리 배치를 저장하고 불러올 수 있어요.{" "}
                <Link href="/guild/tree-contest/team" className="text-maple underline">참가자 공간</Link>
              </p>
            )}
          </div>
          {me?.team && <TeamBoard api={contestApi} compact />}
        </div>
      </div>
    </div>
  );
}
