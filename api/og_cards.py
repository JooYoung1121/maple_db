"""링크 미리보기(OG) 카드 그리기 — 1200x630 PNG.

- 고정 페이지: scripts/build_og_images.py 가 web/data/ogPages.json 을 읽어 web/public/og/*.png 로 미리 만든다.
- 상세 페이지: api/routes/og.py 가 요청 때 그리고 파일로 캐시한다.

도트 그림은 정수배 nearest 확대만 하고(흐려지지 않게), 글자는 저장소에 넣은 갈무리(OFL)를 12px 배수로 쓴다.
"""
from __future__ import annotations

import io
import random
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parent / "assets"
FONT_PATH = ASSETS / "fonts" / "Galmuri11-Bold.ttf"
SIZE = (1200, 630)
PX = 6  # 배경 도트 한 칸
RENDER_VERSION = 1  # 디자인을 바꾸면 올린다 (캐시 키·이미지 주소에 들어감)
MAX_SOURCE_PIXELS = 12_000_000

INK = (58, 42, 32)
DIM = (120, 98, 80)
PAPER = (255, 250, 238)
BRAND = "추억길드 메랜DB"

# 하늘 위 · 하늘 아래 · 언덕 · 땅 위 · 땅 · 강조색 · 밤 여부
THEMES = {
    "field": ((122, 196, 240), (206, 236, 250), (150, 214, 150), (108, 190, 84), (146, 104, 66), (214, 108, 24), False),
    "snow": ((108, 160, 220), (208, 228, 248), (188, 212, 236), (246, 250, 255), (150, 180, 212), (40, 104, 176), False),
    "sunset": ((240, 138, 92), (254, 214, 150), (206, 122, 96), (150, 156, 78), (120, 78, 60), (192, 72, 32), False),
    "boss": ((44, 30, 58), (118, 56, 78), (62, 40, 66), (92, 74, 88), (52, 42, 56), (180, 48, 48), True),
    "night": ((22, 30, 72), (72, 84, 148), (40, 52, 102), (74, 92, 128), (40, 50, 80), (64, 84, 184), True),
    "play": ((250, 172, 196), (255, 230, 214), (246, 196, 160), (132, 204, 132), (164, 112, 92), (204, 64, 112), False),
    "guild": ((250, 190, 98), (255, 240, 200), (240, 176, 104), (214, 118, 52), (136, 78, 48), (200, 84, 16), False),
}


@dataclass
class Card:
    title: str
    subtitle: str = ""
    label: str = ""
    theme: str = "field"
    art: list[bytes] = field(default_factory=list)
    slot: bool = False  # 아이템 · 스킬처럼 떠 있는 작은 아이콘은 인벤토리 칸에 넣는다


_fonts: dict[int, ImageFont.FreeTypeFont] = {}


def _font(size: int) -> ImageFont.FreeTypeFont:
    if size not in _fonts:
        _fonts[size] = ImageFont.truetype(str(FONT_PATH), size)
    return _fonts[size]


def open_art(data: bytes) -> Image.Image | None:
    """그림을 열어 투명 여백을 잘라낸다. 깨졌거나 사실상 빈 그림이면 None."""
    try:
        img = Image.open(io.BytesIO(data))
        if img.width * img.height > MAX_SOURCE_PIXELS:
            return None
        img = img.convert("RGBA")
        box = img.getchannel("A").point(lambda a: 255 if a > 24 else 0).getbbox()
        if not box or box[2] - box[0] < 8 or box[3] - box[1] < 8:
            return None
        return img.crop(box)
    except Exception:
        return None


def fit(img: Image.Image, max_w: int, max_h: int, max_scale: int = 9) -> Image.Image:
    """작은 도트는 정수배로만 키우고, 큰 그림은 부드럽게 줄인다."""
    ratio = min(max_w / img.width, max_h / img.height)
    if ratio >= 1:
        scale = min(int(ratio), max_scale)
        return img.resize((img.width * scale, img.height * scale), Image.Resampling.NEAREST)
    return img.resize((max(1, int(img.width * ratio)), max(1, int(img.height * ratio))), Image.Resampling.LANCZOS)


def wrap(text: str, font: ImageFont.FreeTypeFont, width: int, max_lines: int) -> tuple[list[str], bool]:
    """띄어쓰기 단위로 줄바꿈하고, 한 단어가 한 줄보다 길면 글자 단위로 끊는다. (줄 목록, 잘렸는지)"""
    lines: list[str] = []
    line = ""
    # 가운뎃점이 줄 맨 앞에 오지 않게 앞 단어에 붙인다
    for word in (w.replace("\0", " ") for w in text.replace(" · ", "\0· ").split()):
        trial = f"{line} {word}" if line else word
        if font.getlength(trial) <= width:
            line = trial
            continue
        if line:
            lines.append(line)
        line = ""
        for ch in word:
            if line and font.getlength(line + ch) > width:
                lines.append(line)
                line = ch
            else:
                line += ch
    if line:
        lines.append(line)
    if len(lines) <= max_lines:
        return lines, False
    lines = lines[:max_lines]
    while lines[-1] and font.getlength(lines[-1] + "...") > width:
        lines[-1] = lines[-1][:-1]
    lines[-1] = lines[-1].rstrip(" ·,") + "..."
    return lines, True


def _background(theme: str) -> Image.Image:
    top, bottom, hill, grass, soil, _, dark = THEMES.get(theme, THEMES["field"])
    w, h = SIZE[0] // PX, SIZE[1] // PX
    ground = h - 15
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = (y // 6 * 6) / ground  # 6칸씩 끊어 도트 느낌의 띠를 만든다
        t = min(t, 1)
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    rng = random.Random(theme)
    if dark:
        for _ in range(46):
            x, y = rng.randrange(w), rng.randrange(ground - 24)
            d.point((x, y), fill=(255, 236, 190) if rng.random() < 0.5 else (210, 214, 246))
    else:
        for cx, cy in ((126, 14), (178, 24), (30, 5), (96, 6)):
            for dx, dy, r in ((-7, 2, 4), (0, 0, 6), (8, 2, 5)):
                d.ellipse([cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r], fill=(255, 255, 255))
            d.rectangle([cx - 12, cy + 4, cx + 14, cy + 7], fill=(255, 255, 255))
    for cx, r in ((112, 24), (152, 34), (194, 26), (20, 30), (66, 34)):
        d.ellipse([cx - r, ground - r // 2, cx + r, ground + r], fill=hill)
    d.rectangle([0, ground, w, h], fill=soil)
    d.rectangle([0, ground, w, ground + 3], fill=grass)
    for x in range(0, w, 4):
        d.rectangle([x, ground + 4, x + 1, ground + 4 + (x // 4) % 2], fill=grass)
    if theme == "snow":
        for _ in range(70):
            d.point((rng.randrange(w), rng.randrange(ground)), fill=(255, 255, 255))
    return img.resize((w * PX, h * PX), Image.Resampling.NEAREST)


def _panel(d: ImageDraw.ImageDraw, box: tuple[int, int, int, int], fill=PAPER, edge=INK, step: int = 6) -> None:
    """모서리를 한 칸 깎은 도트 패널."""
    x0, y0, x1, y1 = box
    d.rectangle([x0 + step, y0, x1 - step - 1, y1 - 1], fill=edge)
    d.rectangle([x0, y0 + step, x1 - 1, y1 - step - 1], fill=edge)
    d.rectangle([x0 + step, y0 + step, x1 - step - 1, y1 - step - 1], fill=fill)


def _draw_art(canvas: Image.Image, arts: list[Image.Image], slot: bool) -> None:
    left, right, floor, top = 742, 1164, 552, 56
    width = right - left
    d = ImageDraw.Draw(canvas)
    if slot:
        # 인벤토리 칸: 1개면 크게, 2~4개면 2x2
        arts = arts[:4]
        if len(arts) == 1:
            boxes = [(left + 26, 118, left + 26 + 370, 118 + 370)]
        else:
            s = 196
            boxes = [(left + 8 + (i % 2) * (s + 14), 98 + (i // 2) * (s + 14), left + 8 + (i % 2) * (s + 14) + s, 98 + (i // 2) * (s + 14) + s) for i in range(len(arts))]
            if len(arts) == 2:
                boxes = [(a, b + 100, c, e + 100) for a, b, c, e in boxes]
            if len(arts) == 3:
                x0 = left + 8 + (s + 14) // 2
                boxes[2] = (x0, boxes[2][1], x0 + s, boxes[2][3])
        for box, art in zip(boxes, arts):
            _panel(d, box, fill=(238, 228, 208))
            inner = box[2] - box[0] - 40
            im = fit(art, inner, inner)
            canvas.paste(im, ((box[0] + box[2] - im.width) // 2, (box[1] + box[3] - im.height) // 2), im)
        return
    arts = arts[:3]
    if len(arts) == 1:
        im = fit(arts[0], width, floor - top)
        canvas.paste(im, (left + (width - im.width) // 2, floor - im.height), im)
        return
    # 여러 마리는 같은 배율로 땅 위에 나란히 세운다. 폭이 조금 모자라면 살짝 겹친다.
    natural_w = sum(a.width for a in arts)
    ratio = min(width / natural_w, (floor - top) / max(a.height for a in arts))
    scale = min(int(ratio + 0.35), 6) if ratio >= 1 else ratio
    method = Image.Resampling.NEAREST if ratio >= 1 else Image.Resampling.LANCZOS
    scaled = [a.resize((max(1, int(a.width * scale)), max(1, int(a.height * scale))), method) for a in arts]
    total = sum(i.width for i in scaled)
    gap = min(16, (width - total) // (len(scaled) - 1))
    x = left + (width - total - gap * (len(scaled) - 1)) // 2
    for im in scaled:
        canvas.paste(im, (x, floor - im.height), im)
        x += im.width + gap


def render(card: Card) -> bytes:
    canvas = _background(card.theme)
    d = ImageDraw.Draw(canvas)
    accent = THEMES.get(card.theme, THEMES["field"])[5]

    box = (42, 60, 716, 516)
    _panel(d, box)
    x, inner = box[0] + 42, box[2] - box[0] - 84

    y = box[1] + 38
    if card.label:
        f = _font(24)
        w = int(f.getlength(card.label))
        d.rectangle([x, y, x + w + 27, y + 41], fill=accent)
        d.text((x + 14, y + 8), card.label, font=f, fill=(255, 255, 255))
    y += 66

    # 두 줄 안에 단어가 끊기지 않고 들어가는 가장 큰 크기(12의 배수라 도트가 뭉개지지 않는다)
    for size in (84, 72, 60, 48):
        font = _font(size)
        lines, cut = wrap(card.title, font, inner, 2)
        if not cut and all(font.getlength(word) <= inner for word in card.title.split()):
            break
    for ln in lines:
        d.text((x, y), ln, font=font, fill=INK)
        y += int(size * 1.22)
    y += 20
    if card.subtitle:
        for size in (36, 24):
            font, step = _font(size), int(size * 1.4)
            room = max(1, min(3, (box[3] - 26 - y) // step))
            lines, cut = wrap(card.subtitle, font, inner, room)
            if not cut:
                break
        for ln in lines:
            d.text((x, y), ln, font=font, fill=DIM)
            y += step

    arts = [a for a in (open_art(b) for b in card.art) if a]
    if arts:
        _draw_art(canvas, arts, card.slot)

    f = _font(36)
    d.text((60, 565), BRAND, font=f, fill=(255, 255, 255), stroke_width=6, stroke_fill=INK)
    out = io.BytesIO()
    canvas.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(out, "PNG", optimize=True)
    return out.getvalue()
