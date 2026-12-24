import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/dojo");

export default function DojoLayout({ children }: { children: React.ReactNode }) {
  return children;
}
