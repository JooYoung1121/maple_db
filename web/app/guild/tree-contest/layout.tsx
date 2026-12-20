import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "트리 꾸미기 콘테스트 · 추억길드",
  description: "추억길드 크리스마스 트리 꾸미기 팀전 — 참가 신청 · 디스코드 인증 투표",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
