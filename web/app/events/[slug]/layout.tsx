import type { Metadata } from "next";
import { detailMetadata } from "@/lib/og";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  return detailMetadata("event", (await params).slug, "/events");
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
