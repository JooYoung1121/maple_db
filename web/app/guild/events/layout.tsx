import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/guild/events");

export default function GuildEventsLayout({ children }: { children: React.ReactNode }) {
  return children;
}
