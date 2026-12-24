import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/mob-cards");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
