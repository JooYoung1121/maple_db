import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/damage");

export default function DamageLayout({ children }: { children: React.ReactNode }) {
  return children;
}
