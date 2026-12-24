import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/differences");

export default function DifferencesLayout({ children }: { children: React.ReactNode }) {
  return children;
}
