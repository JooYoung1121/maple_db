"use client";

import { useState } from "react";
import { entityIconUrl, type IconEntity } from "@/lib/icons";

// 이름 옆에 쓰는 장식용 이미지. 로딩 실패 시에도 같은 공간을 유지한다.
export default function EntityIcon({ type, id, size = 32 }: {
  type: IconEntity;
  id: number;
  size?: number;
}) {
  const src = entityIconUrl(type, id);
  const [failed, setFailed] = useState<string>();
  return (
    <span aria-hidden="true" style={{ width: size, height: size }}
      className="inline-flex shrink-0 items-center justify-center overflow-hidden text-dim">
      {failed === src ? (size >= 40 ? <span className="text-center text-xs leading-tight">이미지<br />없음</span> : "◇") : (
        <img src={src} alt="" loading="lazy" onError={() => setFailed(src)}
          className="pointer-events-none min-h-0 min-w-0 h-full w-full object-contain [image-rendering:pixelated]" />
      )}
    </span>
  );
}
