import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/map-guess");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
