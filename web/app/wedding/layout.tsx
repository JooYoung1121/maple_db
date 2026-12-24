import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/wedding");

export default function WeddingLayout({ children }: { children: React.ReactNode }) {
  return children;
}
