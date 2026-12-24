import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/tespia-bosses");

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
