import { privateMetadata } from "@/lib/og";

export const metadata = privateMetadata("AI 앱 연결 허용");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
