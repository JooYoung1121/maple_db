import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/recruit-card");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
