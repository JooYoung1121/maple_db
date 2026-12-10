"""주간 메랜 표지·카드뉴스 합성 렌더러

작성 에이전트의 연출 JSON(scene spec)으로 장면·비교·요약 카드를 합성한다.
- 배경: 프로시저럴 픽셀 그라디언트 (헤네시스/하늘/석양/밤/던전/신문지)
- 스프라이트: 로컬 DB의 icon_url에서 다운로드(캐시) 후 nearest-neighbor 확대
- 텍스트: Galmuri 픽셀 폰트 (제목 외곽선, 말풍선, 캡션)

scene spec 예시:
{
  "bg": "henesys",
  "title": "점검 2주 연장",
  "caption": "본 월드 재오픈 D-6",
  "sprites": [{"type": "mob", "id": 100100, "x": 0.2, "y": 0.85, "scale": 3, "flip": false}],
  "bubbles": [{"text": "2주 더?!", "x": 0.3, "y": 0.3}]
}
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FONT_DIR = ROOT / "data" / "fonts"
SPRITE_CACHE = ROOT / "data" / "weekly_news" / "sprite_cache"

COVER_SIZE = (1200, 630)
CARD_SIZE = (800, 420)
PIXEL_SCALE = 4  # 배경은 1/4 해상도로 그린 뒤 nearest 확대 → 도트 질감
MIN_SPRITE_DIM = 12  # 4x4 placeholder 등 사실상 보이지 않는 icon 제외

# (하늘 위, 하늘 아래, 땅 위, 땅 아래) — 메이플 감성 팔레트
BG_PALETTES = {
    "henesys": ((139, 200, 240), (196, 230, 250), (118, 192, 96), (88, 160, 72)),
    "sky":     ((96, 168, 232), (176, 216, 248), (168, 208, 240), (140, 188, 228)),
    "sunset":  ((248, 160, 96), (252, 208, 136), (152, 104, 88), (120, 80, 72)),
    "night":   ((24, 32, 72), (56, 64, 112), (40, 48, 64), (28, 36, 48)),
    "dungeon": ((56, 44, 72), (88, 72, 104), (72, 60, 68), (52, 44, 52)),
    "paper":   ((238, 228, 200), (238, 228, 200), (226, 214, 182), (226, 214, 182)),
}
DEFAULT_BG = "henesys"
INK = (40, 32, 28)
MAPLE_ORANGE = (232, 120, 32)


FONT_CDN = "https://cdn.jsdelivr.net/npm/galmuri@latest/dist"  # SIL OFL 라이선스


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "Galmuri11-Bold.ttf" if bold else "Galmuri11.ttf"
    path = FONT_DIR / name
    if not path.exists():  # 최초 실행 시 자동 다운로드 (repo에는 미포함)
        FONT_DIR.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(f"{FONT_CDN}/{name}", timeout=30).read())
    return ImageFont.truetype(str(path), size)


def _seed(text: str) -> int:
    return int(hashlib.md5(text.encode()).hexdigest()[:8], 16)


def _draw_background(size: tuple[int, int], bg: str, seed: int) -> Image.Image:
    """저해상도로 그라디언트+구름/별+땅을 그리고 nearest 확대."""
    palette = BG_PALETTES.get(bg, BG_PALETTES[DEFAULT_BG])
    sky_top, sky_bottom, ground_top, ground_bottom = palette
    w, h = size[0] // PIXEL_SCALE, size[1] // PIXEL_SCALE
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)

    ground_y = int(h * 0.78) if bg != "paper" else h
    # 하늘: 4단 밴드 그라디언트 (부드러운 그라디언트 대신 밴드 → 레트로 질감)
    bands = 4
    for i in range(bands):
        t = i / (bands - 1)
        color = tuple(int(a + (b - a) * t) for a, b in zip(sky_top, sky_bottom))
        y0, y1 = int(ground_y * i / bands), int(ground_y * (i + 1) / bands)
        draw.rectangle([0, y0, w, y1], fill=color)

    rng = seed
    def _next() -> int:
        nonlocal rng
        rng = (rng * 1103515245 + 12345) % (2 ** 31)
        return rng

    if bg == "night":
        for _ in range(40):  # 별
            x, y = _next() % w, _next() % ground_y
            draw.point((x, y), fill=(232, 232, 200))
    elif bg in ("henesys", "sky", "sunset"):
        for _ in range(4):  # 픽셀 구름
            cx, cy = _next() % w, int((_next() % (ground_y // 2)) * 0.8) + 4
            cw, ch = 14 + _next() % 12, 4 + _next() % 3
            cloud = (255, 255, 255) if bg != "sunset" else (252, 232, 200)
            draw.rectangle([cx - cw // 2, cy, cx + cw // 2, cy + ch], fill=cloud)
            draw.rectangle([cx - cw // 3, cy - 2, cx + cw // 3, cy], fill=cloud)

    if bg != "paper":
        # 땅: 2톤 + 디더링 경계
        draw.rectangle([0, ground_y, w, h], fill=ground_bottom)
        draw.rectangle([0, ground_y, w, ground_y + max(2, (h - ground_y) // 3)], fill=ground_top)
        for x in range(0, w, 2):  # 경계 디더
            draw.point((x + (ground_y % 2), ground_y), fill=ground_top)

    img = img.resize(size, Image.NEAREST)
    if bg == "paper":  # 신문지 이중 테두리
        d2 = ImageDraw.Draw(img)
        d2.rectangle([8, 8, size[0] - 9, size[1] - 9], outline=INK, width=3)
        d2.rectangle([16, 16, size[0] - 17, size[1] - 17], outline=INK, width=1)
    return img


def _icon_url_from_db(ref_type: str, entity_id: int) -> str | None:
    from crawler.db import get_connection

    table = {"mob": "mobs", "npc": "npcs", "item": "items"}.get(ref_type)
    if not table:
        return None
    conn = get_connection()
    try:
        row = conn.execute(
            f"SELECT icon_url FROM {table} WHERE id=? AND icon_url IS NOT NULL", (entity_id,)
        ).fetchone()
        return row["icon_url"] if row else None
    finally:
        conn.close()


def _load_sprite(ref_type: str, entity_id: int) -> Image.Image | None:
    SPRITE_CACHE.mkdir(parents=True, exist_ok=True)
    cache = SPRITE_CACHE / f"{ref_type}_{entity_id}.png"
    if not cache.exists():
        url = _icon_url_from_db(ref_type, entity_id)
        if not url:
            return None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "MapleDataCollector/1.0"})
            cache.write_bytes(urllib.request.urlopen(req, timeout=15).read())
        except Exception as e:
            print(f"[render] 스프라이트 다운로드 실패 {ref_type}:{entity_id} — {e}")
            return None
    try:
        img = Image.open(cache).convert("RGBA")
        bbox = img.getbbox()
        if not bbox:
            print(f"[render] 투명 스프라이트 제외 {ref_type}:{entity_id}")
            return None
        visible_w, visible_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if min(visible_w, visible_h) < MIN_SPRITE_DIM:
            print(
                f"[render] 너무 작은 스프라이트 제외 {ref_type}:{entity_id} "
                f"({visible_w}x{visible_h})"
            )
            return None
        return img
    except Exception:
        return None


def _iter_scene_sprite_refs(issue: dict):
    scenes: list[dict] = []
    cover = issue.get("cover")
    if isinstance(cover, dict):
        scenes.append(cover)
    for section in issue.get("sections", []):
        for article in section.get("articles", []):
            card = article.get("card")
            if isinstance(card, dict):
                scenes.append(card)
    for scene in scenes:
        for ref in scene.get("sprites") or []:
            if isinstance(ref, dict):
                yield ref


def validate_issue_sprite_assets(issue: dict) -> list[str]:
    """발행본이 참조하는 모든 스프라이트가 실제로 표시 가능한지 사전 확인."""
    problems: list[str] = []
    seen: set[tuple[str, int]] = set()
    for ref in _iter_scene_sprite_refs(issue):
        try:
            key = (str(ref["type"]), int(ref["id"]))
        except (KeyError, TypeError, ValueError):
            problems.append(f"스프라이트 형식 오류: {ref}")
            continue
        if key in seen:
            continue
        seen.add(key)
        if _load_sprite(*key) is None:
            problems.append(f"표시할 수 없는 스프라이트: {key[0]}:{key[1]}")
    return problems


def _wrap_lines(draw, text, font, w):
    """띄어쓰기 단위로 줄을 나누고, 한 단어가 한 줄보다 길 때만 글자 단위로 자른다
    (23호: '캐릭/터', '1/0장'처럼 단어 중간에서 끊기던 문제)."""
    lines = []
    for para in str(text).split('\n'):
        line = ''
        for word in para.split(' '):
            cand = f'{line} {word}' if line else word
            if draw.textlength(cand, font=font) <= w:
                line = cand
                continue
            if line:
                lines.append(line)
            line = ''
            for char in word:
                if line and draw.textlength(line + char, font=font) > w:
                    lines.append(line)
                    line = char
                else:
                    line += char
        lines.append(line)
    return lines


def _fit_text(draw, text, box, *, size=36, fill=INK, max_lines=3):
    """Wrap at spaces (Korean words without spaces still split). Never silently truncate a headline."""
    x,y,w,h = box
    for fontsize in range(size, 15, -1):
        font = _font(fontsize, bold=True)
        lines = _wrap_lines(draw, text, font, w)
        if len(lines)<=max_lines and len(lines)*(fontsize+8)<=h:
            for i,line in enumerate(lines): draw.text((x,y+i*(fontsize+8)),line,font=font,fill=fill)
            return
    raise ValueError('텍스트가 안전 영역을 벗어납니다. 문구를 줄이세요: '+text[:40])


def render_scene(spec: dict, kind: str = 'cover') -> Image.Image:
    size = COVER_SIZE if kind == 'cover' else CARD_SIZE
    w,h = size
    canvas = _draw_background(size, str(spec.get('bg',DEFAULT_BG)),_seed(spec.get('title','maple')))
    draw = ImageDraw.Draw(canvas)
    margin = 28
    # Dedicated masthead/title/caption areas: sprites never cover text.
    draw.rectangle((0,0,w,48), fill=INK)
    draw.text((margin,10),'주간 메랜  /  WEEKLY MAPLE',font=_font(22,True),fill=(255,244,224))
    title_h = 126 if kind=='cover' else 90
    draw.rectangle((margin,64,w-margin,64+title_h),fill=(255,244,224))
    _fit_text(draw,str(spec.get('title','')),(margin+20,72,w-2*margin-40,title_h-10),size=50 if kind=='cover' else 36,max_lines=2)
    top = 64+title_h+18
    bottom = h-65
    layout = spec.get('layout','hero')
    panels = spec.get('panels') or []
    if layout in ('comparison','briefing'):
        expected = 2 if layout=='comparison' else 3
        if len(panels)!=expected: raise ValueError(f'{layout}: panels {expected}개가 필요합니다.')
        if spec.get('sprites') or spec.get('bubbles'): raise ValueError('정보 카드에는 sprites/bubbles 대신 panels를 사용하세요.')
        gap=16; pw=(w-2*margin-gap*(expected-1))//expected
        for i,panel in enumerate(panels):
            x=margin+i*(pw+gap)
            draw.rectangle((x,top,x+pw,bottom),fill=(255,244,224),outline=INK,width=3)
            draw.rectangle((x,top,x+pw,top+6),fill=MAPLE_ORANGE)
            _fit_text(draw,str(panel.get('label','')),(x+14,top+18,pw-28,60),size=28,max_lines=2)
            _fit_text(draw,str(panel.get('text','')),(x+14,top+85,pw-28,bottom-top-100),size=24,max_lines=5)
    else:
        refs = spec.get('sprites') or []
        bubbles = spec.get('bubbles') or []
        if len(refs)>3 or len(bubbles)>2: raise ValueError('hero: 스프라이트3개·말풍선2개까지 허용합니다.')
        if bubbles:
            for i,bubble in enumerate(bubbles):
                bw=(w-2*margin)//len(bubbles)
                _fit_text(draw,str(bubble.get('text','')),(margin+i*bw,top,bw-16,42),size=24,fill=(255,255,255),max_lines=1)
            top+=54
        if refs:
            cell=(w-2*margin)//len(refs)
            for i,ref in enumerate(refs):
                sprite=_load_sprite(ref.get('type',''),int(ref.get('id',0)))
                if sprite is None: raise ValueError(f'표시할 수 없는 스프라이트: {ref}')
                sprite=sprite.crop(sprite.getbbox())
                ratio=min((cell-30)/sprite.width,(bottom-top-16)/sprite.height,5)
                sprite=sprite.resize((max(1,int(sprite.width*ratio)),max(1,int(sprite.height*ratio))),Image.Resampling.NEAREST)
                if ref.get('flip'): sprite=sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                x=margin+i*cell+(cell-sprite.width)//2
                canvas.paste(sprite,(x,bottom-sprite.height),sprite)
        else:
            # A deliberate typographic cover instead of unrelated random monsters.
            draw.rectangle((margin,top,w-margin,bottom),fill=INK)
            text_w=int((w-2*margin)*0.62)
            draw.text((margin+28,top+22),'THIS WEEK / FOCUS',font=_font(20,True),fill=MAPLE_ORANGE)
            _fit_text(draw,str(spec.get('kicker','이번 주의 변화와 발견')),(margin+28,top+64,text_w-44,bottom-top-85),size=52 if kind=='cover' else 32,fill=(255,244,224),max_lines=3)
            # Newspaper illustration is editorial decoration, not a fabricated game scene.
            px=margin+text_w+20; py=top+24; pw=w-margin-px-24; ph=bottom-py-24
            draw.rectangle((px+8,py+8,px+pw+8,py+ph+8),fill=MAPLE_ORANGE)
            draw.rectangle((px,py,px+pw,py+ph),fill=(255,244,224))
            draw.rectangle((px+16,py+16,px+pw-16,py+45),fill=MAPLE_ORANGE)
            for offset in range(66,int(ph)-16,26):
                draw.rectangle((px+16,py+offset,px+pw-16-(30 if offset%52 else 0),py+offset+7),fill=INK)
    draw.rectangle((0,h-48,w,h),fill=INK)
    _fit_text(draw,str(spec.get('caption','')),(margin,h-40,w-2*margin,36),size=22,fill=(255,244,224),max_lines=1)
    return canvas


RENDER_VERSION = 2


from crawler.weekly_quality import issue_render_digest


def validate_rendered_images(issue, out_dir):
    problems=[]
    try:
        manifest=json.loads((out_dir/'manifest.json').read_text())
        if manifest.get('version')!=RENDER_VERSION or manifest.get('issue_sha256')!=issue_render_digest(issue):
            problems.append('기사/연출이 렌더 이후 변경되었습니다. render를 다시 실행하세요.')
        expected={'cover':COVER_SIZE}
        index=0
        for section in issue.get('sections',[]):
            for article in section.get('articles',[]):
                if isinstance(article.get('card'),dict):
                    index+=1; slot=f'card-{index}'
                    if article.get('card_slot')!=slot: problems.append('카드 슬롯이 연출과 일치하지 않습니다.')
                    expected[slot]=CARD_SIZE
        if set(manifest.get('images',{}))!=set(expected): problems.append('렌더 이미지 슬롯 누락/불일치')
        for slot,size in expected.items():
            path=out_dir/f'{slot}.png'
            if hashlib.sha256(path.read_bytes()).hexdigest()!=manifest.get('images',{}).get(slot): problems.append(f'이미지 해시 불일치: {slot}')
            with Image.open(path) as image:
                if image.size!=size or image.format!='PNG': problems.append(f'이미지 형식/크기 오류: {slot}')
                image.verify()
    except (OSError,ValueError,KeyError,TypeError):
        problems.append('렌더 매니페스트 또는 이미지가 없거나 손상됐습니다. render를 다시 실행하세요.')
    return problems


def render_issue_images(issue: dict, out_dir: Path) -> dict[str, Path]:
    """호 JSON의 cover/card 연출을 모두 렌더. {slot: 파일경로} 반환.

    기사에 card 연출이 있으면 content에 card_slot을 심어 프론트가 참조하게 한다.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    issue.setdefault("_meta", {}).setdefault("editorial_review", {})["visual_approved"] = False
    # 재렌더 시 이전 카드 슬롯이 발행 페이로드에 섞이지 않도록 정확히 정리한다.
    for old_path in out_dir.glob("*.png"):
        old_path.unlink()
    rendered: dict[str, Path] = {}

    cover_spec = issue.get("cover")
    if isinstance(cover_spec, dict):
        path = out_dir / "cover.png"
        render_scene(cover_spec, "cover").save(path, optimize=True)
        rendered["cover"] = path

    card_idx = 0
    for section in issue.get("sections", []):
        for article in section.get("articles", []):
            article.pop("card_slot", None)
            card_spec = article.get("card")
            if not isinstance(card_spec, dict):
                continue
            card_idx += 1
            slot = f"card-{card_idx}"
            if not card_spec.get("title"):
                card_spec["title"] = article.get("title", "")
            path = out_dir / f"{slot}.png"
            render_scene(card_spec, "card").save(path, optimize=True)
            article["card_slot"] = slot
            rendered[slot] = path

    previews=out_dir/'previews'
    previews.mkdir(exist_ok=True)
    for stale in previews.glob('*.png'): stale.unlink()
    for slot,path in rendered.items():
        with Image.open(path) as original:
            original.resize((390,round(original.height*390/original.width)),Image.Resampling.LANCZOS).save(previews/f'{slot}.png')
    manifest={'version':RENDER_VERSION,'issue_sha256':issue_render_digest(issue),
        'images':{slot:hashlib.sha256(path.read_bytes()).hexdigest() for slot,path in rendered.items()}}
    (out_dir/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return rendered
