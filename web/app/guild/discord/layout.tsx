import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/guild/discord");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
