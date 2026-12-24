import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/fee");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
