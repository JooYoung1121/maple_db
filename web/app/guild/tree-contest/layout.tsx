import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/guild/tree-contest");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
