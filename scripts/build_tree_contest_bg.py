"""트리 콘테스트 미리보기 배경(web/public/tree-contest/bg-*.webp)을 원본 리소스로 다시 만든다.

메이플랜드 「크리스마스의 언덕」 화면(2026-12-25 유저 스크린샷)은
  - 트리 · 땅 · 울타리 · 눈사람: GMS v92 맵 209000011 과 같고
  - 하늘 · 산 · 숲: GMS v8~55 의 Back/snowyDarkrock.img 그림과 같다(v62부터 파란 밤으로 바뀜).
두 버전을 합치고, 하늘 쪽 위치는 스크린샷에 맞췄다.

    .venv/bin/python scripts/build_tree_contest_bg.py [--out web/public/tree-contest]
"""
import argparse
import base64
import io
import json
import random
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

API = "https://maplestory.io/api"
BACK = "Back/snowyDarkrock.img"
BULB = "Obj/acc3.img/christmas/natuer"  # 5·6·7 = 전구(0 꺼짐 ~ 3 가장 밝음)

# 하늘 조각의 왼쪽 위 좌표 (1388×732 기준)
WIDE = (1388, 732)
MOON = (126, -120)
MOUNTAIN = ("back/2", -135, 205)
HILLS = ("back/4", -160, 292)
FOREST = ("back/5", 0, 372)
FOREGROUND = (23, 80)
TREE_AT = {1: (352, 0), 11: (511, 0)}
FIRS = [("ani/0/0", -90, 345), ("ani/0/1", 250, 345), ("ani/1/0", 86, 340), ("ani/1/1", 440, 340), ("ani/2/0", 1146, 338)]


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            return urllib.request.urlopen(req, timeout=20).read()
        except OSError:
            if attempt == 2:
                raise
    raise AssertionError


def wz(version: int, path: str):
    return json.loads(fetch(f"{API}/wz/GMS/{version}/Map/{path}"))


def sprite(version: int, path: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(wz(version, path)["value"]))).convert("RGBA")


def lamp(kind: str, frame: int):
    origin = wz(92, f"{BULB}/{kind}/{frame}/origin")["value"]
    return sprite(92, f"{BULB}/{kind}/{frame}"), origin["x"], origin["y"]


def paste(canvas: Image.Image, img: Image.Image, x: int, y: int) -> None:
    layer = Image.new("RGBA", canvas.size)
    layer.paste(img, (x, y))
    canvas.alpha_composite(layer)


def bulbs(n: int, render: Image.Image, frames) -> Image.Image:
    """맵 렌더는 전구가 모두 꺼진 그림이라, 스크린샷처럼 일부를 켠다"""
    obj = f"Map/Map2/2090000{n:02d}.img/1/obj"
    ids = sorted(wz(92, obj)["children"], key=int)
    prop = lambda i, k: wz(92, f"{obj}/{i}/{k}")["value"]
    with ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(lambda i: (prop(i, "l1"), str(prop(i, "l2")), prop(i, "x"), prop(i, "y")), ids))
    tree = next(row for row in rows if row[:2] == ("natuer", "2"))
    out = render.copy()
    # 트리 그림의 원점은 (252, 246), 렌더 안에서의 왼쪽 위는 TREE_AT
    ox, oy = tree[2] - 252 - TREE_AT[n][0], tree[3] - 246 - TREE_AT[n][1]
    lamps = [row for row in rows if row[0] == "natuer" and row[1] in "567"]
    for i, (_, kind, x, y) in enumerate(lamps):
        img, cx, cy = frames[kind, 1 + i % 3]
        paste(out, img, x - ox - cx, y - oy - cy)
    return out


def night(size, art, dx=0, dy=0, moon=MOON):
    """검은 밤하늘 · 달 · 산 · 숲. dx/dy = 넓은 장면 기준에서 옮길 거리"""
    canvas = Image.new("RGBA", size, (0, 0, 0, 255))
    paste(canvas, art["back/1"], *moon)
    for key, x, y in (MOUNTAIN, HILLS, FOREST):
        w = art[key].width
        for left in range((x + dx) % w - w, size[0], w):
            paste(canvas, art[key], left, y + dy)
    for key, x, y in FIRS:
        paste(canvas, art[key], x + dx, y + dy)
    return canvas


def snow(canvas, count, seed=11):
    """스크린샷처럼 드문드문 내리는 눈"""
    rnd = random.Random(seed)
    layer = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        x, y, r = rnd.randrange(canvas.width), rnd.randrange(int(canvas.height * 0.85)), rnd.uniform(4, 6)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 215))
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1.6)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="web/public/tree-contest")
    out = Path(ap.parse_args().out)
    keys = ["back/1", MOUNTAIN[0], HILLS[0], FOREST[0], *(f[0] for f in FIRS)]
    with ThreadPoolExecutor(6) as pool:
        art = dict(zip(keys, pool.map(lambda k: sprite(55, f"{BACK}/{k}"), keys)))
        maps = dict(zip((1, 2, 11), pool.map(
            lambda n: Image.open(io.BytesIO(fetch(f"{API}/gms/92/map/2090000{n:02d}/render"))).convert("RGBA"), (1, 2, 11))))

        # 전구는 받침 방향이 다른 세 종류
        lamp_keys = [(kind, f) for kind in "567" for f in (1, 2, 3)]
        frames = dict(zip(lamp_keys, pool.map(lambda k: lamp(*k), lamp_keys)))
        npc = Image.open(io.BytesIO(fetch(f"{API}/gms/92/npc/2001004/icon"))).convert("RGBA")

    # 실제 맵(가로) — 스크린샷과 같은 구도
    wide = night(WIDE, art)
    paste(wide, bulbs(11, maps[11], frames), *FOREGROUND)
    paste(wide, npc, 333, 338)  # 목도리 눈사람
    snow(wide, 34)
    wide.convert("RGB").resize((1800, 949), Image.LANCZOS).save(out / "bg-map.webp", quality=86, method=6)

    # 세로 두 장은 트리만 크게. 저장된 팀 배치가 어긋나지 않게 v4.36.1 때의 자르는 위치(cut)와 배율을 그대로 쓴다
    for name, n, scale, cut, horizon, moon in (
        ("bulb", 1, 1.4, (299, -146), 673, (-150, -140)),
        ("ribbon", 2, 1.75, (143, 60), 575, (-172, -180)),
    ):
        size = (round(900 / scale), round(1200 / scale))
        scene = night(size, art, dx=-20, dy=horizon - 642, moon=moon)
        fg = bulbs(n, maps[n], frames) if n in TREE_AT else maps[n]
        paste(scene, fg, -cut[0], -cut[1])
        snow(scene, 14, seed=n)
        scene.convert("RGB").resize((900, 1200), Image.LANCZOS).save(out / f"bg-{name}.webp", quality=86, method=6)


if __name__ == "__main__":
    main()
