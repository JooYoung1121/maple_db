import { privateMetadata } from "@/lib/og";

export const metadata = privateMetadata("관리자");

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return children;
}
