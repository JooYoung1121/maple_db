import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/skill-quests");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
