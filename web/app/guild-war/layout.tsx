import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/guild-war");

export default function GuildWarLayout({ children }: { children: React.ReactNode }) {
  return children;
}
