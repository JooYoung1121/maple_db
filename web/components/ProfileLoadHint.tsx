"use client";

import { useEffect, useState } from "react";
import { MY_MAPLE_UPDATED_EVENT, readProfileCalcPreset, type ProfileCalcPreset } from "@/lib/myMaple";

/** 마이페이지 프로필(계열·세부 직업·레벨)을 계산기에 불러오는 안내 띠. 프로필이 없으면 렌더하지 않는다. */
export default function ProfileLoadHint({ onApply }: { onApply: (preset: ProfileCalcPreset) => void }) {
  const [preset, setPreset] = useState<ProfileCalcPreset | null>(null);
  const [applied, setApplied] = useState(false);

  useEffect(() => {
    const load = () => {
      try {
        setPreset(readProfileCalcPreset());
      } catch {
        setPreset(null);
      }
    };
    load();
    window.addEventListener(MY_MAPLE_UPDATED_EVENT, load);
    return () => window.removeEventListener(MY_MAPLE_UPDATED_EVENT, load);
  }, []);

  if (!preset) return null;
  return (
    <div className="mb-4 flex flex-col gap-2 border-2 border-skill/50 bg-[color-mix(in_srgb,var(--c-skill)_9%,transparent)] px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
      <p className="text-sm">
        <span aria-hidden>🍁</span> 내 메랜 프로필의 <strong>{preset.label}</strong>
        {applied ? "을 적용했어요." : "을 불러올 수 있어요."}
      </p>
      <button
        onClick={() => {
          onApply(preset);
          setApplied(true);
        }}
        className="text-left text-xs font-semibold text-skill hover:underline sm:text-right"
      >
        직업·레벨 적용
      </button>
    </div>
  );
}
