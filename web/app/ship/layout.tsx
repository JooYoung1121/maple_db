import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/ship");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
