"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { API, blankHunt, calculateHunt, clockText, elapsedSeconds, fmt, HuntData, SavedHunt, requestJSON, validateHunt, isHuntData, normalizeHunt, pickedMeso } from "@/lib/huntLedger";
import { EXP_TABLE } from "@/lib/expTable";
import { JOB_TREE } from "@/lib/jobs";
import ItemPicker, { PickedItem } from "./ItemPicker";
import HuntSummary from "./HuntSummary";

const DRAFT_KEY = "maple.hunt.draft.v1";
const HISTORY_KEY = "maple.hunt.history.v1";
const JOBS = Array.from(new Set(["초보자", ...Object.values(JOB_TREE).flatMap(t => Object.values(t).flat()), "배틀메이지"]));
type LocalRecord = { data: HuntData; saved_at: string; cloud_id: number | null };
type User = { id: number; display_name: string };

function NumberField({ label, value, onChange, hint, max = 100_000_000_000 }: { label: string; value: number; onChange: (n: number) => void; hint?: string; max?: number }) {
  return <label className="block min-w-0 text-xs text-dim">{label}
    <input type="number" inputMode="numeric" min={0} max={max} step={1} value={value === 0 ? "" : value} placeholder="0" onChange={e => onChange(e.target.value === "" ? 0 : Number(e.target.value))} className="pixel-input mt-1 w-full min-w-0 px-2 py-2 text-sm text-ink" />
    {hint && <span className="mt-1 block text-[11px]">{hint}</span>}
  </label>;
}

function ItemLabel({ id, name }: { id: number; name: string }) {
  return <span className="flex items-center gap-2 text-sm font-semibold">
    {/* eslint-disable-next-line @next/next/no-img-element */}
    <img src={`${API}/api/icon/item/${id}`} width={28} height={28} alt="" loading="lazy" />{name}
  </span>;
}

export default function HuntLedger() {
  const [data, setData] = useState<HuntData | null>(null);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [targetMinutes, setTargetMinutes] = useState(60);
  const [ready, setReady] = useState(false);
  const [readOnly, setReadOnly] = useState(false);
  const [cloudId, setCloudId] = useState<number | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [loginEnabled, setLoginEnabled] = useState(false);
  const [history, setHistory] = useState<LocalRecord[]>([]);
  const [picker, setPicker] = useState<"potion" | "loot" | null>(null);
  const [message, setMessage] = useState("");
  const [storageError, setStorageError] = useState("");
  const [busy, setBusy] = useState(false);
  const [scope, setScope] = useState<"public" | "mine">("public");
  const [query, setQuery] = useState("");
  const [job, setJob] = useState("");
  const [minLevel, setMinLevel] = useState(1);
  const [maxLevel, setMaxLevel] = useState(200);
  const [page, setPage] = useState(1);
  const [records, setRecords] = useState<SavedHunt[]>([]);
  const [total, setTotal] = useState(0);
  const [listError, setListError] = useState("");
  const [listLoading, setListLoading] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [mapOptions, setMapOptions] = useState<string[]>([]);
  const editor = useRef<HTMLDivElement>(null);

  const openRecord = useCallback((record: SavedHunt) => {
    setData(normalizeHunt({ ...record.data, version: record.version })); setCloudId(record.id);
    setStartedAt(null); setSeconds(record.data.duration_seconds); setReadOnly(!record.owned);
    setMessage(record.owned ? "저장한 기록을 열었습니다. 나중에 판매한 전리품도 수정할 수 있어요." : `${record.author}님의 공유 기록 · 읽기 전용`);
    editor.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, []);

  useEffect(() => {
    let active = true;
    let draft: { data?: HuntData; startedAt?: number; cloudId?: number } = {};
    try {
      draft = JSON.parse(localStorage.getItem(DRAFT_KEY) || "{}");
      const stored = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
      if (Array.isArray(stored)) setHistory(stored.filter(r => isHuntData(r?.data)).slice(0,100).map(r => ({ ...r, data: normalizeHunt(r.data) })));
    } catch { setStorageError("브라우저 저장 기록을 읽지 못했습니다. 새 정산으로 시작합니다."); }
    const valid = isHuntData(draft?.data);
    const restored = valid ? normalizeHunt(draft.data!) : blankHunt();
    setData(restored); setCloudId(valid ? draft.cloudId ?? null : null);
    const start = valid && Number.isFinite(draft.startedAt) && Number(draft.startedAt) > 0 ? Number(draft.startedAt) : null;
    setStartedAt(start); setSeconds(start ? elapsedSeconds(start) : restored.duration_seconds); setReady(true);
    requestJSON<{ user: User | null }>("/api/auth/me").then(d => { if (active) setUser(d.user); }).catch(() => {});
    requestJSON<{ enabled: boolean }>("/api/auth/config").then(d => { if (active) setLoginEnabled(d.enabled); }).catch(() => {});
    const recordId = new URLSearchParams(window.location.search).get("record");
    if (recordId && /^\d+$/.test(recordId)) requestJSON<SavedHunt>(`/api/hunt-records/${recordId}`).then(r => {
      if (!active) return;
      if (r.owned && valid && draft.cloudId === r.id) {
        setMessage("저장 전 입력 중이던 초안을 복원했습니다. 서버 기록과 충돌하면 최신 기록을 다시 열어 주세요.");
      } else openRecord(r);
    }).catch(e => { if (active) setMessage(e.message); });
    return () => { active = false; };
  }, [openRecord]);

  useEffect(() => {
    if (!ready || !data || readOnly) return;
    try { localStorage.setItem(DRAFT_KEY, JSON.stringify({ data, startedAt, cloudId })); }
    catch { setStorageError("브라우저 저장 공간이 부족하거나 차단됐습니다. 입력 내용은 자동 보관되지 않습니다."); }
  }, [data, startedAt, cloudId, ready, readOnly]);

  useEffect(() => {
    if (startedAt == null) return;
    const tick = () => setSeconds(elapsedSeconds(startedAt));
    tick(); const timer = setInterval(tick, 500);
    document.addEventListener("visibilitychange", tick);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", tick); };
  }, [startedAt]);

  useEffect(() => {
    if (!data?.map_name.trim()) { setMapOptions([]); return; }
    const controller = new AbortController();
    const timer = setTimeout(() => requestJSON<{ maps: { name: string; name_kr?: string }[] }>(`/api/maps?q=${encodeURIComponent(data.map_name)}&per_page=12`, { signal: controller.signal })
      .then(r => { if (!controller.signal.aborted) setMapOptions(r.maps.map(m => m.name_kr || m.name)); }).catch(() => {}), 300);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [data?.map_name]);

  useEffect(() => {
    const controller = new AbortController(); setListLoading(true); setListError(""); setRecords([]);
    const params = new URLSearchParams({ mine: String(scope === "mine"), q: query, job, page: String(page), level_min: String(minLevel || 1), level_max: String(maxLevel || 200) });
    const timer = setTimeout(() => requestJSON<{ records: SavedHunt[]; total: number }>(`/api/hunt-records?${params}`, { signal: controller.signal })
      .then(r => { if (!controller.signal.aborted) { setRecords(r.records); setTotal(r.total); } })
      .catch(e => { if (!controller.signal.aborted) { setListError(e.message); setTotal(0); } })
      .finally(() => { if (!controller.signal.aborted) setListLoading(false); }), 250);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [scope, query, job, minLevel, maxLevel, page, refresh]);

  if (!data) return <p className="py-8 text-dim">사냥 기록을 준비하고 있어요…</p>;
  const d = data;
  const errors = validateHunt(d);
  const summary = calculateHunt(d);
  const hasUnsaved = !readOnly && cloudId == null && !!(d.map_name.trim() || d.potions.length || d.loot.length || d.duration_seconds || d.note.trim());
  const confirmReplace = () => {
    if (startedAt) return window.confirm("진행 중인 타이머 대신 이 기록을 열까요? 측정 중인 시간은 사라집니다.");
    if (hasUnsaved) return window.confirm("저장하지 않은 현재 입력이 있습니다. 이 기록으로 바꿀까요?");
    return true;
  };
  const change = <K extends keyof HuntData>(key: K, value: HuntData[K]) => setData(prev => prev ? { ...prev, [key]: value } : prev);
  const changedPotion = (index: number, key: string, value: number) => change("potions", d.potions.map((p, i) => i === index ? { ...p, [key]: value } : p));
  const changedLoot = (index: number, key: string, value: number | null) => change("loot", d.loot.map((p, i) => i === index ? { ...p, [key]: value } : p));
  const pickItem = (item: PickedItem) => {
    const target = picker === "potion" ? d.potions : d.loot;
    if (target.some(p => p.item_id === item.id)) { setMessage("이미 추가한 아이템입니다. 기존 줄의 수량을 수정해 주세요."); return; }
    if (picker === "potion") change("potions", [...d.potions, { item_id: item.id, name: item.name, start: 0, added: 0, end: 0, unit_cost: 0 }]);
    else change("loot", [...d.loot, { item_id: item.id, name: item.name, quantity: 0, sold: 0, npc_price: item.price ?? null, sale_total: 0, fee: 0 }]);
  };
  const fresh = () => {
    if (!window.confirm("새 사냥을 시작할까요? 보관하려는 현재 기록은 먼저 저장해 주세요.")) return;
    const next = blankHunt(); next.map_name = d.map_name; next.job = d.job;
    next.meso_mode = d.meso_mode; next.meso_start = d.meso_end; next.meso_end = d.meso_end;
    next.start_level = d.end_level; next.end_level = d.end_level; next.start_exp = d.end_exp; next.end_exp = d.end_exp;
    setData(next); setCloudId(null); setReadOnly(false); setStartedAt(null); setSeconds(0); setMessage("");
    window.history.replaceState(null, "", "/exp");
  };
  const saveLocal = () => {
    if (errors.length || startedAt) return;
    const next = [{ data: d, saved_at: new Date().toISOString(), cloud_id: cloudId }, ...history.filter(r => r.data.client_key !== d.client_key)].slice(0, 100);
    try { localStorage.setItem(HISTORY_KEY, JSON.stringify(next)); setHistory(next); setMessage("이 브라우저에 기록을 저장했습니다. 최대 100개를 보관합니다."); }
    catch { setMessage("브라우저 저장에 실패했습니다. 저장 공간을 확인하거나 서버 저장을 사용해 주세요."); }
  };
  const saveServer = async () => {
    if (errors.length || startedAt || busy) return;
    setBusy(true); setMessage("");
    try {
      const r = await requestJSON<SavedHunt>(`/api/hunt-records${cloudId ? `/${cloudId}` : ""}`, { method: cloudId ? "PUT" : "POST", body: JSON.stringify({ ...d, meso: pickedMeso(d) }) });
      setData(normalizeHunt({ ...r.data, version: r.version })); setCloudId(r.id); setRefresh(v => v + 1);
      setMessage(r.data.visibility === "public" ? "공유 기록으로 저장했습니다. 링크를 복사해 길드원에게 보내세요." : "비공개로 저장했습니다. 내 기록에서 다시 열 수 있어요.");
      window.history.replaceState(null, "", `/exp?record=${r.id}`);
    } catch (e) { setMessage(e instanceof Error ? e.message : "저장하지 못했습니다."); }
    finally { setBusy(false); }
  };
  const copyLink = async () => {
    try { await navigator.clipboard.writeText(`${location.origin}/exp?record=${cloudId}`); setMessage("공유 링크를 복사했습니다."); }
    catch { setMessage(`공유 주소: ${location.origin}/exp?record=${cloudId}`); }
  };
  const deleteServer = async (record: SavedHunt) => {
    if (!window.confirm("이 서버 기록을 삭제할까요? 이 브라우저에 별도로 저장한 기록은 남습니다.")) return;
    try {
      await requestJSON(`/api/hunt-records/${record.id}`, { method: "DELETE" }); setRefresh(v => v + 1);
      if (cloudId === record.id) { setCloudId(null); change("client_key", crypto.randomUUID()); }
      setMessage("서버 기록을 삭제했습니다.");
    } catch (e) { setMessage(e instanceof Error ? e.message : "삭제하지 못했습니다."); }
  };

  return <div className="space-y-6" ref={editor}>
    <section className="pixel-panel p-5">
      <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-pixel text-xl">한 타임, 숫자로 남기기</h2><p className="mt-2 text-sm text-dim">경험치부터 물약 한 병, 마지막 전리품까지. 실제 소비와 판매 결과로 정산합니다.</p></div><button className="pixel-btn px-3 py-2 text-sm" onClick={fresh}>새 사냥</button></div>
      <p className="mt-3 text-xs text-dim">입력 초안은 이 브라우저에 자동 보관됩니다. 서버 공유는 직접 저장 버튼을 눌러야 합니다.</p>
    </section>
    {storageError && <p role="alert" className="text-sm text-mush">{storageError}</p>}
    {message && <p role="status" className="pixel-panel p-3 text-sm text-skill">{message}</p>}
    <fieldset disabled={readOnly || busy} className="space-y-6">
      <section className="pixel-panel space-y-4 p-5">
        <h3 className="font-pixel">01. 어디서, 얼마나 사냥했나요?</h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-xs text-dim">사냥터<input list="hunt-map-options" value={d.map_name} maxLength={100} onChange={e => change("map_name", e.target.value)} placeholder="예: 망각의 길 5 (검색 또는 직접 입력)" className="pixel-input mt-1 w-full px-3 py-2 text-sm text-ink" /></label>
          <datalist id="hunt-map-options">{mapOptions.map((name, i) => <option key={`${name}-${i}`} value={name} />)}</datalist>
          <label className="text-xs text-dim">직업<input list="hunt-jobs" value={d.job} maxLength={40} onChange={e => change("job", e.target.value)} placeholder="예: 히어로" className="pixel-input mt-1 w-full px-3 py-2 text-sm text-ink" /></label>
          <datalist id="hunt-jobs">{JOBS.map(j => <option key={j} value={j} />)}</datalist>
        </div>
        <div className="flex flex-wrap items-center gap-4 bg-surface2 p-4">
          <div><p className="text-xs text-dim">{startedAt ? "사냥 진행 중" : "실제 사냥 시간"}</p><p className="font-mono text-3xl text-maple" aria-live="off">{clockText(startedAt ? seconds : d.duration_seconds)}</p></div>
          {startedAt ? <button className="pixel-btn px-4 py-2" onClick={() => { const elapsed = elapsedSeconds(startedAt); change("duration_seconds", elapsed); setSeconds(elapsed); setStartedAt(null); setMessage("실제 경과 시간으로 종료했습니다. 종료 경험치·수량을 입력해 주세요."); }}>사냥 종료</button> : <button className="pixel-btn px-4 py-2" onClick={() => { if (d.duration_seconds > 0 && !window.confirm("현재 측정 시간을 새로 시작할까요?")) return; setStartedAt(Date.now()); setSeconds(0); change("duration_seconds", 0); }}>타이머 시작</button>}
          <label className="text-xs text-dim">목표 시간<select className="pixel-input ml-2 px-2 py-1" value={targetMinutes} onChange={e => setTargetMinutes(Number(e.target.value))}>{[30,60,90,120].map(n => <option key={n} value={n}>{n}분</option>)}</select></label>
          {startedAt && seconds >= targetMinutes * 60 && <span role="status" className="text-sm text-slime">목표 시간 달성! 종료할 때까지 측정합니다.</span>}
        </div>
        {!startedAt && <div className="grid max-w-sm grid-cols-2 gap-3"><NumberField label="실제 시간 직접 입력 (분)" value={Math.floor(d.duration_seconds / 60)} max={1440} onChange={n => change("duration_seconds", n * 60 + d.duration_seconds % 60)} /><NumberField label="추가 초" value={d.duration_seconds % 60} max={59} onChange={n => change("duration_seconds", Math.floor(d.duration_seconds / 60) * 60 + n)} /></div>}
        <p className="text-xs text-dim">30분·1시간을 채울 필요가 없습니다. 새로고침하거나 다른 탭에 있어도 시작 시각 기준으로 측정하며, 자리 비운 시간도 포함됩니다.</p>
      </section>

      <section className="pixel-panel space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-pixel">02. 경험치와 메소</h3>
          <div className="flex gap-1" role="group" aria-label="메소 입력 방식">{([["inventory","보유 메소로 계산"],["direct","주운 메소 직접 입력"]] as const).map(([mode,label]) => <button key={mode} type="button" aria-pressed={d.meso_mode === mode} className={`px-3 py-1 text-xs ${d.meso_mode === mode ? "pixel-btn" : "border-2 border-edge bg-surface2 text-ink"}`} onClick={() => change("meso_mode", mode)}>{label}</button>)}</div></div>
        <div className="grid gap-4 sm:grid-cols-2">{(["start", "end"] as const).map(side => <div key={side} className="space-y-2 bg-surface2 p-3"><h4 className="mb-1 text-sm font-semibold">{side === "start" ? "사냥 전" : "사냥 후"}</h4><div className="grid grid-cols-[80px_1fr] gap-2">
          <NumberField label="레벨" value={d[`${side}_level`]} max={200} onChange={n => change(`${side}_level`, n)} />
          <NumberField label="현재 경험치 (수치)" value={d[`${side}_exp`]} onChange={n => change(`${side}_exp`, n)} hint={d[`${side}_level`] === 200 ? "만렙은 0 입력" : `다음 레벨까지 ${fmt(EXP_TABLE[d[`${side}_level`]] || 0)} EXP`} />
        </div>{d.meso_mode === "inventory" && <NumberField label="인벤토리 보유 메소" value={d[`meso_${side}`]} onChange={n => change(`meso_${side}`, n)} hint={side === "start" ? "사냥 시작 직전 인벤토리 메소" : "사냥 종료 직후, 판매·구매 전 인벤토리 메소"} />}</div>)}</div>
        <p className="text-xs text-dim">경험치 바에 표시되는 현재 수치를 입력하세요. 레벨업했다면 종료 레벨도 바꾸면 됩니다. 퍼센트 환산 없이 레벨별 필요 경험치를 합산합니다.</p>
        {d.meso_mode === "inventory" ? <div className="space-y-3 border border-edge p-3">
          <p className="text-xs text-dim">사냥 중에 상점이나 자리값으로 메소를 쓰거나 팔아서 받았다면 아래에 적어 주세요. 물약 원가와 판매대금은 03·04에서 따로 계산하므로, 여기서 보정해야 두 번 계산되지 않습니다. 없으면 비워 두세요.</p>
          <div className="grid gap-3 sm:grid-cols-2"><NumberField label="사냥 중 쓴 메소 (선택)" value={d.meso_shop_spent} onChange={n => change("meso_shop_spent", n)} hint="물약 보충 구매, 사냥 중 낸 자리값 등" /><NumberField label="사냥 중 판매로 들어온 메소 (선택)" value={d.meso_shop_income} onChange={n => change("meso_shop_income", n)} hint="사냥 중 상점에 판 금액. 04 전리품 판매 내역에도 기록하세요." /></div>
          <p className="text-right text-sm">보유 메소 변화 <b className={d.meso_end - d.meso_start < 0 ? "text-mush" : "text-ink"}>{d.meso_end - d.meso_start > 0 ? "+" : ""}{fmt(d.meso_end - d.meso_start)}</b> → 직접 주운 메소 <b className={pickedMeso(d) < 0 ? "text-mush" : "text-slime"}>{fmt(pickedMeso(d))} 메소</b></p>
        </div> : null}
        <div className="grid gap-3 sm:grid-cols-2">{d.meso_mode === "direct" && <NumberField label="직접 주운 메소" value={d.meso} onChange={n => change("meso", n)} hint="전리품 판매대금은 제외하세요. 아래에서 별도로 더합니다." />}<NumberField label="기타 지출 합계" value={d.other_cost} onChange={n => change("other_cost", n)} hint="자리값·심비·이동비 등. 물약 비용은 아래에서 계산합니다." /></div>
      </section>

      <section className="pixel-panel space-y-4 p-5">
        <div className="flex items-center justify-between gap-2"><h3 className="font-pixel">03. 물약·소모품 장부</h3><button className="pixel-btn px-3 py-2 text-xs" onClick={() => setPicker("potion")}>+ 아이템 선택</button></div>
        <p className="text-xs text-dim">소비량 = 시작 + 보충 − 종료. 구매 단가는 직접 입력합니다. 0이면 무료 사용으로 계산됩니다. 사냥 중 얻어 사용한 물약은 보충에 포함하세요.</p>
        {!d.potions.length && <p className="bg-surface2 p-4 text-sm text-dim">우유, 마나 엘릭서 등을 검색해 시작 수량과 종료 수량을 기록하세요.</p>}
        {d.potions.map((p, i) => <div key={p.item_id} className="space-y-3 border border-edge p-3"><div className="flex items-center justify-between"><ItemLabel id={p.item_id} name={p.name} /><button className="text-xs text-mush" onClick={() => change("potions", d.potions.filter((_, n) => n !== i))} aria-label={`${p.name} 물약 삭제`}>삭제</button></div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">{([["start","시작 수량"],["added","중간 보충"],["end","종료 수량"],["unit_cost","구매 단가 (메소)"]] as const).map(([key,label]) => <NumberField key={key} label={label} value={p[key]} onChange={n => changedPotion(i,key,n)} />)}</div>
          <p className="text-right text-xs text-dim">소비 <b className="text-ink">{fmt(p.start + p.added - p.end)}개</b> · 비용 <b className="text-mush">{fmt((p.start + p.added - p.end) * p.unit_cost)} 메소</b></p>
        </div>)}
      </section>

      <section className="pixel-panel space-y-4 p-5">
        <div className="flex items-center justify-between gap-2"><h3 className="font-pixel">04. 전리품과 판매 내역</h3><button className="pixel-btn px-3 py-2 text-xs" onClick={() => setPicker("loot")}>+ 전리품 선택</button></div>
        <p className="text-xs text-dim">이번 사냥에서 얻은 개수를 입력하세요. 판매 수량과 실제 총 판매대금은 나중에 수정할 수 있습니다. 사용한 물약을 전리품에도 중복 집계하지 마세요.</p>
        {!d.loot.length && <p className="bg-surface2 p-4 text-sm text-dim">장비·주문서·기타 아이템을 추가해 득템의 가치까지 남겨보세요.</p>}
        {d.loot.map((p, i) => <div key={p.item_id} className="space-y-3 border border-edge p-3"><div className="flex items-center justify-between"><ItemLabel id={p.item_id} name={p.name} /><button className="text-xs text-mush" onClick={() => change("loot",d.loot.filter((_, n) => n !== i))} aria-label={`${p.name} 전리품 삭제`}>삭제</button></div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            <NumberField label="획득 수량" value={p.quantity} onChange={n => changedLoot(i,"quantity",n)} />
            <label className="text-xs text-dim">개당 상점가 (참고·수정 가능)<input type="number" min={0} value={p.npc_price ?? ""} placeholder="미확인" onChange={e => changedLoot(i,"npc_price", e.target.value === "" ? null : Number(e.target.value))} className="pixel-input mt-1 w-full px-2 py-2 text-sm text-ink" /></label>
            <NumberField label="판매 완료 수량" value={p.sold} onChange={n => changedLoot(i,"sold",n)} />
            <NumberField label="실제 총 판매대금 (수수료 전)" value={p.sale_total} onChange={n => changedLoot(i,"sale_total",n)} />
            <NumberField label="총 판매 수수료" value={p.fee} onChange={n => changedLoot(i,"fee",n)} />
            <div className="self-end pb-2 text-xs text-dim">남은 수량 <b className="text-ink">{fmt(p.quantity - p.sold)}개</b><br />실수령 <b className="text-slime">{fmt(p.sale_total - p.fee)} 메소</b></div>
          </div>
        </div>)}
      </section>
      <section className="pixel-panel p-5"><label className="block text-sm">사냥 조건·메모<textarea className="pixel-input mt-2 min-h-24 w-full px-3 py-2" maxLength={2000} value={d.note} onChange={e => change("note",e.target.value)} placeholder="예: 솔플, 경험치 쿠폰 2배, 홀리 심볼 사용, 주력 스킬·장비, 자리값 50만 포함…" /></label><p className="mt-2 text-xs text-dim">다른 길드원이 비교할 수 있도록 버프·파티·장비 조건을 함께 적어 주세요.</p></section>
    </fieldset>

    {errors.length > 0 ? <div className="pixel-panel p-4 text-sm text-dim"><p className="mb-2 font-semibold">정산을 위해 확인해 주세요</p><ul className="list-inside list-disc space-y-1">{errors.map((error,i) => <li key={i}>{error}</li>)}</ul></div> : !startedAt && <HuntSummary value={summary} />}
    {!readOnly && <section className="pixel-panel space-y-3 p-5">
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={d.visibility === "public"} onChange={e => change("visibility",e.target.checked ? "public" : "private")} />다른 사람에게 공유 (사이트 방문자 누구나 볼 수 있습니다)</label>
      <div className="flex flex-wrap gap-2"><button disabled={!!errors.length || !!startedAt || busy} className="pixel-btn px-4 py-2 text-sm disabled:opacity-40" onClick={saveLocal}>이 브라우저에 저장</button><button disabled={!!errors.length || !!startedAt || !user || busy} className="pixel-btn px-4 py-2 text-sm disabled:opacity-40" onClick={saveServer}>{busy ? "저장 중…" : cloudId ? "서버 기록 수정" : "내 계정에 저장"}</button>{cloudId && <button className="pixel-btn px-4 py-2 text-sm" onClick={copyLink}>기록 링크 복사</button>}</div>
      <p className="text-xs text-dim">{user ? `${user.display_name} 계정으로 저장합니다. 기본 비공개이며 공유 설정은 서버 저장 시 반영됩니다.` : loginEnabled ? <a className="text-maple underline" href={`${API}/api/auth/discord/login?next=/exp`}>디스코드 로그인 후 서버 저장·공유하기</a> : "서버 저장·공유에는 사이트 로그인이 필요합니다. 현재 로그인 연결을 확인할 수 없어 브라우저 저장을 이용해 주세요."}</p>
    </section>}

    {history.length > 0 && <section className="pixel-panel space-y-3 p-5"><h3 className="font-pixel">이 브라우저의 기록</h3><p className="text-xs text-dim">최대 100개 · 브라우저 데이터를 지우면 삭제됩니다. 다른 기기와 공유되지 않습니다.</p>{history.map(record => <div key={record.data.client_key} className="flex flex-wrap items-center justify-between gap-2 border-b border-edge pb-2 text-sm"><button className="text-left hover:text-maple" onClick={() => { if (record.data.client_key !== d.client_key && !confirmReplace()) return; setData(record.data); setCloudId(record.cloud_id); setStartedAt(null); setReadOnly(false); setMessage("브라우저 기록을 열었습니다."); editor.current?.scrollIntoView({ behavior:"smooth" }); }}>{record.data.map_name} · Lv.{record.data.start_level} {record.data.job} · {clockText(record.data.duration_seconds)}<span className="block text-xs text-dim">{new Date(record.saved_at).toLocaleString("ko-KR")} · 순수익 {fmt(calculateHunt(record.data).net)} 메소</span></button><button className="text-xs text-mush" onClick={() => { if (!confirm("이 브라우저 기록을 삭제할까요? 서버 기록에는 영향이 없습니다.")) return; const next = history.filter(r => r.data.client_key !== record.data.client_key); try { localStorage.setItem(HISTORY_KEY,JSON.stringify(next)); setHistory(next); } catch { setMessage("브라우저 기록 삭제에 실패했습니다."); } }}>삭제</button></div>)}</section>}

    <section className="pixel-panel space-y-4 p-5" aria-label="사냥 기록 찾아보기"><div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-pixel text-lg">함께 보는 사냥 기록</h3><div className="flex gap-2">{(["public","mine"] as const).map(s => <button key={s} aria-pressed={scope === s} className={`px-3 py-1 text-xs ${scope === s ? "pixel-btn" : "border-2 border-edge bg-surface2 text-ink"}`} onClick={() => { setScope(s);setPage(1); }}>{s === "public" ? "공유 기록" : "내 서버 기록"}</button>)}</div></div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4"><label className="text-xs text-dim">사냥터 검색<input value={query} onChange={e => {setQuery(e.target.value);setPage(1);}} placeholder="사냥터 이름" className="pixel-input mt-1 w-full px-2 py-2 text-sm" /></label><label className="text-xs text-dim">직업<input list="hunt-jobs" value={job} onChange={e => {setJob(e.target.value);setPage(1);}} placeholder="전체 직업" className="pixel-input mt-1 w-full px-2 py-2 text-sm" /></label><NumberField label="최소 레벨" value={minLevel} max={200} onChange={n => {setMinLevel(n);setPage(1);}} /><NumberField label="최대 레벨" value={maxLevel} max={200} onChange={n => {setMaxLevel(n);setPage(1);}} /></div>
      <p className="text-xs text-dim">이용자가 직접 입력한 실측 기록입니다. 장비·버프·파티 조건에 따라 결과가 달라집니다. 레벨 필터는 사냥 시작 레벨 기준입니다.</p>
      <div aria-live="polite" className="text-sm text-dim">{listLoading ? "기록을 불러오는 중…" : listError || (!records.length ? "아직 조건에 맞는 기록이 없습니다. 첫 사냥 결과를 남겨보세요." : `${fmt(total)}개의 기록`)}</div>
      {listError && <button className="pixel-btn px-3 py-1 text-xs" onClick={() => setRefresh(n => n+1)}>다시 불러오기</button>}
      <div className="grid gap-3 sm:grid-cols-2">{records.map(record => <article className="border border-edge p-4" key={record.id}><button className="block w-full text-left" onClick={() => { if (!confirmReplace()) return; openRecord(record); }}><span className="text-xs text-dim">{record.author} · {record.created_at.slice(0,10)} · {record.data.visibility === "public" ? "공유" : "비공개"}</span><h4 className="mt-1 font-semibold text-maple">{record.data.map_name}</h4><p className="mt-1 text-sm">Lv.{record.data.start_level} {record.data.job} · {clockText(record.data.duration_seconds)}</p><div className="mt-3 grid grid-cols-2 gap-2 text-xs"><p>EXP/h<br /><b className="text-skill">{fmt(record.summary.exp_per_hour)}</b></p><p>순수익/h<br /><b className={record.summary.net_per_hour < 0 ? "text-mush" : "text-slime"}>{fmt(record.summary.net_per_hour)} 메소</b></p></div><p className="mt-2 line-clamp-2 text-xs text-dim">{record.data.note || "사냥 조건 메모 없음"}</p><p className="mt-3 text-xs text-maple">전리품·소모품 상세 {record.owned ? "보기 / 수정" : "보기"} →</p></button>{record.owned && <button className="mt-3 text-xs text-mush" onClick={() => deleteServer(record)}>서버 기록 삭제</button>}</article>)}</div>
      <div className="flex items-center justify-center gap-3 text-sm"><button className="pixel-btn px-3 py-1 disabled:opacity-40" disabled={page <= 1 || listLoading} onClick={() => setPage(p => p-1)}>이전</button><span>{page} / {Math.max(1,Math.ceil(total/12))}</span><button className="pixel-btn px-3 py-1 disabled:opacity-40" disabled={page*12 >= total || listLoading} onClick={() => setPage(p => p+1)}>다음</button></div>
    </section>
    {picker && !readOnly && <ItemPicker title={picker === "potion" ? "물약·소모품 선택" : "전리품 선택"} onPick={pickItem} onClose={() => setPicker(null)} />}
  </div>;
}
