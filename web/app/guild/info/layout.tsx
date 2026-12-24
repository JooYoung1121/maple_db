import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/guild/info");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
