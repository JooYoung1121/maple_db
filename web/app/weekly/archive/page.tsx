import { pageMetadata } from "@/lib/og";
import WeeklyArchiveClient from "./WeeklyArchiveClient";

export const metadata = pageMetadata("/weekly/archive");

export default function WeeklyArchivePage() {
  return <WeeklyArchiveClient />;
}
