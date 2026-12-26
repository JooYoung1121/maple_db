"""커뮤니티 수집이 본문을 받는 동안 다른 저장(투표 등)을 막지 않는지 확인한다."""
import asyncio
import sqlite3

from crawler.parsers import dcinside


class FakeParser:
    def parse_list(self, html, *args, **kwargs):
        return [{"source_post_id": str(i), "url": f"https://example.test/{i}"} for i in range(3)]

    def save(self, conn, entry):
        conn.execute("INSERT OR IGNORE INTO community_posts (source, source_post_id) VALUES ('dcinside', ?)",
                     (entry["source_post_id"],))

    def parse_detail(self, html, _id):
        return {"excerpt": "본문"}


def test_crawl_releases_write_lock_between_posts(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE community_posts (source TEXT, source_post_id TEXT, excerpt TEXT, UNIQUE (source, source_post_id))")
    conn.execute("CREATE TABLE votes (n INTEGER)")
    conn.commit()
    monkeypatch.setattr(dcinside, "DcinsideParser", FakeParser)
    details = []

    class Client:
        async def get(self, url, **kwargs):
            if url.startswith("https://example.test/"):
                other = sqlite3.connect(path, timeout=0.1)  # 잠겨 있으면 여기서 실패한다
                other.execute("INSERT INTO votes VALUES (1)")
                other.commit()
                other.close()
                details.append(url)
            return "<html></html>"

    asyncio.run(dcinside.crawl_dcinside(conn, Client()))
    assert len(details) >= 3
    assert conn.execute("SELECT COUNT(*) FROM community_posts WHERE excerpt='본문'").fetchone()[0] == 3
    conn.close()
