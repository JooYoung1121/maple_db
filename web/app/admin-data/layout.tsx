import { privateMetadata } from "@/lib/og";

export const metadata = privateMetadata("관리자 데이터");

export default function AdminDataLayout({ children }: { children: React.ReactNode }) {
  return children;
}
