import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "몇 번 만에 갈까?",
  description: "두 맵 사이 최단 이동 횟수 맞히기 — 매일 5문제",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
