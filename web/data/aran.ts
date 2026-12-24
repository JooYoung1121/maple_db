import guide from "./aranGuide.json";

/** 표 자료는 scripts/export_aran_guide.py 가 DB에서 뽑는다. 여기는 사람이 쓴 설명만 둔다. */
export const ARAN_GUIDE = guide;

export type Evidence = "official" | "original" | "unknown";

export const ARAN_SOURCES = [
  { label: "메이플랜드 12/24 패치노트 · 아란 출시, 스킬 조정", href: "https://maple.land/board/notices/eprczvb2pqzqttbcvsujojpa" },
  { label: "메이플랜드 · 아란 성장 지원 이벤트", href: "https://maple.land/board/events/h0yilmafqk7vvi0yiqo4t8m2" },
  { label: "메이플랜드 5/19 테스트 서버 공지", href: "https://maple.land/board/notices/zarq8pvdw1l304ktu78aqqt9" },
  { label: "KMS 1.2.78 공지 (2009-07-09 아란 출시)", href: "https://maplestory.nexon.com/News/Update/104" },
  { label: "넥슨 아카이브 · 2009년 아란 장비와 훈장", href: "https://archive.maplestory.nexon.com/MapleArt/Story/22687007?p=17&c=3" },
  { label: "기분안기모띠 · 아란 마스터리북 드롭", href: "https://maplekibun.tistory.com/99" },
] as const;

export const ARAN_COMMANDS = [
  { skill: "더블 · 트리플 스윙", input: "공격 키 연타", need: "없음" },
  { skill: "컴뱃 스텝", input: "→ → (같은 방향 두 번)", need: "없음" },
  { skill: "파이널 차지", input: "→ + 공격", need: "트리플 스윙 직후" },
  { skill: "파이널 토스", input: "↑ + 공격", need: "트리플 스윙 직후" },
  { skill: "파이널 블로우", input: "↓ + 공격", need: "트리플 스윙 직후" },
  { skill: "롤링 스핀", input: "↑ ↑ + 공격", need: "없음" },
  { skill: "콤보 스매쉬", input: "↓ → + 공격", need: "콤보 30" },
  { skill: "콤보 펜릴", input: "↓ → + 공격", need: "콤보 100" },
  { skill: "콤보 템페스트", input: "↓ → + 공격", need: "콤보 200" },
  { skill: "콤보 드레인", input: "↓ ↓ + 공격", need: "콤보 30" },
  { skill: "콤보 배리어", input: "↓ ↓ + 공격", need: "콤보 200" },
] as const;

export const ARAN_ADVANCEMENTS = [
  { level: 10, name: "1차", quests: "다섯 명의 영웅 → 폴암을 사용하던 영웅", task: "리엔의 거대한 폴암 확인" },
  { level: 30, name: "2차", quests: "무기는 주인을 기다린다 → 염원의 거울 → 최고의 무기를 찾아", task: "흉터곰에게서 자격의 증표 30개" },
  { level: 70, name: "3차", quests: "무기는 주인을 귀찮게 한다 → 도둑을 잡아라! → 홍주옥 만들기 → 예티와의 우정", task: "도둑까마귀 처치, 홍주옥 1개" },
  { level: 120, name: "4차", quests: "무기는 주인에게 싸움을 건다? → 폭주 폴암 잠재우기", task: "폭주한 마하 처치" },
  { level: 200, name: "만렙", quests: "무기는 주인을 인정한다", task: "영웅 아란 훈장 · 영웅의 메아리" },
] as const;

/** 스킬 찍는 순서 — 기분안기모띠의 빅뱅 전 KMS 글(97번)을 요약 */
export const ARAN_BUILD = [
  { branch: "1차", order: "더블 스윙 20 → 컴뱃 스텝 15 → 콤보 어빌리티 10 → 폴암 부스터" },
  { branch: "2차", order: "트리플 스윙 20 → 폴암 마스터리 20 → 콤보 스매쉬 20 → 콤보 드레인 20 → 나머지" },
  { branch: "3차", order: "풀 스윙은 퀘스트를 끝내는 대로 → 콤보 크리티컬 → 파이널 토스 → 콤보 펜릴 → 스마트 넉백 → 스노우 차지" },
  { branch: "4차", order: "오버 스윙 → 파이널 블로우 → 콤보 템페스트 → 하이 마스터리 → 프리즈 스탠딩 → 콤보 배리어 → 메이플 용사 → 하이 디펜스" },
] as const;

export const ARAN_WOLF = [
  { level: 50, name: "아기 늑대", cost: "물개고기 50 · 주니어 예티의 가죽 50 · 1,000만 메소" },
  { level: 100, name: "사춘기", cost: "석회가루병 · 먹물병 · 전기버터구이 각 200 · 4,000만 메소" },
  { level: 150, name: "늑대의 심장", cost: "늑대의 시험 통과 · 8,000만 메소" },
  { level: 200, name: "마지막 진화", cost: "'무기는 주인을 인정한다' 완료" },
] as const;

export const ARAN_ADDITIONS: { title: string; body: string; evidence: Evidence }[] = [
  { title: "드롭", evidence: "original", body: "12/24 패치노트에 새 드롭은 나오지 않았습니다. 원작에서는 마스터리북 14종과 스킬북 4종이 기존 몬스터의 드롭에 추가됐습니다. 리엔 전용 장비가 필드에서 떨어진다는 자료는 찾지 못했습니다." },
  { title: "퀘스트", evidence: "original", body: "아란 전용 퀘스트 103종을 찾았습니다. 전직 · 블랙윙 스토리 · 류호 라이딩이 중심입니다." },
  { title: "파티퀘스트", evidence: "original", body: "12/24 패치노트와 원작의 아란 출시 공지 어디에도 새 파티퀘스트가 없습니다." },
  { title: "이벤트", evidence: "official", body: "아란 성장 지원 이벤트와 황금사원이 2027년 2월 1일 0시까지 열립니다." },
];

export const ARAN_TO_CHECK = [
  "패치노트가 조정한 6종을 뺀 나머지 스킬 수치",
  "조정된 스킬의 중간 레벨 값 (마스터 레벨 값만 공개)",
  "공격 데미지를 맞은 몬스터들이 나눠 받는 방식이 그대로인지",
  "스킬북 · 마스터리북이 실제로 어느 몬스터에게서 나오는지 (몬스터북 확인)",
  "'정보원의 일' · '인형사의 초대' · '인형사를 퇴치하라!'의 조건과 보상",
  "콤보 이벤트 훈장을 받는 콤보 수 (원작은 50 · 200 · 500)",
] as const;

export const ARAN_EVENTS = [
  { title: "아란 성장 지원 상자", who: "Lv.10 이상 아란", npc: "리엔 · 리린", reward: "경험치 3배 쿠폰(15분) 4장씩, 하루 1번 · 총 10번" },
  { title: "아란 오픈 기념 선물", who: "모든 직업 · 계정당 1번", npc: "리엔 · 리린", reward: "경험치 3배 쿠폰(15분) 10장" },
  { title: "리린의 선물", who: "Lv.80 달성한 아란", npc: "각 마을 · 메이플 운영자", reward: "리린의 반지 (계정 내 이동만 가능)" },
  { title: "콤보 능력자를 찾아라", who: "Lv.15 이상 아란", npc: "각 마을 · 카산드라", reward: "콤보 매니아 · 콤보의 달인 · 콤보왕 훈장" },
] as const;
