import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/my-maple");

export default function MyMapleLayout({ children }: { children: React.ReactNode }) {
  return children;
}
