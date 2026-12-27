"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { getAdminStats, getAdminMobs, patchAdminMob, deleteAdminMob } from "@/lib/api";
import type { AdminMob } from "@/lib/types";
import Pagination from "@/components/Pagination";
import EntityIcon from "@/components/EntityIcon";
import AnalyticsPanel from "./AnalyticsPanel";

interface Stats {
  total_mobs: number;
  hidden_count: number;
  visible_count: number;
  boss_count: number;
  drop_count: number;
  spawn_count: number;
  no_kr_name: number;
}

export default function AdminPage() {
  const [authenticated, setAuthenticated] = useState(false);
  const [passwordInput, setPasswordInput] = useState("");
  const [authError, setAuthError] = useState("");

  const [stats, setStats] = useState<Stats | null>(null);
  const [mobs, setMobs] = useState<AdminMob[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [isHidden, setIsHidden] = useState("all");
  const [isBoss, setIsBoss] = useState("all");
  const [listError, setListError] = useState(false);
  const [actionError, setActionError] = useState("");
  const latest = useRef(0);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<number | null>(null);
  const perPage = 50;

  const loadStats = useCallback(() => {
    getAdminStats(passwordInput).then(setStats).catch(() => null);
  }, [passwordInput]);

  const loadMobs = useCallback(() => {
    const request = ++latest.current;
    setListError(false);
    setLoading(true);
    getAdminMobs(passwordInput, { page, per_page: perPage, q: q || undefined, is_hidden: isHidden, is_boss: isBoss })
      .then((d) => { if (request === latest.current) { setMobs(d.mobs); setTotal(d.total); } })
      .catch(() => { if (request === latest.current) setListError(true); })
      .finally(() => { if (request === latest.current) setLoading(false); });
  }, [passwordInput, page, q, isHidden, isBoss]);

  useEffect(() => { if (authenticated) loadStats(); }, [loadStats, authenticated]);
  useEffect(() => { if (authenticated) loadMobs(); }, [loadMobs, authenticated]);

  const handleToggleHidden = async (mob: AdminMob) => {
    setActionError("");
    setActionLoading(mob.id);
    try {
      await patchAdminMob(passwordInput, mob.id, { is_hidden: mob.is_hidden ? 0 : 1 });
      loadMobs();
      loadStats();
    } catch {
      setActionError(`${mob.name_kr || mob.name} 변경 결과를 확인하지 못했습니다. 목록을 새로 불러와 확인해 주세요.`);
    } finally {
      setActionLoading(null);
    }
  };

  const handleToggleBoss = async (mob: AdminMob) => {
    setActionError("");
    setActionLoading(mob.id);
    try {
      await patchAdminMob(passwordInput, mob.id, { is_boss: mob.is_boss ? 0 : 1 });
      loadMobs();
      loadStats();
    } catch {
      setActionError(`${mob.name_kr || mob.name} 변경 결과를 확인하지 못했습니다. 목록을 새로 불러와 확인해 주세요.`);
    } finally {
      setActionLoading(null);
    }
  };

  const handleDelete = async (mob: AdminMob) => {
    if (!confirm(`"${mob.name_kr || mob.name}" 몬스터를 영구 삭제하시겠습니까?\n드롭 및 스폰 데이터도 함께 삭제됩니다.`)) return;
    setActionError("");
    setActionLoading(mob.id);
    try {
      await deleteAdminMob(passwordInput, mob.id);
      loadMobs();
      loadStats();
    } catch {
      setActionError(`${mob.name_kr || mob.name} 변경 결과를 확인하지 못했습니다. 목록을 새로 불러와 확인해 주세요.`);
    } finally {
      setActionLoading(null);
    }
  };

  const handleLogin = async () => {
    setAuthError("");
    try {
      const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";
      const res = await fetch(`${API_BASE}/api/admin/verify`, {
        method: "POST",
        headers: { "X-Admin-Password": passwordInput },
      });
      if (res.ok) {
        setAuthenticated(true);
      } else {
        setAuthError(res.status === 429 ? "비밀번호를 여러 번 틀렸습니다. 15분 뒤에 다시 시도해 주세요." : "비밀번호가 틀립니다.");
      }
    } catch {
      setAuthError("서버 연결에 실패했습니다.");
    }
  };

  if (!authenticated) {
    return (
      <div className="pixel-panel max-w-sm mx-auto mt-24 p-6">
        <h1 className="text-xl font-bold font-pixel text-ink mb-4">관리자 인증</h1>
        <input
          type="password"
          autoComplete="current-password" aria-label="관리자 비밀번호"
          value={passwordInput}
          onChange={(e) => setPasswordInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && handleLogin()}
          placeholder="관리자 비밀번호"
          className="pixel-input w-full px-3 py-2 text-sm mb-3"
        />
        {authError && <p role="alert" className="text-sm text-mush mb-3">{authError}</p>}
        <button
          onClick={handleLogin}
          className="pixel-btn font-pixel w-full py-2"
        >
          로그인
        </button>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto sm:px-4 sm:py-6">
      <h1 className="text-2xl font-bold mb-6 font-pixel text-ink">관리자 대시보드</h1>

      <AnalyticsPanel password={passwordInput} />

      {/* Stats bar */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 mb-6">
          {[
            { label: "전체 몬스터", value: stats.total_mobs },
            { label: "노출", value: stats.visible_count },
            { label: "숨김", value: stats.hidden_count },
            { label: "보스", value: stats.boss_count },
            { label: "드롭 데이터", value: stats.drop_count },
            { label: "스폰 데이터", value: stats.spawn_count },
            { label: "한국어명 없음", value: stats.no_kr_name },
          ].map((s) => (
            <div key={s.label} className="pixel-panel p-3 text-center">
              <div className="text-xl font-bold text-maple">{s.value.toLocaleString()}</div>
              <div className="text-xs text-dim mt-1 font-pixel">{s.label}</div>
            </div>
          ))}
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-3 mb-4">
        <input
          type="text"
          aria-label="몬스터 이름 검색" placeholder="몬스터 이름 검색"
          value={q}
          onChange={(e) => { setQ(e.target.value); setPage(1); }}
          className="pixel-input px-3 py-2 text-sm w-48"
        />
        <select
          aria-label="노출 상태" value={isHidden}
          onChange={(e) => { setIsHidden(e.target.value); setPage(1); }}
          className="pixel-input px-3 py-2 text-sm"
        >
          <option value="all">숨김여부: 전체</option>
          <option value="0">노출</option>
          <option value="1">숨김</option>
        </select>
        <select
          aria-label="보스 여부" value={isBoss}
          onChange={(e) => { setIsBoss(e.target.value); setPage(1); }}
          className="pixel-input px-3 py-2 text-sm"
        >
          <option value="all">보스여부: 전체</option>
          <option value="1">보스만</option>
          <option value="0">일반만</option>
        </select>
      </div>

      {!loading && !listError && <p className="text-sm text-dim mb-2">총 {total.toLocaleString()}건</p>}
      {(actionError || listError) && (
        <div role="alert" className="pixel-panel p-4 text-sm text-mush">
          {actionError || "목록을 불러오지 못했습니다."}
          <button className="ml-2 min-h-11 text-maple underline" onClick={() => { setActionError(""); loadMobs(); loadStats(); }}>새로고침</button>
        </div>
      )}

      {/* Table */}
      {loading ? (
        <div className="text-center py-12 text-dim">로딩 중...</div>
      ) : (
        <div hidden={listError} className="overflow-x-auto pixel-panel">
          <table className="min-w-full text-sm max-lg:block">
            <thead className="max-lg:sr-only bg-surface2 border-b-2 border-edge">
              <tr>
                <th className="px-3 py-2 text-left font-medium text-dim w-16 font-pixel">ID</th>
                <th className="px-3 py-2 text-left font-medium text-dim w-12 font-pixel">아이콘</th>
                <th className="px-3 py-2 text-left font-medium text-dim font-pixel">이름 (영/한)</th>
                <th className="px-3 py-2 text-right font-medium text-dim w-16 font-pixel">레벨</th>
                <th className="px-3 py-2 text-right font-medium text-dim w-24 font-pixel">HP</th>
                <th className="px-3 py-2 text-center font-medium text-dim w-14 font-pixel">보스</th>
                <th className="px-3 py-2 text-center font-medium text-dim w-14 font-pixel">숨김</th>
                <th className="px-3 py-2 text-right font-medium text-dim w-16 font-pixel">드롭수</th>
                <th className="px-3 py-2 text-center font-medium text-dim w-32 font-pixel">액션</th>
              </tr>
            </thead>
            <tbody className="max-lg:block divide-y divide-edge/40">
              {mobs.map((mob) => {
                const busy = actionLoading !== null;
                return (
                  <tr key={mob.id} className="max-lg:grid max-lg:grid-cols-3 max-lg:gap-y-1 max-lg:p-3 hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)] transition-colors">
                    <td className="max-lg:col-span-3 text-dim text-xs lg:px-3 lg:py-2">#{mob.id}</td>
                    <td className="lg:px-3 lg:py-2">
                      <EntityIcon type="mob" id={mob.id} size={40} />
                    </td>
                    <td className="max-lg:col-span-2 min-w-0 [overflow-wrap:anywhere] lg:px-3 lg:py-2">
                      {mob.name_kr && <div className="font-medium">{mob.name_kr}</div>}
                      <div className={mob.name_kr ? "text-xs text-dim" : "font-medium"}>{mob.name}</div>
                    </td>
                    <td className="text-xs lg:px-3 lg:py-2 lg:text-right"><span className="lg:hidden">Lv. </span>{mob.level ?? "미확인"}</td>
                    <td className="text-xs lg:px-3 lg:py-2 lg:text-right"><span className="lg:hidden">HP </span>{mob.hp?.toLocaleString() ?? "미확인"}</td>
                    <td className="lg:px-3 lg:py-2 text-center">
                      <button
                        aria-label={`${mob.name_kr || mob.name} 보스 여부 변경`}
                        onClick={() => handleToggleBoss(mob)}
                        disabled={busy}
                        className={`min-h-11 px-2 py-1 rounded text-xs font-medium transition-colors ${
                          mob.is_boss
                            ? "bg-surface2 text-maple border border-maple"
                            : "bg-surface2 text-dim hover:bg-[color-mix(in_srgb,var(--c-maple)_10%,transparent)]"
                        }`}
                      >
                        {mob.is_boss ? "보스" : "일반"}
                      </button>
                    </td>
                    <td className="lg:px-3 lg:py-2 text-center">
                      <button
                        aria-label={`${mob.name_kr || mob.name} 노출 상태 변경`}
                        onClick={() => handleToggleHidden(mob)}
                        disabled={busy}
                        title={mob.is_hidden ? "숨김 해제" : "숨기기"}
                        className={`min-h-11 px-2 py-1 rounded text-xs font-medium transition-colors ${
                          mob.is_hidden
                            ? "bg-red-100 text-red-600 hover:bg-red-200"
                            : "bg-green-100 text-green-700 hover:bg-green-200"
                        }`}
                      >
                        {mob.is_hidden ? "숨김" : "노출"}
                      </button>
                    </td>
                    <td className="text-right text-xs text-dim max-lg:row-start-3 max-lg:col-start-3 lg:px-3 lg:py-2"><span className="lg:hidden">드롭 </span>{mob.drop_count}</td>
                    <td className="lg:px-3 lg:py-2 text-center">
                      <button
                        aria-label={`${mob.name_kr || mob.name} 삭제`}
                        onClick={() => handleDelete(mob)}
                        disabled={busy}
                        className="min-h-11 px-3 py-1 rounded text-xs bg-surface2 text-mush hover:underline transition-colors disabled:opacity-40"
                      >
                        {actionLoading === mob.id ? "처리 중" : "삭제"}
                      </button>
                    </td>
                  </tr>
                );
              })}
              {mobs.length === 0 && (
                <tr>
                  <td colSpan={9} className="text-center py-10 text-dim">
                    데이터가 없습니다.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      <Pagination page={page} totalPages={Math.ceil(total / perPage)} onChange={(p) => { setPage(p); window.scrollTo(0, 0); }} />
    </div>
  );
}
