import type { Metadata } from "next";
import pages from "@/data/ogPages.json";
import images from "@/data/ogImages.json";

/* 링크 미리보기(OG) 메타데이터 단일 소스.
 *
 * - 고정 페이지: web/data/ogPages.json 의 제목·설명 + 미리 만든 web/public/og/*.png (scripts/build_og_images.py)
 * - 상세 페이지: /api/og/meta/{kind}/{id} 가 준 이름·설명·이미지 주소. 없거나 API가 실패하면 목록 페이지 것으로 대체한다.
 * - 로그인·관리·팀 공간은 privateMetadata 로 공통 이미지만 쓴다.
 *
 * openGraph 는 하위 세그먼트가 통째로 덮어쓰므로 항상 siteName·images 를 함께 넣는다.
 */
export type OgPath = keyof typeof pages;
export type OgKind = "item" | "mob" | "map" | "npc" | "quest" | "skill" | "event";

export const SITE_NAME = "추억길드 메랜DB";
// 컨테이너 안에서 API는 localhost:8000 (next.config rewrites와 동일한 가정)
const INTERNAL_API = process.env.INTERNAL_API_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function build(title: Metadata["title"], alt: string, description: string, image: string): Metadata {
  const ogImage = { url: image, width: 1200, height: 630, type: "image/png", alt };
  return {
    title,
    description,
    openGraph: { type: "website", locale: "ko_KR", siteName: SITE_NAME, images: [ogImage] },
    twitter: { card: "summary_large_image", images: [ogImage] },
  };
}

// 문자열 제목은 하위 페이지의 "— 추억길드 메랜DB" 접미사를 끊으므로 template 을 함께 넘긴다.
const withSuffix = (title: string) => ({ default: title, template: `%s — ${SITE_NAME}` });

export function pageMetadata(path: OgPath): Metadata {
  const page: { title: string; description: string; absolute?: boolean } = pages[path];
  const title = page.absolute ? { absolute: page.title, template: `%s — ${SITE_NAME}` } : withSuffix(page.title);
  return build(title, page.title, page.description, images[path]);
}

/** 비공개 화면: 내용을 드러내지 않는 제목과 사이트 공통 이미지, 검색 제외 */
export function privateMetadata(title: string): Metadata {
  return { ...build(withSuffix(title), SITE_NAME, "추억길드 전용 화면입니다.", images["/"]), robots: { index: false, follow: false, nocache: true } };
}

export async function detailMetadata(kind: OgKind, key: string, listPath: OgPath): Promise<Metadata> {
  if (!/^[a-z0-9-]{1,100}$/.test(key)) return pageMetadata(listPath);
  try {
    const res = await fetch(`${INTERNAL_API}/api/og/meta/${kind}/${key}`, { cache: "no-store", signal: AbortSignal.timeout(3000) });
    if (!res.ok) return pageMetadata(listPath);
    const meta: { title: string; description: string; image: string } = await res.json();
    return build(withSuffix(meta.title), meta.title, meta.description, meta.image);
  } catch {
    return pageMetadata(listPath);
  }
}
