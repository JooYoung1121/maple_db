import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/fortune");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
