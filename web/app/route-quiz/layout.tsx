import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/route-quiz");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
