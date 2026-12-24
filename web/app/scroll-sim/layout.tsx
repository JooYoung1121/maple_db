import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/scroll-sim");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
