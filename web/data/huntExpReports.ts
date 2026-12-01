/** 원문 본문 대조: 2026-12-01. 공식/통제 실험이 아닌 커뮤니티 보고값. */
export interface HuntExpReport {
  id: string; map: string; mode: "solo" | "party"; job: string; level: string;
  min: number; max: number | null; lowerBound?: boolean;
  party: string; buffs: string; equipment: string;
  evidence: "이용자 조사" | "개인 경험담"; published: string; source: string;
}
const survey = {
  job: "스트라이커 육성 안내", evidence: "이용자 조사" as const,
  published: "2026-11-11", source: "https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4083530",
  buffs: "경쿠·홀리 심볼 여부 미기재", equipment: "개별 스펙 미기재",
};
export const HUNT_EXP_REPORTS: HuntExpReport[] = [
  { ...survey, id: "theme-solo-survey", map: "판타지 테마파크3", mode: "solo", level: "64+ 추천 구간", min: 23000, max: 60000, party: "솔플", equipment: "메이플 골든 크로 권장 · 조사 대상별 스펙 미기재" },
  { ...survey, id: "theme-party-survey", map: "판타지 테마파크3", mode: "party", level: "82+ 추천 구간", min: 55000, max: 75000, party: "인원·자리 미기재" },
  { ...survey, id: "spooky-solo-survey", map: "스푸키 월드 입구", mode: "solo", level: "80+ 추천 구간", min: 56000, max: 82000, party: "솔플" },
  { ...survey, id: "spooky-party-survey", map: "스푸키 월드 입구", mode: "party", level: "89+ 추천 구간", min: 90000, max: 130000, party: "인원·자리 미기재" },
  { ...survey, id: "spooky-hs-survey", map: "스푸키 월드 입구", mode: "party", level: "89+ 추천 구간", min: 105000, max: 130000, party: "프리스트 포함 3인 · 자리 미기재", buffs: "홀리 심볼 포함 · 경쿠 여부 미기재" },
  { ...survey, id: "red-solo-survey", map: "빨간코 해적단 소굴3", mode: "solo", level: "60+ 추천 구간", min: 9000, max: null, lowerBound: true, party: "솔플" },
  { id: "theme-striker90", map: "판타지 테마파크3", mode: "solo", job: "스트라이커", level: "90레벨", min: 140000, max: 140000, party: "솔플", buffs: "경험치 2배 기준 · 그 외 버프 미기재", equipment: "백혈귀 착용 · 상세 옵션 미기재", evidence: "개인 경험담", published: "2026-11-09", source: "https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4079161" },
];
export function formatReportExp(report: HuntExpReport, multiplier = 1): string {
  const format = (n: number) => (n * multiplier).toLocaleString("ko-KR");
  if (report.lowerBound) return `${format(report.min)} 이상`;
  return report.max !== null && report.max !== report.min ? `${format(report.min)}~${format(report.max)}` : `약 ${format(report.min)}`;
}
