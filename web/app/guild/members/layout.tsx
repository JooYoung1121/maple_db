import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/guild/members");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
