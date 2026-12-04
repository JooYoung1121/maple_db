import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "몬스터 카드 배틀",
  description: "레벨·HP·경험치를 골라 겨루는 몬스터 카드 대결",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
