# tools/art/render.py が描き出した PNG を、ゲームで使う大きさにして assets/art/ に置く(README の絵は docs/)。
# 使い方: python tools/art/pack.py <render.py の出力フォルダ>
#   tako-0..2・ghost → 112 px(体の半径 16 px の 2 倍で、56 px 四方)
#   wall.png        → 4×4 の型の一覧(1 区画 80 px)。横は 左の縁・中・右の縁・両方の縁、縦は 上・中・下・上下(Kit.draw_block が open で選ぶ)
#   spike・slick・brittle → 80 px
#   sea.png         → 720×1280 のまま
#   deep.png        → 720×1280 のまま(遊びの画面の塔の奥の石積み。縦に繰り返す)
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1])
OUT = ROOT / "assets" / "art"
OUT.mkdir(parents=True, exist_ok=True)


def load(name):
    return Image.open(SRC / f"{name}.png").convert("RGBA")


def save(im, name):
    im.save(OUT / f"{name}.png", optimize=True)
    print(name, im.size, (OUT / f"{name}.png").stat().st_size)


def main():
    for n in ("tako-0", "tako-1", "tako-2", "ghost"):
        save(load(n).resize((112, 112), Image.LANCZOS), n)
    cell = 80
    atlas = Image.new("RGBA", (cell * 4, cell * 4))
    atlas.paste(load("wall-33"), (0, 0))
    atlas.paste(load("wall-13"), (cell * 3, 0))
    atlas.paste(load("wall-31"), (0, cell * 3))
    atlas.paste(load("wall-11"), (cell * 3, cell * 3))
    save(atlas, "wall")
    for n in ("spike", "slick", "brittle"):
        save(load(n), n)
    save(load("sea").convert("RGB"), "sea")
    save(load("deep").convert("RGB"), "deep")
    if (SRC / "promo-hero.png").exists():
        promo()
    return 0


def font(name, size, weight):
    f = ImageFont.truetype(str(ROOT / "tools" / "font_src" / name), size)
    try:
        f.set_variation_by_axes([weight])
    except OSError:
        pass
    return f


def promo():
    """README の見出し(docs/hero.png、1280×640 = GitHub の SNS 用の画像と同じ大きさ)と、アイコン(assets/art/icon.png)。"""
    sea = load("sea").convert("RGB")
    bg = sea.resize((1280, round(sea.height * 1280 / sea.width)), Image.LANCZOS).crop((0, 1150, 1280, 1790)).convert("RGBA")
    # 左を暗くして字を読みやすく
    shade = Image.new("L", (1280, 640))
    ImageDraw.Draw(shade).rectangle((0, 0, 1280, 640), fill=0)
    for x in range(1280):
        a = int(max(0.0, 1.0 - x / 760.0) * 170)
        ImageDraw.Draw(shade).line((x, 0, x, 640), fill=a)
    bg = Image.composite(Image.new("RGBA", bg.size, (4, 20, 29, 255)), bg, shade)
    bg.alpha_composite(load("promo-hero"))
    d = ImageDraw.Draw(bg)
    big = font("Fredoka.ttf", 132, 600)
    d.text((70, 120), "Tako", font=big, fill="#ff7a59", stroke_width=8, stroke_fill="#04141d")
    d.text((70, 250), "Tower", font=big, fill="#eaf6f4", stroke_width=8, stroke_fill="#04141d")
    d.text((76, 418), "タップした壁に、張り付いて登る", font=font("NotoSansJP.ttf", 38, 700), fill="#eaf6f4")
    d.text((78, 478), "ブラウザで遊べるタイムアタック", font=font("NotoSansJP.ttf", 28, 500), fill="#94b8c4")
    bg.convert("RGB").save(ROOT / "docs" / "hero.png", optimize=True)
    print("hero", (ROOT / "docs" / "hero.png").stat().st_size)
    # アイコン: 角の丸い海の板にタコ
    n = 512
    plate = sea.resize((n, round(sea.height * n / sea.width)), Image.LANCZOS).crop((0, 140, n, 140 + n)).convert("RGBA")
    tako = load("promo-tako")
    plate.alpha_composite(tako.resize((n, n), Image.LANCZOS))
    mask = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, n - 1, n - 1), radius=96, fill=255)
    icon = Image.new("RGBA", (n, n))
    icon.paste(plate, (0, 0), mask)
    icon.resize((256, 256), Image.LANCZOS).save(OUT / "icon.png", optimize=True)
    print("icon", (OUT / "icon.png").stat().st_size)


if __name__ == "__main__":
    sys.exit(main())
