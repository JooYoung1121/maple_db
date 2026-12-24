import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/chaos");

export default function ChaosLayout({ children }: { children: React.ReactNode }) {
  return children;
}
