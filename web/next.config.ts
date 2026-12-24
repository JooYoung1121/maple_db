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
    ];
  },
};

export default nextConfig;
