import type { Metadata } from "next";
import { detailMetadata } from "@/lib/og";

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  return detailMetadata("map", (await params).id, "/maps");
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
