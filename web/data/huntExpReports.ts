/** 원문 본문 대조: 2026-12-01, 황금사원은 2026-12-26 영상 화면 대조. 공식/통제 실험이 아닌 커뮤니티 보고값. */
export interface HuntExpReport {
  id: string; map: string; mode: "solo" | "party"; job: string; level: string;
  min: number; max: number | null; lowerBound?: boolean;
  party: string; buffs: string; equipment: string;
  evidence: "이용자 조사" | "개인 경험담" | "제보 모음 영상" | "직접 촬영 영상"; published: string; source: string;
  /** 잰 시간. 없으면 "측정 시간 미기재"로 보여준다 */
  measured?: string;
}
const survey = {
  job: "스트라이커 육성 안내", evidence: "이용자 조사" as const,
  published: "2026-11-11", source: "https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4083530",
  buffs: "경쿠·홀리 심볼 여부 미기재", equipment: "개별 스펙 미기재",
};
/** 종합게임정보통이 아카라이브 · 디시 제보를 모은 영상. 기록 원문은 영상 화면에 적힌 글 번호로 찾을 수 있다. */
const temple = (cave: number) => ({ map: `황금사원 도깨비 동굴${cave}`, mode: "solo" as const, party: "혼자 입장 · 한 판 30분", evidence: "제보 모음 영상" as const });
const PART1 = { published: "2026-12-24", source: "https://youtu.be/fmw4aFrACl8?t=" }, PART2 = { published: "2026-12-25", source: "https://youtu.be/XmZwEZrK9tw?t=" };
export const HUNT_EXP_REPORTS: HuntExpReport[] = [
  { ...survey, id: "theme-solo-survey", map: "판타지 테마파크3", mode: "solo", level: "64+ 추천 구간", min: 23000, max: 60000, party: "솔플", equipment: "메이플 골든 크로 권장 · 조사 대상별 스펙 미기재" },
  { ...survey, id: "theme-party-survey", map: "판타지 테마파크3", mode: "party", level: "82+ 추천 구간", min: 55000, max: 75000, party: "인원·자리 미기재" },
  { ...survey, id: "spooky-solo-survey", map: "스푸키 월드 입구", mode: "solo", level: "80+ 추천 구간", min: 56000, max: 82000, party: "솔플" },
  { ...survey, id: "spooky-party-survey", map: "스푸키 월드 입구", mode: "party", level: "89+ 추천 구간", min: 90000, max: 130000, party: "인원·자리 미기재" },
  { ...survey, id: "spooky-hs-survey", map: "스푸키 월드 입구", mode: "party", level: "89+ 추천 구간", min: 105000, max: 130000, party: "프리스트 포함 3인 · 자리 미기재", buffs: "홀리 심볼 포함 · 경쿠 여부 미기재" },
  { ...survey, id: "red-solo-survey", map: "빨간코 해적단 소굴3", mode: "solo", level: "60+ 추천 구간", min: 9000, max: null, lowerBound: true, party: "솔플" },
  { id: "theme-striker90", map: "판타지 테마파크3", mode: "solo", job: "스트라이커", level: "90레벨", min: 140000, max: 140000, party: "솔플", buffs: "경험치 2배 기준 · 그 외 버프 미기재", equipment: "백혈귀 착용 · 상세 옵션 미기재", evidence: "개인 경험담", published: "2026-11-09", source: "https://gall.dcinside.com/mgallery/board/view/?id=mapleland&no=4079161" },
  { id: "temple4-aran25", map: "황금사원 원숭이 사원4", mode: "solo", job: "아란", level: "25→29레벨", min: 9480, max: 9480, party: "혼자 입장 · 한 판 30분", buffs: "3배 쿠폰", equipment: "명중 56 (29레벨)", evidence: "직접 촬영 영상", published: "2026-12-26", source: "https://youtu.be/RxYyYNCW_oc?t=1479", measured: "입장 후 약 20분" },
  { ...temple(1), id: "cave1-aran30", job: "아란", level: "30→34레벨", min: 16738, max: 16738, buffs: "3배 쿠폰", equipment: "명중 80", published: PART2.published, source: `${PART2.source}98`, measured: "29분 45초" },
  { ...temple(1), id: "cave1-aran31", job: "아란", level: "31→36레벨", min: 22525, max: 22525, buffs: "3배 쿠폰", equipment: "명중 82~85", published: PART2.published, source: `${PART2.source}108`, measured: "29분 56초" },
  { ...temple(1), id: "cave1-soul40", job: "소울마스터", level: "40→42레벨", min: 28694, max: 28694, buffs: "3배 쿠폰", equipment: "세 방 컷", published: PART1.published, source: `${PART1.source}128`, measured: "30분 53초" },
  { ...temple(2), id: "cave2-aran48", job: "아란", level: "48레벨", min: 36279, max: 36279, buffs: "3배 쿠폰", equipment: "미기재", published: PART2.published, source: `${PART2.source}157`, measured: "11분 21초" },
  { ...temple(2), id: "cave2-soul55", job: "소울마스터", level: "55레벨", min: 28000, max: 30000, buffs: "3배 쿠폰", equipment: "미기재", published: PART1.published, source: `${PART1.source}166`, measured: "15분" },
  { ...temple(3), id: "cave3-knight75", job: "나이트", level: "75레벨", min: 19710, max: 19710, buffs: "쿠폰 없음", equipment: "미기재", published: PART1.published, source: `${PART1.source}203`, measured: "30분 1초" },
  { ...temple(3), id: "cave3-dk78", job: "용기사", level: "78레벨", min: 20000, max: 20000, buffs: "쿠폰 없음", equipment: "미기재", published: PART1.published, source: `${PART1.source}253` },
  { ...temple(3), id: "cave3-bam72", job: "배틀메이지", level: "72레벨", min: 22000, max: 22000, buffs: "쿠폰 없음", equipment: "미기재", published: PART1.published, source: `${PART1.source}246` },
  { ...temple(3), id: "cave3-soul78", job: "소울마스터", level: "78레벨", min: 27000, max: 27000, buffs: "쿠폰 없음", equipment: "미기재", published: PART1.published, source: `${PART1.source}233` },
  { ...temple(3), id: "cave3-crusader74", job: "크루세이더", level: "74→75레벨", min: 40163, max: 40163, buffs: "2배 쿠폰", equipment: "미기재", published: PART2.published, source: `${PART2.source}208`, measured: "24분 1초" },
  { ...temple(3), id: "cave3-ranger81", job: "레인저", level: "81레벨", min: 52000, max: 52000, buffs: "2배 쿠폰", equipment: "미기재", published: PART2.published, source: `${PART2.source}220` },
];
export function formatReportExp(report: HuntExpReport, multiplier = 1): string {
  const format = (n: number) => (n * multiplier).toLocaleString("ko-KR");
  if (report.lowerBound) return `${format(report.min)} 이상`;
  return report.max !== null && report.max !== report.min ? `${format(report.min)}~${format(report.max)}` : `약 ${format(report.min)}`;
}
