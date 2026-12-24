import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/scroll");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
