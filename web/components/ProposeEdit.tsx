"use client";

/** 몬스터·아이템 상세의 수정 제안 칸. 값은 바로 바뀌지 않고 운영진이 승인하면 반영된다 */
import Link from "next/link";
import { useEffect, useId, useState } from "react";
import { editsApi, fetchMe, type EditForm, type EntityType } from "@/lib/dataEdits";
import { LOGIN_URL, shrinkImage } from "@/lib/treeContest";

interface Named { id: number; name: string }
type Mode = "stats" | "drop_add" | "drop_rate" | "drop_remove";

const INPUT = "pixel-input w-full min-w-0 px-3 min-h-11 text-base sm:text-sm";

export default function ProposeEdit({ type, id, drops }: { type: EntityType; id: number; drops: Named[] }) {
  const [open, setOpen] = useState(false);
  return (
    <section className="mt-6">
      <button type="button" onClick={() => setOpen((v) => !v)} aria-expanded={open} className="pixel-card px-4 min-h-11 text-sm text-dim hover:text-maple">
        ✏️ 틀린 정보 고치기
      </button>
      {open && <Gate type={type} id={id} drops={drops} />}
    </section>
  );
}

function Gate(props: { type: EntityType; id: number; drops: Named[] }) {
  const [state, setState] = useState<"loading" | "login" | "outsider" | "ready">("loading");
  const [form, setForm] = useState<EditForm | null>(null);
  const [error, setError] = useState("");
  const { type, id } = props;
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const me = await fetchMe();
        if (!alive) return;
        if (!me) return setState("login");
        if (me.guild_member !== 1) return setState("outsider");
        const f = await editsApi.form(type, id);
        if (alive) { setForm(f); setState("ready"); }
      } catch (e) {
        if (alive) setError((e as Error).message);
      }
    })();
    return () => { alive = false; };
  }, [type, id]);

  return (
    <div className="pixel-panel mt-2 p-4">
      {error ? <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>
        : state === "loading" ? <p className="text-sm text-dim">불러오는 중...</p>
        : state === "login" ? (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm">길드원으로 로그인하면 수정을 제안할 수 있습니다.</p>
            <a href={LOGIN_URL(`/${type}s/${id}`)} className="pixel-btn inline-flex items-center px-4 min-h-11 text-sm">디스코드 로그인</a>
          </div>
        )
        : state === "outsider" ? <p className="text-sm">추억길드 디스코드 서버 멤버만 수정을 제안할 수 있습니다.</p>
        : form && <Editor {...props} form={form} />}
    </div>
  );
}

function Editor({ type, id, drops, form }: { type: EntityType; id: number; drops: Named[]; form: EditForm }) {
  const uid = useId();
  const other = type === "mob" ? "아이템" : "몬스터";
  const modes: [Mode, string][] = [
    ...(form.values ? [["stats", type === "mob" ? "능력치" : "아이템 수치"] as [Mode, string]] : []),
    ["drop_add", "빠진 드롭 추가"],
    ...(drops.length ? [["drop_rate", "드롭 확률 실측"], ["drop_remove", "잘못된 드롭 삭제"]] as [Mode, string][] : []),
  ];
  const [mode, setMode] = useState<Mode>(modes[0][0]);
  const [values, setValues] = useState<Record<string, string>>({});
  const [target, setTarget] = useState<Named | null>(null);
  const [kills, setKills] = useState("");
  const [got, setGot] = useState("");
  const [evidenceType, setEvidenceType] = useState("ingame");
  const [evidence, setEvidence] = useState("");
  const [url, setUrl] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  const pick = (next: Mode) => {
    setMode(next); setTarget(null); setError("");
    if (next === "drop_rate") setEvidenceType("measured");
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    const body: Record<string, unknown> = { evidence_type: evidenceType, evidence, evidence_url: url.trim() || null };
    if (mode === "stats") {
      const changed = Object.entries(values).filter(([k, v]) => v.trim() !== "" && Number(v) !== form.values![k]);
      if (!changed.length) return setError("바꿀 칸에 새 값을 적어 주세요.");
      Object.assign(body, { kind: `${type}_stats`, id, changes: Object.fromEntries(changed.map(([k, v]) => [k, Number(v)])) });
    } else {
      if (!target) return setError(`${other}을(를) 골라 주세요.`.replace("아이템을(를)", "아이템을").replace("몬스터을(를)", "몬스터를"));
      Object.assign(body, { kind: mode, from: type, mob_id: type === "mob" ? id : target.id, item_id: type === "mob" ? target.id : id });
      if (mode !== "drop_remove" && (kills || got || mode === "drop_rate")) {
        if (!kills || !got) return setError("잡은 수와 나온 수를 둘 다 적어 주세요.");
        Object.assign(body, { kills: Number(kills), drops: Number(got) });
      }
    }
    setBusy(true);
    try {
      const blob = photo ? await shrinkImage(photo, 1600, 0.85) : null;
      const p = await editsApi.submit(body);
      let message = "제안을 보냈습니다. 운영진이 승인하면 반영됩니다.";
      if (blob) {
        try { await editsApi.attach(p.id, blob); }
        catch { message = "제안은 보냈지만 사진을 올리지 못했습니다. 내 제안에서 다시 붙여 주세요."; }
      }
      setDone(message);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <div role="status" className="space-y-3 text-sm">
        <p>{done}</p>
        <Link href="/edits" className="pixel-btn inline-flex items-center px-4 min-h-11">내 제안 보기</Link>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <fieldset>
        <legend className="text-sm font-semibold text-ink mb-2">무엇을 고칠까요?</legend>
        <div className="flex flex-wrap gap-2">
          {modes.map(([key, label]) => (
            <label key={key} className={`pixel-card inline-flex items-center px-3 min-h-11 text-sm cursor-pointer focus-within:outline-2 focus-within:outline-maple ${mode === key ? "text-maple font-semibold" : "text-dim"}`}>
              <input type="radio" name={`${uid}-mode`} checked={mode === key} onChange={() => pick(key)} className="mr-2 accent-[var(--c-maple)]" />
              {label}
            </label>
          ))}
        </div>
      </fieldset>

      {mode === "stats" && form.values && (
        <div>
          <p className="text-sm text-dim mb-2">바꿀 칸에만 새 값을 적으세요. 흐린 숫자가 지금 값입니다.</p>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {form.fields.map((f) => (
              <label key={f.key} className="text-sm text-dim min-w-0">
                {f.label}
                <input type="number" inputMode="numeric" step={1} min={f.min} max={f.max} value={values[f.key] ?? ""} placeholder={String(form.values![f.key])}
                  onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.value }))} className={`${INPUT} mt-1`} />
              </label>
            ))}
          </div>
        </div>
      )}

      {mode === "drop_add" && <Picker type={type === "mob" ? "item" : "mob"} label={other} value={target} onChange={setTarget} />}
      {(mode === "drop_rate" || mode === "drop_remove") && (
        <label className="block text-sm text-dim">
          {other}
          <select value={target?.id ?? ""} onChange={(e) => setTarget(drops.find((d) => d.id === Number(e.target.value)) ?? null)} className={`${INPUT} mt-1`}>
            <option value="">고르기</option>
            {drops.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </label>
      )}
      {(mode === "drop_rate" || mode === "drop_add") && (
        <div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-sm text-dim">잡은 수{mode === "drop_add" && " (선택)"}
              <input type="number" inputMode="numeric" min={form.min_kills} value={kills} onChange={(e) => setKills(e.target.value)} className={`${INPUT} mt-1`} />
            </label>
            <label className="text-sm text-dim">나온 수{mode === "drop_add" && " (선택)"}
              <input type="number" inputMode="numeric" min={1} value={got} onChange={(e) => setGot(e.target.value)} className={`${INPUT} mt-1`} />
            </label>
          </div>
          <p className="mt-1 text-xs text-dim">{form.min_kills}마리 이상 잡아 센 기록만 받습니다.</p>
        </div>
      )}

      <div className="space-y-3 border-t border-edge/40 pt-4">
        <label className="block text-sm text-dim">어떻게 확인했나요?
          <select value={evidenceType} onChange={(e) => setEvidenceType(e.target.value)} className={`${INPUT} mt-1`}>
            {Object.entries(form.evidence).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
          </select>
        </label>
        <label className="block text-sm text-dim">확인한 내용
          <textarea value={evidence} onChange={(e) => setEvidence(e.target.value)} minLength={10} maxLength={500} required rows={3}
            placeholder="예: 12월 28일 몬스터북에서 HP가 550으로 보였습니다" className="pixel-input mt-1 w-full px-3 py-2 text-base sm:text-sm" />
        </label>
        <label className="block text-sm text-dim">링크{evidenceType !== "notice" && " (선택)"}
          <input type="url" value={url} onChange={(e) => setUrl(e.target.value)} required={evidenceType === "notice"} maxLength={500} placeholder="https://" className={`${INPUT} mt-1`} />
        </label>
        <label className="block text-sm text-dim">게임 화면 사진 (선택)
          <input type="file" accept="image/*" onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} className="mt-1 block w-full text-sm min-h-11 file:mr-3 file:min-h-11 file:border file:border-edge file:px-3" />
        </label>
      </div>

      {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      <button type="submit" disabled={busy} className="pixel-btn px-5 min-h-11 text-sm disabled:opacity-60">{busy ? "보내는 중..." : "제안 보내기"}</button>
    </form>
  );
}

function Picker({ type, label, value, onChange }: { type: EntityType; label: string; value: Named | null; onChange: (v: Named | null) => void }) {
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<Named[] | null>(null);
  useEffect(() => {
    const word = q.trim();
    if (!word || value) { setRows(null); return; }
    let alive = true;
    const timer = setTimeout(() => {
      editsApi.search(type, word)
        .then((d) => alive && setRows(d.results.map((r) => ({ id: r.entity_id, name: r.name_kr || r.name }))))
        .catch(() => alive && setRows([]));
    }, 250);
    return () => { alive = false; clearTimeout(timer); };
  }, [q, type, value]);

  if (value) {
    return (
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <span className="text-dim">{label}</span><b className="text-ink">{value.name}</b>
        <button type="button" onClick={() => onChange(null)} className="min-h-11 px-2 text-maple underline">다시 고르기</button>
      </div>
    );
  }
  return (
    <div>
      <label className="block text-sm text-dim">{label} 이름
        <input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") e.preventDefault(); }} autoComplete="off" className={`${INPUT} mt-1`} />
      </label>
      {rows && (rows.length ? (
        <ul className="pixel-card mt-1 divide-y divide-edge/40">
          {rows.map((r) => (
            <li key={r.id}><button type="button" onClick={() => onChange(r)} className="w-full px-3 min-h-11 text-left text-sm hover:text-maple">{r.name} <span className="text-xs text-dim">{r.id}</span></button></li>
          ))}
        </ul>
      ) : <p className="mt-1 text-sm text-dim">찾지 못했습니다. 이름을 줄여 보세요.</p>)}
    </div>
  );
}
