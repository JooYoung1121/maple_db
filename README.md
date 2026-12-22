# 메이플랜드 DB

[![GitHub](https://img.shields.io/badge/GitHub-JooYoung1121%2Fmaple__db-blue?logo=github)](https://github.com/JooYoung1121/maple_db)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)
[![Node.js 18+](https://img.shields.io/badge/Node.js-18%2B-green)](https://nodejs.org/)

메이플랜드(MapleStory Pre-BigBang) 게임 데이터 통합 검색 플랫폼 + 계산기/커뮤니티/놀이터 모음입니다.
14,000개 이상의 아이템, 1,877개의 몬스터, 4,771개의 맵, 드롭 정보와 엔방컷·주문서·경험치 계산기를 한곳에서 사용하세요.

**[프로젝트 바로가기](https://github.com/JooYoung1121/maple_db)** · 현재 버전: **v3.3.0**

---

## 주요 기능

### 📊 데이터베이스
- **14,146개 아이템** — 직업별 필터, 카테고리 검색, 드롭 몬스터 정보
- **1,877개 몬스터** — 레벨/보스 필터, 드롭 아이템, 출현 맵 조회
- **4,771개 맵** — 지역별 검색, 출현 몬스터 및 NPC 정보
- **1,598개 NPC** — 위치, 상점 정보 확인
- **3,215개 퀘스트** — 레벨 필터, 상세 조건 조회
- **보스 몬스터 전용 페이지** — 젠타임, 스폰맵, 드롭 정보
- **직업별 스킬 데이터** — 레벨별 스킬 상세 정보
- **한국어/영어 통합 검색** — FTS5 전문검색으로 빠른 결과

### 🧮 계산기 / 도구
- **엔방컷 계산기** — 직업·스킬·스탯 기반 몬스터 N방컷 계산, 몬테카를로 확률 분포
- **사냥터 젠컷 정보** — 11개 주요 사냥터별 직업별 방컷 조건 참조표 (커뮤니티 검증 데이터 포함)
- **주문서 시뮬레이션** — 확률별 성공 시뮬레이터, 스탯 참고표, 강화 랭킹
- **경험치 계산기** — 레벨별 경험치표, 목표 레벨 달성 시간 계산
- **수수료 계산기** — 공대 분배 수수료, 거래 방식별 수수료, 최적 분할 단위

### 🎮 놀이터 (`/play`)
- **🎰 룰렛** — 공평/불공평 모드, SVG 파이 차트 10초 회전 애니메이션
- **🎲 주사위** — 참가자별 3D 주사위 굴리기, 최대 6개, 합산 순위 정렬
- **🎯 핀볼** — box2d-wasm 기반 고품질 물리 엔진 (lazygyu/roulette, MIT), 자동 순위 추출
- **🪜 사다리 타기** — Canvas 10행 사다리, 당첨/꽝 모드·순서 정하기 모드
- **📋 게임 기록** — 모든 게임 결과 서버 저장, 비밀번호 보호 삭제

### 🎲 로또 (`/lotto`)
- **로또 번호 생성기** — 1~45 중 6개 + 보너스 번호, 한국 로또 공식 색상 구슬 UI
- 1·3·5개 세트 동시 생성

### 👥 커뮤니티 (`/community`)
- **투표** — 질문 생성, 실시간 득표율 시각화, IP 기반 중복 방지

### 📰 공지 (`/news`)
- **메이플랜드 공식 공지 자동 수집** — 30분마다 신규 공지 크롤링
- 카테고리 필터 (업데이트/점검/안내/이벤트/제재), 키워드 검색

---

## 기술 스택

| 영역 | 기술 |
|------|------|
| **크롤러** | Python 3.11+, httpx, BeautifulSoup4, Click CLI |
| **API 서버** | FastAPI, SQLite (FTS5 전문검색), uvicorn |
| **프론트엔드** | Next.js 15, React 19, TypeScript, Tailwind CSS 4 |
| **배포** | Docker, docker-compose, Railway |
| **물리 엔진** | box2d-wasm (lazygyu/roulette, MIT) |

### 데이터 소스

- [mapledb.kr](https://mapledb.kr) — 아이템, 몬스터, 맵, NPC, 퀘스트
- [maplekibun.tistory.com](https://maplekibun.tistory.com) — 블로그 공략 및 드롭 정보
- [maplestory.io](https://maplestory.io) — Pre-BigBang (v92) 및 KMS 데이터
- [hidden-street.net](https://bbb.hidden-street.net) — 보스 정보
- [maple.land](https://maple.land) — 공식 공지 (30분 주기 크롤링)
- [lazygyu/roulette](https://github.com/lazygyu/roulette) (MIT) — 핀볼 물리 엔진

---

## 프로젝트 구조

```
maple_db/
├── crawler/                    # 데이터 크롤러
│   ├── config.py              # 크롤링 설정 (URL, rate limit)
│   ├── db.py                  # SQLite 스키마 및 FTS5 인덱싱
│   ├── client.py              # Rate-limited HTTP 클라이언트
│   ├── main.py                # CLI 엔트리포인트
│   ├── parsers/               # 사이트별 HTML/API 파서
│   └── requirements.txt
│
├── api/                        # FastAPI 백엔드
│   ├── main.py                # 앱 설정, CORS, 라우터, /roulette 정적 서빙
│   ├── routes/
│   │   ├── search.py
│   │   ├── items.py / mobs.py / maps.py / npcs.py / quests.py / skills.py
│   │   ├── community.py       # 투표 API
│   │   ├── game_results.py    # 게임 기록 API (룰렛·주사위·핀볼·사다리)
│   │   ├── maple_land.py      # 공지 크롤링 API
│   │   ├── bimae.py           # 비매박제 API
│   │   ├── scroll_rankings.py # 주문서 강화 랭킹
│   │   └── export.py          # Excel/CSV 내보내기
│   └── requirements.txt
│
├── web/                        # Next.js 15 프론트엔드
│   ├── app/
│   │   ├── page.tsx           # 홈
│   │   ├── play/page.tsx      # 놀이터 (룰렛·주사위·핀볼·사다리)
│   │   ├── lotto/page.tsx     # 로또 번호 생성기
│   │   ├── community/page.tsx # 투표
│   │   ├── news/page.tsx      # 공지사항
│   │   ├── nhit/page.tsx      # 엔방컷 계산기
│   │   ├── scroll/page.tsx    # 주문서 시뮬레이션
│   │   ├── exp/page.tsx       # 경험치 계산기
│   │   ├── fee/page.tsx       # 수수료 계산기
│   │   ├── version/page.tsx   # 버전 및 변경 이력
│   │   └── items/ mobs/ maps/ npcs/ quests/ skills/ bosses/ pq/
│   └── next.config.ts         # /api/* /roulette/* 리라이트
│
├── roulette_dist/              # lazygyu/roulette 빌드 (MIT, postMessage 패치)
│
├── scripts/
│   ├── setup.sh               # 의존성 설치 + DB 초기화
│   ├── dev.sh                 # API + 웹 동시 실행 (개발용)
│   └── start.sh               # Railway 배포 시작 스크립트
│
├── data/                      # SQLite DB + 캐시 (git 제외)
├── Dockerfile.railway         # Railway 배포 전용
├── railway.toml               # Railway 설정
└── README.md
```

---

## 빠른 시작

### 1️⃣ 사전 요구사항

- **Python 3.11+** ([다운로드](https://www.python.org/downloads/))
- **Node.js 18+** ([다운로드](https://nodejs.org/))

### 2️⃣ 설치 및 실행

```bash
git clone https://github.com/JooYoung1121/maple_db.git
cd maple_db

# 의존성 설치 + DB 초기화
./scripts/setup.sh

# 게임 데이터 크롤링 (최초 1회, 약 30분)
python -m crawler crawl --all

# 개발 서버 실행
./scripts/dev.sh
```

**실행 완료 후:**
- 웹: http://localhost:3000
- API: http://localhost:8000/api/health
- 핀볼: http://localhost:3000/roulette/

---

## 웹 페이지

| 경로 | 설명 |
|------|------|
| `/` | 홈 — 통합 검색 + 카테고리 카드 |
| `/play` | 놀이터 — 룰렛·주사위·핀볼·사다리 타기 + 게임 기록 |
| `/lotto` | 로또 번호 생성기 |
| `/community` | 커뮤니티 — 투표 |
| `/news` | 메이플랜드 공식 공지 (자동 수집) |
| `/nhit` | 엔방컷 계산기 + 사냥터 젠컷 정보 |
| `/scroll` | 주문서 시뮬레이션 |
| `/exp` | 경험치 계산기 |
| `/fee` | 수수료 계산기 |
| `/items` | 아이템 DB |
| `/mobs` | 몬스터 DB |
| `/bosses` | 보스 몬스터 전용 |
| `/maps` | 맵 DB |
| `/npcs` | NPC DB |
| `/quests` | 퀘스트 DB |
| `/skills` | 스킬 DB |
| `/pq` | 파티 퀘스트 가이드 |
| `/version` | 버전 및 변경 이력 |

---

## API 엔드포인트

### 핵심 API

```http
GET /api/search?q=비파&type=item        # 통합 검색
GET /api/items / /api/items/{id}        # 아이템
GET /api/mobs / /api/mobs/{id}          # 몬스터
GET /api/maps / /api/maps/{id}          # 맵
GET /api/npcs / /api/quests / /api/skills
GET /api/export?type=items&format=xlsx  # Excel/CSV 내보내기
GET /api/health                         # 헬스체크
```

### 게임 기록 API

```http
GET  /api/game-results?game_type=&page=&per_page=   # 목록
POST /api/game-results                               # 저장
     body: { game_type, participants, winner, result }
DELETE /api/game-results/{id}                        # 삭제
     header: X-Admin-Password: <비밀번호>
```

`game_type`: `roulette` | `dice` | `plinko` | `ladder`

### 커뮤니티 API

```http
GET    /api/polls                        # 투표 목록
POST   /api/polls                        # 투표 생성
POST   /api/polls/{id}/vote              # 투표 참여
DELETE /api/polls/{id}                   # 투표 삭제
```

### 주간 메랜 API (주간 뉴스)

```http
GET    /api/weekly-news                  # 과월호 목록
GET    /api/weekly-news/latest           # 최신호
GET    /api/weekly-news/{issue_no}       # 특정 호
GET    /api/weekly-news/sprites?refs=mob:100100,item:2000001   # 스프라이트 해석
GET    /api/weekly-news/material?week_start=YYYY-MM-DD         # 원자재 번들 (admin)
POST   /api/weekly-news                  # 발행 (admin, X-Admin-Password)
PUT    /api/weekly-news/{issue_no}       # 수정 (admin)
DELETE /api/weekly-news/{issue_no}       # 삭제 (admin)
```

---

## 주간 메랜 발행 (주간 뉴스 파이프라인)

공식 공지(maple.land)와 커뮤니티(디시 메이플랜드 갤러리) 원자료를 모아
매주 신문 형식의 "주간 메랜"을 발행한다.

- **원자재 수집**: 디시인사이드는 데이터센터 IP(Railway)를 차단하므로 서버 수집이 아닌
  **로컬 크롤링**으로 진행한다 — `all` 실행 시 공홈+디시를 자동으로 로컬 크롤한다.
  (서버의 `COMMUNITY_CRAWL_INTERVAL_MINUTES` 잡은 남아 있으나 차단으로 0건 수집됨.
  수동 실행: `python -m crawler crawl --type dcinside`)
- **호 생성·발행(주 1회, 로컬)**:

```bash
export WEEKLY_API_BASE=https://<라이브 도메인>   # 없으면 로컬 DB만 사용
export GAME_ADMIN_PASSWORD=<관리자 비밀번호>

python scripts/weekly_news_generate.py crawl
python scripts/weekly_news_generate.py collect --local
# 필요하면 collect --local --supplement /path/to/reviewed-sources.json
python scripts/weekly_news_generate.py research --limit 12
# 작성 에이전트가 원문·첨부를 검토하고 JSON 작성 (CLI 모델은 선택 사항)
python scripts/weekly_news_generate.py generate
# 세션 직접 작성 시 generate 대신:
# python scripts/weekly_news_generate.py import-issue --week-start YYYY-MM-DD --file /path/to/issue.json
python scripts/weekly_news_generate.py render
# 에이전트가 원본 이미지와 images-<주>/previews/의 390px 축소본을 직접 확인
python scripts/weekly_news_generate.py review-images --week-start YYYY-MM-DD --note "실제로 확인한 결과"
python scripts/weekly_news_generate.py audit
python scripts/weekly_news_generate.py publish --yes
```

- `all`/`all --yes`는 렌더까지 수행합니다. 렌더는 이전 육안 검수를 무효화하므로 작성 에이전트가 이미지 확인→review-images→audit→publish까지 이어서 완료합니다. 사용자에게 별도 승인을 요구하는 절차가 아닙니다.
- 수집 후보는 보스/사냥/제작/패치/일반 분야를 순환 선정합니다. 키워드 검색은 공식 공지 기반 최대6개×2페이지이며 게시판 전체 수집을 의미하지 않습니다.
- `research`는 최대40건(기본12건)의 원문을 재조회하고 300자 발췌·첨부 URL·본문 해시를 기록합니다. 조회 성공과 사실 검증 완료는 다릅니다.
- 보조 출처 JSON은 `[{"url":"https://...", "title":"...", "published_at":"YYYY-MM-DD", "excerpt":"직접 요약", "has_image":true}]` 형식입니다. 취재 기간 내 최대20건, 요약1200자 이하. 인벤·영상 등을 추가할 수 있지만 자동 수집한 것처럼 기록하지 않습니다.
- 원본/렌더 이미지의 해시·형식·크기와 검수 기록을 발행 전에 검사합니다. 기사 수정 후 재렌더 및 재검수가 필요합니다. 관련 없는 랜덤 몬스터는 쓰지 않고 비교/요약 카드나 타이포그래피로 대체합니다.
- schema3 이후 검수 기준은 새 발행본에 적용합니다. 과거 호는 자동 수정하지 않으며 레거시 감사는 읽기 전용입니다.
- 생성 프롬프트: `.claude/commands/weekly-news.md` (발췌·출처 링크 원칙, 원문 복붙 금지)
- 같은 `week_start`를 다시 발행하면 기존 호를 갱신하며 새 호가 중복 생성되지 않는다.
- 발행본은 원자재 SHA-256을 기록하며, 생성 후 원자재가 바뀌면 재생성 전까지 발행을 차단한다.
- 매주 자동 실행(macOS launchd) 예시 — `~/Library/LaunchAgents/com.mapledb.weekly-news.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.mapledb.weekly-news</string>
  <key>ProgramArguments</key><array>
    <string>/bin/zsh</string><string>-lc</string>
    <string>cd /path/to/maple_db && .venv/bin/python scripts/weekly_news_generate.py all</string>
  </array>
  <key>StartCalendarInterval</key><dict>
    <key>Weekday</key><integer>1</integer>  <!-- 월요일 -->
    <key>Hour</key><integer>8</integer>
    <key>Minute</key><integer>0</integer>
  </dict>
</dict></plist>
```

`all`은 렌더에서 멈춥니다. 정기 자동화는 작성 에이전트가 이미지 검수와 후속 발행·DB 반영까지 수행하는 방식으로 운영하며, `--yes`만으로 검수를 건너뛰지 않습니다.

---

## Railway 배포

### 환경변수

Railway 대시보드 → Variables:

| 변수 | 설명 |
|------|------|
| `NEXT_PUBLIC_API_URL` | (빈 값) — Railway 자동 라우팅 사용 |
| `GAME_ADMIN_PASSWORD` | 관리자 비밀번호. 12자 이상 권장, 기본값 없음(비우면 관리자 기능 잠김) |
| `GEMINI_API_KEY` | 운세 AI, 공지 요약, N방컷 AI 분석에 사용하는 Gemini 키 |
| `GOOGLE_API_KEY` | 선택 사항. `GEMINI_API_KEY` 대신 있어도 Gemini 기능에 사용됨 |
| `GEMINI_CHAT_MODEL` | 선택 사항. 디스코드 대화·인터넷 검색 모델. 기본값: `gemini-2.5-flash` |
| `GEMINI_NHIT_MODEL` | 선택 사항. N방컷 AI 분석 모델. 기본값: `gemini-2.5-flash-lite` |
| `MAPLE_LAND_CRAWLER_ENABLED` | 공홈/테스피아 공지 자동 확인 여부. 기본값: `true` |
| `MAPLE_LAND_CRAWL_INTERVAL_MINUTES` | 공홈/테스피아 공지 확인 주기. 기본값: `30` |
| `DISCORD_BOT_TOKEN` | 디스코드 알림봇 토큰. 없으면 봇은 비활성화됨 |
| `DISCORD_WEB_SEARCH_ENABLED` | 선택 사항. 디스코드 챗봇 인터넷 검색 기본값. 기본값: `true` |
| `DISCORD_MEMORY_ENABLED` | 선택 사항. 디스코드 서버 공유 메모 기본값. 기본값: `true` |
| `DISCORD_AI_USER_DAILY_LIMIT` | 선택 사항. 사용자별 Gemini 요청 일일 기본 한도. 기본값: `30` |
| `DISCORD_AI_SERVER_DAILY_LIMIT` | 선택 사항. 서버 전체 Gemini 요청 일일 기본 한도. 기본값: `100` |

디스코드 알림·대화 채널, 멘션, 인터넷 검색, 공유 메모와 일일 AI 한도는 배포 후 `/guild/discord` 페이지에서 관리자 비밀번호로 저장합니다. 인터넷 검색은 명시적인 검색 요청이나 최신 정보 질문에만 Gemini의 Google Search Grounding을 사용하며 답변에 출처 링크를 덧붙입니다. 디스코드에서 `!인포`를 입력하면 현재 질문 예시와 `!저장 이름 = 내용`, `!기억 이름`, `!저장목록`, `!수정`, `!삭제` 사용법을 확인할 수 있습니다.
로컬 개발에서는 루트 `.env`, `.env.local`, `web/.env.local`이 `./scripts/dev.sh` 실행 시 함께 로드됩니다.
운영 중 자동으로 도는 크롤러는 메랜 공홈/테스피아 공지·이벤트 게시판 확인뿐이며, 몬스터/아이템/퀘스트 전체 크롤링은 수동 CLI로만 실행합니다.

### 배포

```bash
git push origin main  # Railway 자동 빌드 트리거
```

### 로컬 공지 요약 생성

API 비용을 쓰지 않고 로컬에서 공홈/테스피아 공지 요약본을 갱신하려면:

```bash
./scripts/refresh_news_summaries.sh
git add data/local_news_summaries.json data/maple.db
git commit -m "chore: refresh local news summaries"
git push origin main
```

기본 실행은 메랜 공홈/테스피아 새 공지를 크롤링하고, 기존 Gemini 요약은 유지한 채 빈 요약만 로컬 규칙 요약으로 채웁니다.
필요할 때만 `--force-crawl` 또는 `--force-summary`를 사용합니다.
배포 시 `data/local_news_summaries.json`이 이미지에 포함되고, 시작 스크립트가 아직 요약이 비어 있는 공지에만 로컬 요약을 채웁니다.

---

## 로컬 개발

```bash
# API만
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000

# 웹만
cd web && npm run dev

# 동시 실행
./scripts/dev.sh
```

---

## 오픈소스 사용

| 라이브러리 | 라이선스 | 용도 |
|-----------|---------|------|
| [lazygyu/roulette](https://github.com/lazygyu/roulette) | MIT | 핀볼 물리 엔진 (box2d-wasm) |

---

## 면책조항

이 프로젝트는 **학습 및 개인 사용 목적**으로 제작되었습니다.

- 크롤링 대상 사이트의 **이용약관을 준수**합니다
- 수집된 데이터의 저작권은 **원 저작자에게** 있습니다
- **상업적 용도로 사용하지 마세요**

**메이플스토리는 넥슨(NEXON)의 등록 상표입니다.**

---

## 라이선스

MIT License — [LICENSE](LICENSE) 파일 참고

---

**마지막 업데이트:** 2026년 6월 5일 · v3.3.0
