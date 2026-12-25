"""트리 콘테스트 미리보기 배경(web/public/tree-contest/bg-*.webp)을 원본 리소스로 다시 만든다.

메이플랜드 「크리스마스의 언덕」 화면(2026-12-25 유저 스크린샷)은
  - 트리 · 땅 · 울타리 · 눈사람: GMS v92 맵 209000011 과 같고
  - 하늘 · 산 · 숲: GMS v8~55 의 Back/snowyDarkrock.img 그림과 같다(v62부터 파란 밤으로 바뀜).
두 버전을 합치고, 하늘 쪽 위치는 스크린샷에 맞췄다.

크리스마스의 언덕은 방이 15개(맵 209000001~209000015)이고 방마다 트리 · 발판 · 집 배치가 다르다.
방별 좌표는 scripts/tree_rooms.json — GMS v92 맵 자료(maplestory.io)에서 뽑은 큰 트리 · 전구 · 목도리 눈사람 위치.
메랜 화면과 맞춰 본 방은 11번과 15번(2026-12-25 유저 스크린샷)이고, 나머지는 원작 자료 기준이다.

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
FIRS = [("ani/0/0", -90, 345), ("ani/0/1", 250, 345), ("ani/1/0", 86, 340), ("ani/1/1", 440, 340), ("ani/2/0", 1146, 338)]
ROOMS = {int(n): r for n, r in json.loads((Path(__file__).parent / "tree_rooms.json").read_text()).items()}
GROUND_SHIFT = 493  # 맵 y좌표 → 화면 y. 11번 방(스크린샷 기준)과 같은 높이에 땅이 온다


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


def tree(kind: int):
    origin = wz(92, f"{BULB}/{kind}/0/origin")["value"]
    return sprite(92, f"{BULB}/{kind}/0"), origin["x"], origin["y"]


def paste(canvas: Image.Image, img: Image.Image, x: int, y: int) -> None:
    layer = Image.new("RGBA", canvas.size)
    layer.paste(img, (x, y))
    canvas.alpha_composite(layer)


def bulbs(render: Image.Image, room: dict, origin, frames) -> Image.Image:
    """맵 렌더는 전구가 모두 꺼진 그림이라, 스크린샷처럼 일부를 켠다. origin = 렌더 왼쪽 위의 맵 좌표"""
    out = render.copy()
    for i, (kind, x, y) in enumerate(room["lamps"]):
        img, cx, cy = frames[str(kind), 1 + i % 3]
        paste(out, img, x - origin[0] - cx, y - origin[1] - cy)
    return out


def tip(img: Image.Image) -> tuple[int, int]:
    """가장 위에 있는 불투명한 점 = 큰 트리의 꼭대기 (모든 방에서 큰 트리가 가장 높다)"""
    solid = img.getchannel("A").point(lambda a: 255 if a > 200 else 0)
    top = solid.getbbox()[1]
    left, _, right, _ = solid.crop((0, top, img.width, top + 1)).getbbox()
    return (left + right) // 2, top


def render_origin(render: Image.Image, room: dict, trees) -> tuple[int, int]:
    """렌더 왼쪽 위가 맵 좌표로 어디인지 — 트리 꼭대기 위치로 맞춘다"""
    kind, x, y = room["tree"]
    img, cx, cy = trees[kind]
    (tx, ty), (rx, ry) = tip(img), tip(render)
    return x - cx + tx - rx, y - cy + ty - ry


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


def room_scene(render, room, art, trees, npc, frames, seed):
    """방 하나를 게임 화면 구도로. (그림, 트리 자리 %)"""
    ox, oy = render_origin(render, room, trees)
    # 땅이 끝나는 곳까지만 보이게 자른다 (13번 방은 땅이 짧다)
    ground = render.getchannel("A").crop((0, render.height - 120, render.width, render.height - 100)).getbbox()
    width = min(WIDE[0], ground[2] - ground[0] - 20)
    left = (ground[0] + ground[2] - width) // 2
    x0, y0 = -left, oy + GROUND_SHIFT  # 렌더를 놓는 자리
    scene = night((width, WIDE[1]), art)
    paste(scene, bulbs(render, room, (ox, oy), frames), x0, y0)
    nx, ny = room["npc"]
    paste(scene, npc, nx - ox + x0 - npc.width // 2, ny + GROUND_SHIFT - npc.height)
    snow(scene, round(34 * width / WIDE[0]), seed=seed)
    kind, tx, ty = room["tree"]
    img, cx, cy = trees[kind]
    pct = lambda v, whole: round(v / whole * 100, 1)
    rect = (pct(tx - cx - ox + x0, width), pct(ty - cy + GROUND_SHIFT, WIDE[1]), pct(img.width, width), pct(img.height, WIDE[1]))
    return scene, rect


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="web/public/tree-contest")
    out = Path(ap.parse_args().out)
    (out / "rooms").mkdir(parents=True, exist_ok=True)
    keys = ["back/1", MOUNTAIN[0], HILLS[0], FOREST[0], *(f[0] for f in FIRS)]
    with ThreadPoolExecutor(6) as pool:
        art = dict(zip(keys, pool.map(lambda k: sprite(55, f"{BACK}/{k}"), keys)))
        maps = dict(zip(ROOMS, pool.map(
            lambda n: Image.open(io.BytesIO(fetch(f"{API}/gms/92/map/2090000{n:02d}/render"))).convert("RGBA"), ROOMS)))

        # 전구는 받침 방향이 다른 세 종류
        lamp_keys = [(kind, f) for kind in "567" for f in (1, 2, 3)]
        frames = dict(zip(lamp_keys, pool.map(lambda k: lamp(*k), lamp_keys)))
        tree_keys = [2, 3, 4]
        trees = dict(zip(tree_keys, pool.map(lambda k: tree(k), tree_keys)))
        npc = Image.open(io.BytesIO(fetch(f"{API}/gms/92/npc/2001004/icon"))).convert("RGBA")

    # 실제 맵(가로) — 스크린샷과 같은 구도
    wide = night(WIDE, art)
    paste(wide, bulbs(maps[11], ROOMS[11], render_origin(maps[11], ROOMS[11], trees), frames), *FOREGROUND)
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
        fg = bulbs(maps[n], ROOMS[n], render_origin(maps[n], ROOMS[n], trees), frames) if n == 1 else maps[n]
        paste(scene, fg, -cut[0], -cut[1])
        snow(scene, 14, seed=n)
        scene.convert("RGB").resize((900, 1200), Image.LANCZOS).save(out / f"bg-{name}.webp", quality=86, method=6)

    # 방마다 한 장 + 고르기용 작은 그림. 11번 방은 위에서 만든 bg-map 을 그대로 쓴다
    print("web/app/guild/tree-contest/preview/page.tsx 의 ROOMS 에 넣을 값 [방, 너비, 트리 x · y · w · h]")
    for n, room in ROOMS.items():
        scene, rect = room_scene(maps[n], room, art, trees, npc, frames, seed=n)
        if n == 11:
            scene = wide
        else:
            size = (round(scene.width * 949 / 732), 949)
            scene.convert("RGB").resize(size, Image.LANCZOS).save(out / "rooms" / f"{n}.webp", quality=82, method=6)
            print(f"  [{n}, {size[0]}, {', '.join(map(str, rect))}],")
        thumb = scene.convert("RGB")
        thumb.thumbnail((288, 180), Image.LANCZOS)
        thumb.save(out / "rooms" / f"{n}-s.webp", quality=74, method=6)


if __name__ == "__main__":
    main()
