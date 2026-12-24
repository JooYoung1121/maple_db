"""고정 페이지 링크 미리보기 이미지 생성 — web/data/ogPages.json → web/public/og/*.png

  .venv/bin/python scripts/build_og_images.py            # 전부
  .venv/bin/python scripts/build_og_images.py /aran /pq  # 일부만

페이지를 추가하거나 문구·그림을 바꾸면 ogPages.json 을 고치고 다시 돌린 뒤 png 와 ogImages.json 을 함께 커밋한다.
그림 참조: mob:ID · npc:ID · item:ID · skill:ID · char:직업 · charai:직업 · web:public 경로 · asset:이름, 앞에 dark: 를 붙이면 실루엣.
"""
import hashlib
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from api.og_cards import Card, render  # noqa: E402
from api.routes.og import load_art  # noqa: E402

PAGES = ROOT / "web" / "data" / "ogPages.json"
IMAGES = ROOT / "web" / "data" / "ogImages.json"
OUT = ROOT / "web" / "public" / "og"
WEB_ALIASES = {"skill": "skill-icons/{}.png", "char": "recruit-card/char-{}.png", "charai": "recruit-card/char-ai-{}.png"}


def art(ref: str) -> bytes:
    if ref.startswith("dark:"):
        img = Image.open(io.BytesIO(art(ref[5:]))).convert("RGBA")
        dark = Image.new("RGBA", img.size, (52, 40, 60, 255))
        dark.putalpha(img.getchannel("A").point(lambda a: 255 if a > 127 else 0))
        buf = io.BytesIO()
        dark.save(buf, "PNG")
        return buf.getvalue()
    kind, _, key = ref.partition(":")
    data = load_art(f"web:{WEB_ALIASES[kind].format(key)}" if kind in WEB_ALIASES else ref)
    if data is None:
        raise SystemExit(f"그림을 받지 못했습니다: {ref}")
    return data


def file_name(path: str) -> str:
    return (path.strip("/").replace("/", "-") or "home") + ".png"


def build(path: str, card: dict) -> tuple[str, str]:
    png = render(Card(**{**card, "art": [art(r) for r in card["art"]]}))
    (OUT / file_name(path)).write_bytes(png)
    return path, f"/og/{file_name(path)}?v={hashlib.sha1(png).hexdigest()[:8]}"


def main() -> None:
    pages = json.loads(PAGES.read_text(encoding="utf-8"))
    only = sys.argv[1:] or list(pages)
    OUT.mkdir(parents=True, exist_ok=True)
    images = json.loads(IMAGES.read_text(encoding="utf-8")) if IMAGES.exists() else {}
    with ThreadPoolExecutor(6) as pool:
        images.update(pool.map(lambda p: build(p, pages[p]["card"]), only))
    images = {p: images[p] for p in pages}
    IMAGES.write_text(json.dumps(images, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(only)}장 생성 → {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
