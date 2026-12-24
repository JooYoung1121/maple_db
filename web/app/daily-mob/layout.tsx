import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/daily-mob");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
