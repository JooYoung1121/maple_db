import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/horntail");

export default function HorntailLayout({ children }: { children: React.ReactNode }) {
  return children;
}
