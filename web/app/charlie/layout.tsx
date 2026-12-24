import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/charlie");

export default function CharlieLayout({ children }: { children: React.ReactNode }) {
  return children;
}
