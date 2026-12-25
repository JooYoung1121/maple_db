"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { SITE_SECTIONS } from "@/lib/siteFeatures";

const catalog = SITE_SECTIONS.find((section) => section.label === "정보")?.items ?? [];
const tabs = [
  ["홈", "M3 10 12 3l9 7v11h-6v-7H9v7H3Z"],
  ["도감", "M12 6Q7 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15"],
  ["검색", "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6"],
  ["놀이터", "M6 6h12q3 0 4 12-1 4-6-2H8q-5 6-6 2Q3 6 6 6ZM6 11h4m-2-2v4m7-1h.1m2-2h.1"],
  ["전체", "M4 5h16M4 12h16M4 19h16"],
];

export default function MobileDock({ menu, toggle }: {
  menu: string | null;
  toggle: (target: string | null) => void;
}) {
  const path = usePathname();
  if (path === "/brain" || path.startsWith("/admin") || path.endsWith("/preview")) return null;
  const inCatalog = catalog.some(({ href }) => path === href || path.startsWith(href + "/"));
  return (
    <nav aria-label="빠른 이동" className="mobile-dock fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t-2 border-edge bg-surface pb-[env(safe-area-inset-bottom)] md:hidden">
      {tabs.map(([label, d]) => {
        const href = label === "홈" ? "/" : label === "놀이터" ? "/playground" : null;
        const current = href === path;
        const selected = menu ? menu === label : current || (label === "도감" && inCatalog);
        const className = "flex h-14 flex-col items-center justify-center gap-1 text-xs " +
          (selected ? "bg-surface2 font-bold text-maple" : "text-dim");
        const content = <>
          <svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>
          {label}
        </>;
        return href ? (
          <Link key={label} href={href} className={className} onClick={() => toggle(null)}
            aria-current={current ? "page" : undefined}>{content}</Link>
        ) : (
          <button key={label} className={className} type="button"
            aria-expanded={label === "검색" ? undefined : menu === label}
            aria-controls={label === "검색" ? undefined : "mobile-navigation"}
            onClick={() => {
              if (label === "검색") {
                toggle(null);
                window.dispatchEvent(new Event("open-global-search"));
              } else toggle(menu === label ? null : label);
            }}>{content}</button>
        );
      })}
    </nav>
  );
}
