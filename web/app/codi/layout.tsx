import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/codi");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
