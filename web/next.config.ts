import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  outputFileTracingRoot: __dirname,
  // 메타 태그를 항상 <head> 에 넣어 보낸다. 기본값은 목록에 있는 수집기에만 그렇게 하고
  // 나머지(텔레그램·밴드·라인 등)에는 본문 뒤에 흘려보내 상세 페이지 미리보기가 비어 버린다.
  htmlLimitedBots: /.*/,
  async rewrites() {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    return [
      {
        source: "/api/:path*",
        destination: `${apiUrl}/api/:path*`,
      },
      // AI 앱이 로그인 방법을 찾는 정해진 주소 (api/routes/mcp.py)
      {
        source: "/.well-known/:path(oauth-protected-resource|oauth-authorization-server)/:rest*",
        destination: `${apiUrl}/.well-known/:path/:rest*`,
      },
    ];
  },
  async headers() {
    // 허락 화면을 남의 사이트 안에 숨겨 누르게 하는 것을 막는다
    return [{
      source: "/mcp/approve",
      headers: [
        { key: "Content-Security-Policy", value: "frame-ancestors 'none'" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "no-referrer" },
      ],
    }];
  },
};

export default nextConfig;
