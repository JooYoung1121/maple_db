import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/quest-specialist");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
