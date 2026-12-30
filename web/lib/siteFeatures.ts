export interface SiteFeature {
  href: string;
  label: string;
  icon: string;
  description: string;
  homeLabel?: string;
  /** 통합검색용 별칭 — 라벨/설명에 없는 줄임말·다른 표기 ("파퀘", "필보" 등) */
  keywords?: string[];
}

export interface SiteSection {
  label: string;
  icon?: string; // 사이드 레일 아이콘
  items: SiteFeature[];
}

export const SITE_SECTIONS: SiteSection[] = [
  {
    label: "브레인",
    icon: "🧠",
    items: [
      { href: "/brain", label: "메랜 브레인", homeLabel: "메랜 브레인", icon: "🧠", description: "내 캐릭터 중심 지식 그래프 — 사냥터·퀘스트·드랍 탐색" },
    ],
  },
  {
    label: "마이",
    icon: "🍄",
    items: [
      { href: "/me", label: "마이페이지", icon: "🍄", description: "계정·캐릭터·즐겨찾기·추천을 한 곳에서" },
    ],
  },
  {
    label: "정보",
    icon: "📚",
    items: [
      { href: "/items", label: "아이템", icon: "🗡️", description: "직업·레벨별 장비, 옵션·드롭처", keywords: ["장비", "방어구", "무기", "직업별", "레벨별"] },
      { href: "/mobs", label: "몬스터", icon: "👾", description: "일반 몬스터, 보스" },
      { href: "/bosses", label: "보스", icon: "💀", description: "보스 공략 정보" },
      { href: "/maps", label: "맵", icon: "🗺️", description: "사냥터, 마을, 던전" },
      { href: "/npcs", label: "NPC", icon: "🧑", description: "상점, 퀘스트 NPC" },
      { href: "/quests", label: "퀘스트", icon: "📜", description: "메인, 서브 퀘스트" },
      { href: "/quest-roadmap", label: "퀘스트 로드맵", icon: "🧭", description: "레벨별 퀘스트 진행 가이드" },
      { href: "/skills", label: "스킬", icon: "✨", description: "직업별 스킬 정보" },
      { href: "/route", label: "길찾기", icon: "🧭", description: "맵 사이 최단 이동 경로 — 포털·배·NPC 이동 포함", keywords: ["길찾기", "가는 법", "가는길", "경로", "이동", "네비", "어떻게 가"] },
      { href: "/drop-search", label: "획득 경로", icon: "🔎", description: "아이템 → 몬스터 → 출현 맵" },
      { href: "/maker", label: "메이커", icon: "⚒️", description: "제작 정보 · 강화 시뮬 · 재료 획득 · 보석 가성비", keywords: ["제작", "메이커 스킬", "강화 시뮬", "명예의전당", "보석"] },
      { href: "/market", label: "아이템 시세", icon: "💰", description: "메팁 집계 시세 · 일·주·월 가격 추이", keywords: ["시세", "가격", "거래소", "메소", "경매장", "가성비", "매물 비교"] },
      { href: "/differences", label: "원작 차이", icon: "ⓘ", description: "메이플랜드 변경점 · 원작 수치 대조" },
    ],
  },
  {
    label: "계산기",
    icon: "🧮",
    items: [
      { href: "/damage", label: "스공 계산기", homeLabel: "스공 계산기", icon: "🧮", description: "스탯·메용·도핑 반영" },
      { href: "/scroll", label: "주문서 계산기", homeLabel: "주문서", icon: "📖", description: "성공 확률 · 기대값 · 주문서 스탯표", keywords: ["주문서 확률", "작 확률", "올작 확률"] },
      { href: "/exp", label: "경험치 계산기", homeLabel: "경험치", icon: "📈", description: "레벨업 계산" },
      { href: "/nhit", label: "엔방컷 계산기", homeLabel: "엔방컷", icon: "⚔️", description: "젠컷 계산" },
      { href: "/fee", label: "공대 분배 계산기", homeLabel: "공대 분배", icon: "🪙", description: "보스 드랍 N빵 정산 · 사망 패널티 · 인센티브", keywords: ["분배금", "N빵", "정산", "패널티", "인센티브", "사망 차감"] },
    ],
  },
  {
    label: "시뮬레이터",
    icon: "🧪",
    items: [
      { href: "/chaos", label: "혼줌 시뮬레이터", icon: "🌀", description: "혼돈의 주문서 직접 발라보기 · 사용 내역·비용 · 기대값 분포", keywords: ["혼줌", "혼돈의 주문서", "검은색 허리띠", "허리띠작", "혼줌작", "무릉 허리띠", "혼줌 비용"] },
      { href: "/scroll-sim", label: "주문서 시뮬레이터", icon: "🎲", description: "주문서 작 연출 무대 · 사용 내역·비용 · 트별 기록 · 랭킹", keywords: ["주문서작", "작 시뮬", "올작", "주문서 시뮬", "주문서 바르기", "작 비용"] },
      { href: "/reverse-sim", label: "리버스 시뮬레이터", icon: "🔁", description: "리버스 무기 기대값 · 드래곤 무기(모스) 제작 · 보석 가공 시뮬", keywords: ["리버스", "촉매", "보석 가공", "메이커 시뮬", "리버스 기대값", "드래곤 무기", "모스", "드래곤의 비늘", "드래곤의 영혼", "110제"] },
      { href: "/skill-sim", label: "스킬 시뮬레이터", icon: "✨", description: "직업별 스킬 빌드 설계" },
      { href: "/gear-sim", label: "장비 세팅", icon: "🧰", description: "장비 조합 스탯 · 데미지 시뮬" },
      { href: "/codi", label: "코디 시뮬레이터", icon: "🎨", description: "헤어 · 성형 · 장비 입혀보기" },
    ],
  },
  {
    label: "가이드",
    icon: "📖",
    items: [
      { href: "/guide", label: "사이트 사용 안내", icon: "🍁", description: "메랜 할 때, 이렇게 써보세요 — 필요한 기능부터 3단계로", keywords: ["사용법", "처음", "안내", "튜토리얼", "사이트 소개"] },
      { href: "/pq", label: "파티퀘스트", icon: "🏰", description: "PQ 공략 및 보상", keywords: ["파퀘"] },
      { href: "/pq/amorian-solver", label: "웨딩 파퀘 조합", icon: "🪢", description: "아모리안 밧줄·발판 퍼즐 풀이와 이동 안내", keywords: ["아모리아", "아모리안", "엘리아스", "웨딩", "결혼", "파퀘", "조합표", "발판", "밧줄", "솔버"] },
      { href: "/neo-tokyo", label: "네오도쿄 가이드", icon: "🌆", description: "Part. 1 입장 · 맵 · 몬스터 · 드롭 · 퀘스트 · 제작", keywords: ["네오도쿄", "크리스탈 일비", "크일비", "은화", "베르가모트", "아키하바라"] },
      { href: "/hunt", label: "사냥터 추천", icon: "🎯", description: "레벨별 사냥터 가이드" },
      { href: "/hp-exp", label: "체경비 사냥터", icon: "🩸", description: "체력 대비 경험치로 찾는 꿀 사냥터 — 맵별 마릿수·분포 기반", keywords: ["체경비", "체경", "효율", "꿀몹", "꿀맵", "가성비"] },
      { href: "/leveling", label: "직업별 사냥터", icon: "🗺️", description: "직업·레벨 구간별 육성 루트", keywords: ["육성", "레벨링"] },
      { href: "/events", label: "이벤트 정리", icon: "🗂️", description: "진행 중 이벤트 요약 · 아카이브" },
      { href: "/job", label: "전직 가이드", icon: "📋", description: "직업별 전직 경로" },
      { href: "/skill-quests", label: "스킬 획득 퀘스트", icon: "📚", description: "직업별 스킬 해금 · 선행 퀘스트 · 준비물 · 진행 순서", keywords: ["제네시스", "리저렉션", "스킬퀘", "직업퀘", "스킬북", "용사의 의지", "기분안기모띠"] },
      { href: "/battle-mage", label: "배틀메이지 가이드", homeLabel: "배틀메이지", icon: "⚙️", description: "스킬 · 마북 드롭 · 에델슈타인 퀘스트 · 육성", keywords: ["배메", "레지스탕스", "마북", "에델슈타인"] },
      { href: "/aran", label: "아란 가이드", homeLabel: "아란", icon: "❄️", description: "스킬 · 마북 드롭 · 전직 · 퀘스트 · 류호 · 장비", keywords: ["아란", "리엔", "류호", "폴암", "마하", "리린", "콤보", "마북"] },
      { href: "/medals", label: "훈장 가이드", icon: "🎖️", description: "탐험가 · 기부왕 · 무릉 한정 훈장" },
      { href: "/quest-specialist", label: "퀘스트 스페셜리스트", icon: "🏅", description: "퀘스트 800개 훈장 — 레벨 제한 퀘 · 전달형 즉시 완료 · 연계 준비물 총량", keywords: ["퀘스페", "훈장", "800", "퀘스트 훈장", "달리어", "칭호"] },
      { href: "/ship", label: "배 시간표", icon: "🚢", description: "정기선 운항 시간", keywords: ["페리"] },
      { href: "/trap", label: "함정 타이머", homeLabel: "트랩 타이머", icon: "⏱️", description: "트랩 주기 타이머" },
      { href: "/wedding", label: "결혼 시스템", icon: "💍", description: "준비물 · 절차 · 채플 vs 대성당 · 하객 보상", keywords: ["웨딩"] },
      { href: "/charlie", label: "찰리중사 교환", icon: "🪖", description: "물물교환 보상표 · 확률 · 시세 효율 계산" },
    ],
  },
  {
    label: "보스 · 원정대",
    icon: "🐲",
    items: [
      { href: "/horntail", label: "혼테일 공략", icon: "🐲", description: "패턴 · 직업별 준비물 · 파츠별 딜 위치", keywords: ["혼텔", "보스 공략"] },
      { href: "/pinkbean", label: "핑크빈 공략", icon: "🫘", description: "시간의 신전 원정대 보스 — 입장 경로 · 석상 6단계 · 클리어 가능성 분석", keywords: ["핑크빈", "시간의 신전", "신들의 황혼", "원정대", "시조", "타임리스", "리버스"] },
      { href: "/boss-timer", label: "보스 타이머", icon: "🐉", description: "혼테일 · 카쿰 · 사냥 — 입장 순서(유혹 순번) · 리저 · 벞해 쿨타임 공유", keywords: ["카쿰 타이머", "혼테일 타이머", "리저 타이머", "쿨타임", "원정대 관리", "공대 편성", "유혹 순번", "입장 순서"] },
      { href: "/boss-timer?boss=hunt", label: "사냥 타이머", icon: "⏲️", description: "파티 버프(심볼·샤프·메용) 리버프 · 파티원 입장 공유 타이머", keywords: ["사냥 타이머", "홀리심볼", "심볼", "샤프", "메용", "버프 타이머", "리버프"] },
      { href: "/field-boss", label: "필드보스 채널", icon: "👑", description: "처치 채널 · 시각 공유로 젠 로테이션", keywords: ["필보"] },
      { href: "/dojo", label: "무릉도장 공략", icon: "🥋", description: "38층 · 점수 효율 계산기 · 파티 조합" },
      { href: "/guild-war", label: "길드대항전", icon: "⚔️", description: "샤레니안 공략 · 상자 배분 · 제물 솔버 · 분배 정산", keywords: ["길드전"] },
    ],
  },
  {
    label: "커뮤니티",
    icon: "💬",
    items: [
      { href: "/news", label: "공홈 소식", homeLabel: "메랜 공홈 소식", icon: "📰", description: "메이플랜드 공지·이벤트" },
      { href: "/weekly", label: "주간 메랜", icon: "🗞️", description: "한 주의 공식·커뮤니티 소식" },
      { href: "/channels", label: "채널 · 커뮤니티", icon: "📺", description: "메랜 방송 · 영상 · 공식 Discord 모음" },
      { href: "/recruit-card", label: "구인구직 카드", icon: "🪧", description: "스탯창·캐릭터 캡쳐로 공대 구인·구직 홍보 카드 제작 — AI 일러스트 변환(베타)", keywords: ["구직", "구인", "공대 모집", "홍보", "카드 메이커", "포스터"] },
      { href: "/bimae", label: "비매박제", icon: "🚫", description: "비매 유저 신고" },
      { href: "/community", label: "투표", icon: "🗳️", description: "유저 투표 참여" },
      { href: "/version", label: "업데이트 소식", icon: "🧾", description: "사이트 변경 내역" },
    ],
  },
  {
    label: "놀이터",
    icon: "🎮",
    items: [
      { href: "/playground", label: "놀이터 모아보기", icon: "🎮", description: "오늘의 게임 · 파티 도구 · 최근 플레이" },
      { href: "/play", label: "룰렛 · 주사위", icon: "🎰", description: "룰렛, 주사위 굴리기" },
      { href: "/liar", label: "라이어게임", icon: "🤥", description: "제시어를 모르는 한 명 찾기 · 방 코드로 3~20명", keywords: ["라이어", "바보 라이어", "바보모드", "파티 게임", "제시어"] },
      { href: "/lotto", label: "로또", icon: "🎱", description: "랜덤 번호 생성" },
      { href: "/fortune", label: "오늘의 운세", icon: "🔮", description: "메이플 운세 보기" },
      { href: "/quiz", label: "메이플 퀴즈", icon: "❓", description: "스피드퀴즈 · 실루엣 퀴즈" },
      { href: "/daily-mob", label: "오늘의 몬스터", icon: "👾", description: "매일 바뀌는 몬스터 추리" },
      { href: "/highlow", label: "메랜 하이로우", icon: "📈", description: "레벨·HP·EXP 높낮이 연승" },
      { href: "/map-guess", label: "미니맵 어디게?", icon: "🗺️", description: "미니맵 모양으로 장소 추리" },
      { href: "/drop-chain", label: "드랍 연결 퍼즐", icon: "🔗", description: "몬스터·드랍템·사냥터 연결" },
      { href: "/route-quiz", label: "몇 번 만에 갈까?", icon: "🧭", description: "두 맵 사이 최단 이동 횟수 맞히기 · 매일 5문제", keywords: ["길찾기 퀴즈", "포털", "맵 퀴즈"] },
      { href: "/mob-cards", label: "몬스터 카드 배틀", icon: "🃏", description: "레벨·HP·경험치로 겨루는 몬스터 카드 대결", keywords: ["카드 게임", "몬스터 카드", "컴퓨터 대전"] },
      { href: "/mapletle", label: "추억틀", icon: "🌡️", description: "단어 유사도로 메랜 단어 추리" },
      { href: "/worldcup", label: "이상형 월드컵", icon: "🏆", description: "몬스터 · 코디템 최애 뽑기" },
      { href: "/versus", label: "대전 게임", icon: "⚔️", description: "오목 · 짝맞추기 · 원카드 · 윷놀이" },
      { href: "/chosung", label: "초성퀴즈 검색기", icon: "🔤", description: "초성으로 메랜 이름 찾기" },
      { href: "/ox", label: "OX퀴즈 족보", icon: "⭕", description: "3주년 토요일 OX퀴즈 문제·정답 검색", keywords: ["ox", "오엑스", "3주년", "추억의 이벤트"] },
      { href: "/museum", label: "이세계 도감", icon: "🗃️", description: "메랜에 없는 몹·아이템 구경" },
    ],
  },
  {
    label: "유물창고",
    icon: "🏺",
    items: [
      { href: "/tespia-bosses", label: "테스피아 2.0 보스", icon: "🏺", description: "2.0 오픈 전 미리보기 — 역할을 다한 자료 보존", keywords: ["아카이브", "유물", "테스피아"] },
    ],
  },
  {
    label: "추억길드",
    icon: "🍁",
    items: [
      { href: "/guild", label: "공지 · 이벤트", icon: "📢", description: "길드 공지사항" },
      { href: "/guild/contests", label: "길드 이벤트", icon: "🎉", description: "운영진이 여는 이벤트 — 참가 · 투표 · 지난 결과", keywords: ["이벤트", "콘테스트", "투표", "대회"] },
      { href: "/guild/contests/admin", label: "길드 이벤트 관리", icon: "⚙️", description: "운영진 — 이벤트 만들기 · 발행 · 편집 · 종료", keywords: ["관리", "이벤트", "발행"] },
      { href: "/guild/tree-contest", label: "트리 꾸미기 콘테스트", icon: "🎄", description: "크리스마스 팀전 — 참가 신청 · 길드원 투표", keywords: ["크리스마스", "트리", "투표", "시조"] },
      { href: "/guild/tree-contest/preview", label: "트리 배치 미리보기", icon: "🎨", description: "장식 아이콘을 트리 위에 놓아 보기 · 팀원끼리 공유", keywords: ["크리스마스", "트리", "장식", "미리보기"] },
      { href: "/guild/events", label: "이벤트 모집", icon: "🎪", description: "유저 주최 이벤트 — 지원 · 룰렛 추첨" },
      { href: "/guild/members", label: "길드원 명단", icon: "👥", description: "길드원 정보" },
      { href: "/guild/attendance", label: "출석부", icon: "📋", description: "출석 체크 · 월간 랭킹" },
      { href: "/guild/boss", label: "보스", icon: "🐉", description: "보스 파티 · 기록" },
      { href: "/guild/board", label: "자유게시판", icon: "💬", description: "길드원 소통" },
      { href: "/guild/info", label: "정보공유", icon: "📚", description: "길드 공략과 자료 공유", keywords: ["공략 게시판", "정보 게시판"] },
      { href: "/edits", label: "데이터 수정 제안", icon: "✏️", description: "틀린 정보 고치기 · 내 제안 · AI 앱(MCP) 연결", keywords: ["수정", "제보", "오류 신고", "MCP", "클로드", "AI 연결"] },
      { href: "/edits/admin", label: "수정 제안 승인", icon: "✅", description: "운영진 — 제안 검토 · 승인 · 되돌리기", keywords: ["관리", "승인", "검토"] },
      { href: "/guild/discord", label: "디스코드 봇", icon: "🤖", description: "대화형 챗봇 · 알림 설정" },
    ],
  },
];

export const ALL_SITE_FEATURES = SITE_SECTIONS.flatMap((section) => section.items);

export const SEARCH_TYPE_META: Record<string, {
  label: string;
  path: string;
  bg: string;
  text: string;
}> = {
  item: { label: "아이템", path: "/items", bg: "bg-blue-100 dark:bg-blue-950", text: "text-blue-700 dark:text-blue-300" },
  mob: { label: "몬스터", path: "/mobs", bg: "bg-red-100 dark:bg-red-950", text: "text-red-700 dark:text-red-300" },
  map: { label: "맵", path: "/maps", bg: "bg-green-100 dark:bg-green-950", text: "text-green-700 dark:text-green-300" },
  npc: { label: "NPC", path: "/npcs", bg: "bg-purple-100 dark:bg-purple-950", text: "text-purple-700 dark:text-purple-300" },
  quest: { label: "퀘스트", path: "/quests", bg: "bg-yellow-100 dark:bg-yellow-950", text: "text-yellow-800 dark:text-yellow-200" },
  skill: { label: "스킬", path: "/skills", bg: "bg-cyan-100 dark:bg-cyan-950", text: "text-cyan-800 dark:text-cyan-200" },
  post: { label: "게시판", path: "/guild/info", bg: "bg-orange-100 dark:bg-orange-950", text: "text-orange-700 dark:text-orange-300" },
};

export function featureForPath(pathname: string): SiteFeature | undefined {
  return [...ALL_SITE_FEATURES]
    .sort((a, b) => b.href.length - a.href.length)
    .find((feature) => pathname === feature.href || pathname.startsWith(`${feature.href}/`));
}

/* ── 통합검색: 사이트 기능/가이드 페이지 매칭 ──
 * 공백·대소문자를 무시하고 라벨 > 별칭 > 설명 순으로 점수를 매긴다.
 * ("카쿰" → 보스 타이머, "무릉" → 무릉도장 공략처럼 검색으로 바로 진입하는 용도) */
export function searchFeatures(q: string, limit = 5): SiteFeature[] {
  const norm = (s: string) => s.toLowerCase().replace(/\s+/g, "");
  const nq = norm(q);
  if (!nq) return [];
  const scored: { feature: SiteFeature; score: number }[] = [];
  for (const feature of ALL_SITE_FEATURES) {
    const label = norm(feature.label + (feature.homeLabel ?? ""));
    let score = 0;
    if (label.includes(nq)) score = label.startsWith(nq) ? 3 : 2.5;
    else if ((feature.keywords ?? []).some((k) => norm(k).includes(nq))) score = 2;
    else if (norm(feature.description).includes(nq)) score = 1;
    if (score > 0) scored.push({ feature, score });
  }
  scored.sort((a, b) => b.score - a.score);
  return scored.slice(0, limit).map((s) => s.feature);
}
