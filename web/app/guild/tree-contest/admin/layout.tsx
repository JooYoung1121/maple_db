import { privateMetadata } from "@/lib/og";

export const metadata = privateMetadata("트리 콘테스트 관리");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
