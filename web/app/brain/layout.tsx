import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/brain");

export default function BrainLayout({ children }: { children: React.ReactNode }) {
  return children;
}
