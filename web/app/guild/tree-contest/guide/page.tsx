"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { contestApi, fmtKst, type ContestSettings, type NoticePhoto } from "@/lib/treeContest";
import { ContestHeader, NoticeBox } from "../Shared";

// 참가 방법 — 실제 화면 캡처(목업 데이터, 모바일 375px)로 어디를 누르면 되는지 보여 준다.
// 캡처: web/public/guide/tree-contest/*.webp

const IMG = "/guide/tree-contest";
const SITE = "https://memorymapledb.up.railway.app";

// API가 안 될 때만 쓰는 기본값. 실제 값은 관리자 화면 설정(api/tree_contest.py DEFAULT_SETTINGS)을 따른다.
const DEFAULT_SETTINGS: ContestSettings = {
  team_deadline: "2026-12-22T23:59:59",
  submit_deadline: "2026-12-24T23:00:00",
  vote_open: "2026-12-21T00:00:00",
  vote_close: "2026-12-25T23:59:59",
  team_min: 3,
  first_prize: "시조 21개",
  host_label: "안산 삼총사",
  fee_note: "팀 구성을 마치면 팀장이 슈쇼슈(보마)에게 게임 택배로 참가비 시조 1개와 팀 이름 · 팀 구성을 보내 주세요. 받으면 신청 완료입니다.",
  notice: "",
};

type Who = "all" | "leader" | "member" | "voter";
const WHO_LABEL: Record<Who, string> = { all: "모두", leader: "팀장", member: "팀원", voter: "투표하는 길드원" };

function Shot({ src, w, h, alt, caption }: { src: string; w: number; h: number; alt: string; caption?: string }) {
  return (
    <figure className="mt-3">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={`${IMG}/${src}`}
        width={w}
        height={h}
        alt={alt}
        loading="lazy"
        className="w-full max-w-sm h-auto rounded border border-edge"
      />
      {caption && <figcaption className="text-xs text-dim mt-1">{caption}</figcaption>}
    </figure>
  );
}

function Step({ n, title, who, children }: { n: number; title: string; who: Who[]; children: React.ReactNode }) {
  return (
    <section className="pixel-panel p-4 sm:p-5" aria-labelledby={`step-${n}`}>
      <div className="flex flex-wrap items-center gap-2 mb-2">
        <span className="font-pixel text-maple">STEP {n}</span>
        {who.map((w) => (
          <span key={w} className="pixel-badge px-1.5 text-[11px]">{WHO_LABEL[w]}</span>
        ))}
      </div>
      <h2 id={`step-${n}`} className="font-pixel font-bold text-lg mb-2">{title}</h2>
      <div className="text-sm text-ink leading-relaxed space-y-2">{children}</div>
    </section>
  );
}

export default function TreeContestGuidePage() {
  const [settings, setSettings] = useState<ContestSettings>(DEFAULT_SETTINGS);
  const [noticePhotos, setNoticePhotos] = useState<NoticePhoto[]>([]);
  const [status, setStatus] = useState("");
  const [fallback, setFallback] = useState("");
  const fallbackRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    contestApi.overview().then((ov) => { setSettings(ov.settings); setNoticePhotos(ov.notice_photos ?? []); }).catch(() => {});
  }, []);
  useEffect(() => {
    if (fallback) { fallbackRef.current?.focus(); fallbackRef.current?.select(); }
  }, [fallback]);

  const url = `${SITE}/guild/tree-contest/guide`;
  const host = settings.host_label || "운영진";
  // 관리자가 공지 본문을 적어 두면 그 글을 그대로 복사하고, 비어 있으면 설정값으로 만든 요약을 쓴다.
  const generated = `🎄 추억길드 크리스마스 트리 꾸미기 콘테스트 (with ${host})

🙋 참가 (팀전 · ${settings.team_min}명 이상 · 팀 참가비 시조 1개)
1. 참가자 공간 → 디스코드 로그인 → 게임 닉네임 연결
2. 팀장: 팀 만들기 → 초대 코드 6자리를 팀원에게 전달
   팀원: 초대 코드로 들어가기 (팀 신청 ${fmtKst(settings.team_deadline)}까지)
3. ${settings.fee_note}
4. 트리 미리보기로 장식 배치를 맞추고 '팀에 저장'
5. 행복한 마을 트리를 꾸미고, 팀장이 ${fmtKst(settings.submit_deadline)}까지 스크린샷 1장 제출
   (제출하면 이미지 · 팀 구성 변경 불가)

🗳️ 투표 (길드원 누구나 1인 1표)
- ${fmtKst(settings.vote_close)}까지, 디스코드 로그인 후 투표
- 자기 팀에는 투표 불가, 누가 누구를 뽑았는지는 비공개
- 득표수는 마감 뒤 공개 (투표 중에는 운영진만 확인)

🏆 1등 ${settings.first_prize} / 2등 · 3등은 모인 참가비를 60:40으로`;
  const shareText = `${settings.notice?.trim() || generated}

어디를 누르면 되는지 화면으로 보기 👇
${url}`;

  const copy = async (text: string, kind: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setFallback("");
      setStatus(`${kind} 복사했어요. 디스코드나 카톡에 붙여 넣어 주세요.`);
    } catch {
      setFallback(text);
      setStatus("자동 복사가 안 되는 환경이에요. 아래 선택된 내용을 직접 복사해 주세요.");
    }
  };

  return (
    <div className="max-w-3xl mx-auto">
      <ContestHeader active="guide" />
      <NoticeBox settings={settings} photos={noticePhotos} photoUrl={contestApi.photoUrl} />

      <div className="pixel-panel p-4 sm:p-5 mb-4">
        <p className="text-xs text-maple font-semibold">참가 방법 · 화면으로 보기</p>
        <h2 className="font-pixel font-bold text-xl mt-1">어디를 누르면 되는지 순서대로 보여 드릴게요</h2>
        <p className="text-sm text-dim mt-2 leading-relaxed">
          팀장은 팀을 만들고 트리 이미지를 내요. 팀원은 초대 코드로 들어가 함께 꾸며요.
          참가하지 않는 길드원도 투표는 할 수 있어요(STEP 1 → STEP 8).
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 mt-4 text-sm">
          <a href="#step-2" className="pixel-card p-3 hover:text-maple"><span className="font-semibold">👑 팀장</span><span className="block text-xs text-dim">STEP 1 → 2 → 3 → 4 → 5 → 6 → 8</span></a>
          <a href="#step-2" className="pixel-card p-3 hover:text-maple"><span className="font-semibold">🧑‍🤝‍🧑 팀원</span><span className="block text-xs text-dim">STEP 1 → 2 → 4 → 5 → 7 → 8</span></a>
          <a href="#step-8" className="pixel-card p-3 hover:text-maple"><span className="font-semibold">🗳️ 투표만</span><span className="block text-xs text-dim">STEP 1 → 8</span></a>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 mt-3 text-xs text-dim">
          <div>✏️ 팀 신청: <span className="text-ink">~ {fmtKst(settings.team_deadline)}</span> · 제출: <span className="text-ink">~ {fmtKst(settings.submit_deadline)}</span></div>
          <div>🗳️ 투표: <span className="text-ink">{fmtKst(settings.vote_open)} ~ {fmtKst(settings.vote_close)}</span></div>
          <div>🏆 1등: <span className="text-maple">{settings.first_prize}</span></div>
        </div>
      </div>

      <div className="space-y-4">
        <Step n={1} title="디스코드로 길드원 확인" who={["all"]}>
          <p>
            <Link href="/guild/tree-contest/team" className="text-maple underline">참가자 공간</Link>에서{" "}
            <b>디스코드 로그인</b>을 눌러요. 추억길드 디스코드 서버에 있는 계정만 참가 · 투표할 수 있어요.
          </p>
          <Shot src="1-login.webp" w={692} h={245} alt="참가자 공간의 디스코드 로그인 버튼" />
        </Step>

        <Step n={2} title="게임 닉네임 연결 → 팀 만들기 또는 초대 코드 입력" who={["leader", "member"]}>
          <p>① 게임 닉네임을 연결해요. 팀 구성원과 투표 화면에 이 닉네임이 보여요. <b>팀에 들어간 뒤에는 못 바꿔요.</b></p>
          <p>② <b>팀장</b>은 <b>2-A. 팀 만들기</b>에 팀 이름을 쓰고 <b>만들기</b>를 눌러요.</p>
          <p>③ <b>팀원</b>은 팀장에게 받은 6자리 코드를 <b>2-B. 초대 코드로 들어가기</b>에 넣어요.</p>
          <Shot src="2-join.webp" w={692} h={790} alt="게임 닉네임 연결, 팀 만들기, 초대 코드 입력 칸" />
        </Step>

        <Step n={3} title="초대 코드를 팀원에게 보내기" who={["leader"]}>
          <p>
            팀을 만들면 <b>초대 코드</b>가 나와요. <b>복사</b>를 눌러 디스코드나 카톡으로 팀원에게만 보내 주세요.
            팀원은 <b>{settings.team_min}명 이상</b>이어야 이미지를 낼 수 있어요. 팀 신청은 <b>{fmtKst(settings.team_deadline)}</b>까지예요.
          </p>
          <p className="pixel-card p-2">💰 {settings.fee_note}</p>
          <p className="text-dim">팀장은 구성원 이름 옆 ✕로 잘못 들어온 사람을 뺄 수 있어요(이미지 제출 전까지).</p>
          <Shot src="3-team.webp" w={692} h={883} alt="팀장 화면의 초대 코드, 복사 버튼, 구성원 목록" />
        </Step>

        <Step n={4} title="트리 배치 미리보기로 장식 자리 맞추기" who={["leader", "member"]}>
          <p>
            <Link href="/guild/tree-contest/preview" className="text-maple underline">🎨 트리 미리보기</Link>에서 아이템을 검색해 누르면
            트리 위에 놓여요. <b>끌어서</b> 자리를 잡고, 눌러서 크기 · 복제 · 삭제를 해요.
          </p>
          <Shot src="5-preview.webp" w={692} h={990} alt="트리 배치 미리보기에 장식 아이콘을 놓은 화면" caption="루디가 파는 장식이나, 드롭할 내 아이템 이름으로 검색해요." />
          <p className="pt-2">
            다 놓았으면 <b>팀에 저장</b>을 눌러요. 다른 팀원은 같은 페이지에서 <b>팀 배치 불러오기</b>로 똑같이 볼 수 있어요.
            팀 배치는 우리 팀원만 보여요.
          </p>
          <Shot src="6-preview-share.webp" w={692} h={435} alt="팀에 저장, 팀 배치 불러오기 버튼" caption="게임에서 찍은 빈 트리 스크린샷을 배경으로 깔 수도 있어요(내 기기에서만 보여요)." />
        </Step>

        <Step n={5} title="게임에서 트리 꾸미기" who={["leader", "member"]}>
          <p>
            마을 화면 왼쪽 <b>차원의 거울</b> → 왼쪽으로 한 칸 → <b>행복한 마을</b>로 가요.
            트리 꾸미기는 <b>크리스마스의 언덕</b>에서 하고, <b>루디가 파는 장식이나 내 아이템을 트리 앞에 드롭</b>해서 꾸며요.
          </p>
          <p className="text-dim">
            자세한 이동 방법과 이벤트 퀘스트는 <Link href="/events" className="text-maple underline">이벤트 정리</Link>의 「행복한 마을의 크리스마스」에 있어요.
          </p>
          <p>다 꾸몄으면 트리가 잘 보이게 스크린샷을 찍어 팀장에게 보내 주세요.</p>
        </Step>

        <Step n={6} title="팀장이 트리 스크린샷 제출 (1회)" who={["leader"]}>
          <p>
            참가자 공간의 <b>📷 트리 스크린샷 고르기</b>를 누르면 먼저 미리보기가 나와요.
            맞으면 <b>이 이미지로 제출 (1회)</b>를 눌러요. 마감은 <b>{fmtKst(settings.submit_deadline)}</b>이에요.
          </p>
          <p>
            <b>트리 제목</b>은 팀원 누구나 적을 수 있어요(선택). 제목은 이미지를 낸 뒤에도 마감 전까지 고칠 수 있고, 다른 팀에는 투표가 시작되면 보여요.
          </p>
          <p className="text-dim">
            ⚠️ 제출하면 이미지를 바꿀 수 없고, 팀 구성도 잠겨요. 잘못 올렸으면 운영진에게 말해 주세요(초기화하면 그 팀이 받은 표도 지워져요).
          </p>
          <Shot src="4-submit.webp" w={692} h={845} alt="스크린샷을 고른 뒤 미리보기와 제출 버튼" caption="그림은 화면 예시예요. 실제로는 게임에서 꾸민 트리 스크린샷을 골라요." />
        </Step>

        <Step n={7} title="우리 팀원만 보는 공간" who={["leader", "member"]}>
          <p>
            팀에 들어가면 참가자 공간에서 <b>참가비 · 상금 계산</b>, <b>참가 팀 현황</b>, <b>참가자 게시판</b>을 볼 수 있어요.
            팀에 없는 사람에게는 보이지 않아요.
          </p>
          <p className="text-dim">참가비(팀당 시조 1개)는 {host}가 받았다고 확인한 팀만 상금 계산에 들어가요.</p>
          <Shot src="7-team-space.webp" w={692} h={365} alt="참가 팀 현황 표" />
        </Step>

        <Step n={8} title="투표하기" who={["voter", "leader", "member"]}>
          <p>
            <Link href="/guild/tree-contest" className="text-maple underline">🗳️ 투표 · 결과</Link>에서 마음에 드는 트리의 <b>이 트리에 투표</b>를 눌러요.
            이미지를 누르면 크게 볼 수 있어요.
          </p>
          <ul className="list-disc pl-5 text-dim space-y-0.5">
            <li>1인 1표이고, 한 번 투표하면 바꿀 수 없어요.</li>
            <li>자기 팀에는 투표할 수 없어요.</li>
            <li>다른 팀 트리는 투표가 시작되는 <b>{fmtKst(settings.vote_open)}</b>부터 보여요.</li>
            <li>누가 어느 팀을 골랐는지는 아무에게도 공개하지 않아요. 내 선택은 나에게만 보여요.</li>
            <li>득표수는 {fmtKst(settings.vote_close)} 마감 뒤에 공개해요. 투표 중에는 운영진만 볼 수 있어요.</li>
          </ul>
          <Shot src="8-vote.webp" w={692} h={895} alt="투표 화면의 출품작 카드와 투표 버튼" />
        </Step>

        <section className="pixel-panel p-4 sm:p-5" aria-labelledby="faq">
          <h2 id="faq" className="font-pixel font-bold text-lg mb-3">❓ 자주 묻는 것</h2>
          <dl className="text-sm space-y-3">
            <div><dt className="font-semibold">팀을 잘못 들어갔어요.</dt><dd className="text-dim">이미지 제출 전이면 참가자 공간 맨 아래 <b>팀 나가기</b>로 나올 수 있어요.</dd></div>
            <div><dt className="font-semibold">닉네임을 잘못 연결했어요.</dt><dd className="text-dim">팀에 들어가기 전에는 <b>바꾸기</b>로 고칠 수 있어요. 팀에 들어간 뒤라면 운영진에게 말해 주세요.</dd></div>
            <div><dt className="font-semibold">&ldquo;길드 디스코드 서버 멤버만&rdquo;이라고 나와요.</dt><dd className="text-dim">추억길드 디스코드 서버에 들어온 계정으로 로그인해야 해요.</dd></div>
            <div><dt className="font-semibold">안산사람들(운영진)도 참가하나요?</dt><dd className="text-dim">운영진은 참가하지 않아요. 투표는 할 수 있어요.</dd></div>
          </dl>
        </section>

        <section id="share" className="pixel-panel p-4 sm:p-5" aria-labelledby="share-title">
          <p className="text-xs font-semibold text-maple">길드원에게 알려주기</p>
          <h2 id="share-title" className="font-pixel font-bold text-lg mt-1">디스코드 · 카톡에 이렇게 보내세요</h2>
          <pre className="mt-3 whitespace-pre-wrap break-words text-xs text-ink bg-surface rounded p-3 border border-edge font-sans">{shareText}</pre>
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="button" onClick={() => copy(shareText, "안내 글을")} className="pixel-btn px-4 py-2 text-sm">안내 글 복사</button>
            <button type="button" onClick={() => copy(url, "링크를")} className="pixel-btn px-4 py-2 text-sm">링크만 복사</button>
          </div>
          <p className="text-xs text-maple mt-2" aria-live="polite">{status}</p>
          {fallback && (
            <textarea ref={fallbackRef} readOnly value={fallback} rows={6} className="pixel-input mt-2 w-full p-2 text-xs" />
          )}
        </section>
      </div>
    </div>
  );
}
