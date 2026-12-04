import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "길찾기",
  description: "맵 사이 최단 이동 경로 — 포털·배·NPC 이동 포함",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
