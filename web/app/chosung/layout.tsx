import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/chosung");

export default function ChosungLayout({ children }: { children: React.ReactNode }) {
  return children;
}
