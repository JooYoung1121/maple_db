import type { Metadata } from "next";
import { detailMetadata } from "@/lib/og";

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  return detailMetadata("skill", (await params).id, "/skills");
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
