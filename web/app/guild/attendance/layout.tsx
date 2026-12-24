import { pageMetadata } from "@/lib/og";

export const metadata = pageMetadata("/guild/attendance");

export default function AttendanceLayout({ children }: { children: React.ReactNode }) {
  return children;
}
