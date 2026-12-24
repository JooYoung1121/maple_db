import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/play");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
