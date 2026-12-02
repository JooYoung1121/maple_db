"use client";
import { useEffect, useRef, useState } from "react";
import { API, fmt, requestJSON } from "@/lib/huntLedger";

export interface PickedItem { id: number; name: string; name_kr?: string; price?: number | null }
export default function ItemPicker({ onPick, onClose, title }: { title: string; onPick: (item: PickedItem) => void; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<PickedItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { dialog.current?.showModal(); }, []);
  useEffect(() => {
    const controller = new AbortController();
    setItems([]); setError("");
    if (!query.trim()) { setLoading(false); return; }
    setLoading(true);
    const timer = setTimeout(() => {
      requestJSON<{ items: PickedItem[] }>(`/api/items?q=${encodeURIComponent(query.trim())}&per_page=30`, { signal: controller.signal })
        .then(data => { if (!controller.signal.aborted) setItems(data.items); })
        .catch(e => { if (!controller.signal.aborted) setError(e.message); })
        .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    }, 250);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [query]);
  return <dialog ref={dialog} onCancel={onClose} onClick={e => { if (e.target === e.currentTarget) onClose(); }} className="m-auto w-[min(94vw,600px)] max-h-[85vh] overflow-y-auto border-2 border-edge bg-surface p-5 text-ink backdrop:bg-black/60" aria-labelledby="item-picker-title">
    <div className="mb-4 flex items-center justify-between"><h3 id="item-picker-title" className="font-pixel">{title}</h3><button type="button" className="pixel-btn px-3 py-1" onClick={onClose} aria-label="아이템 선택 닫기">닫기</button></div>
    <input autoFocus aria-label="아이템 이름 검색" className="pixel-input w-full px-3 py-2" value={query} onChange={e => setQuery(e.target.value)} placeholder="순록의 우유, 마나 엘릭서, 주문서…" />
    <div className="my-3 flex flex-wrap gap-2">{["순록의 우유", "마나 엘릭서", "파워 엘릭서", "주문서"].map(name => <button key={name} className="pixel-btn px-2 py-1 text-xs" onClick={() => setQuery(name)}>{name}</button>)}</div>
    <p aria-live="polite" className="my-3 text-sm text-dim">{error || (loading ? "아이템을 찾고 있어요…" : !query ? "이름을 검색하거나 자주 쓰는 아이템을 눌러 주세요." : !items.length ? "검색 결과가 없습니다. 이름을 짧게 입력해 보세요." : `${items.length}개 표시 · 아이템을 누르면 추가됩니다.`)}</p>
    <div className="grid gap-2 sm:grid-cols-2">{items.map(item => <button key={item.id} onClick={() => { onPick({ ...item, name: item.name_kr || item.name }); onClose(); }} className="pixel-card flex items-center gap-3 p-3 text-left">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={`${API}/api/icon/item/${item.id}`} width={32} height={32} alt="" loading="lazy" />
      <span className="min-w-0 text-sm"><span className="block">{item.name_kr || item.name}</span><span className="text-xs text-dim">상점가 {item.price == null ? "미확인" : `${fmt(item.price)} 메소`}</span></span>
    </button>)}</div>
  </dialog>;
}
