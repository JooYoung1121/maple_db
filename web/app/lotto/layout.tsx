import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/lotto");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
