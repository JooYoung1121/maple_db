import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "길드 이벤트 · 추억길드",
  description: "추억길드 이벤트 — 진행 중인 이벤트 참가 · 길드원 투표 · 지난 이벤트 결과",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
