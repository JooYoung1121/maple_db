import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/quest-roadmap");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
