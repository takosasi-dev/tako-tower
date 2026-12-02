# TakoTower の立体の絵を Blender で描き出す(画面設計書 §12)。共通の部品は同じフォルダの blendkit.py。
# 使い方: blender --background --factory-startup --python tools/art/render.py -- <出力フォルダ> [game|promo|all]
# 出る物(PNG・背景は透明)。このあと python tools/art/pack.py <出力フォルダ> が assets/art/ と docs/ に置く。
#   tako-0..2.png  タコの体と足(目は描かない。目はコードが向きとまばたきを付けて重ねる)。足の揺れの 3 コマ。1 マス = 4 倍
#   ghost.png      影のタコ(白っぽい)
#   wall-<名>.png  壁の板。33(3×3)・13(1×3)・31(3×1)・11(1×1)。1 マス = 80 px。地の模様は 1 マスごとに繰り返すので継ぎ目が出ない
#   spike / slick / brittle.png  1 マス(80 px)
#   sea.png        海の背景(720×1280)
#   promo-*.png    README とアイコンの絵
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import blendkit as K  # noqa: E402

OUT = K.ARGS[0] if K.ARGS else "."
WHAT = K.ARGS[1] if len(K.ARGS) > 1 else "all"
os.makedirs(OUT, exist_ok=True)

C_TAKO = "#ff7a59"
C_WALL = "#2b5163"
C_SPIKE = "#ff4d4d"
C_SLICK = "#a9ccd8"
C_BRITTLE = "#d2ae6f"


# ---- タコ(体の半径 = 1 単位 = 16 px。絵は 56 px 四方を 4 倍で 224 px、体の真ん中が絵の真ん中) ----
def tako(sc, body_hex, phase, ghost=False):
    skin = K.material("skin", body_hex, rough=0.38, sss=0.0 if ghost else 0.35, coat=0.35)
    K.bump(skin, scale=14.0, strength=0.06)
    K.ball("mantle", 1.0, (0, 0, 0.08), (1.0, 0.92, 0.96), skin)
    # 足 8 本(正面に 6 本、奥に 2 本)。根元は体の下半分、先は外へ巻く。phase で左右に揺らす
    for i in range(8):
        a = (i + 0.5) / 8.0 * math.pi * 2.0
        sx, sy = math.cos(a), math.sin(a)  # 体のまわりの向き(sy < 0 が手前)
        w = phase * (1 if i % 2 == 0 else -1) * 0.12
        pts = []
        rad = []
        for k in range(6):
            t = k / 5.0
            spread = 0.45 + 0.35 * t
            x = sx * spread + w * t + sx * 0.25 * t * t
            y = sy * 0.55 * (0.6 + 0.4 * t)
            z = -0.55 - 0.85 * t + 0.35 * t * t * t
            pts.append((x, y, z))
            rad.append(0.2 * (1.0 - 0.8 * t))
        K.tube(f"leg{i}", pts, rad, skin)
    K.ortho_cam(sc, 3.5, (224, 224), (0, 0))


def render_takos():
    for i, ph in enumerate((-1.0, 0.0, 1.0)):
        sc = K.reset(64)
        K.world(sc, "#3d6d80", "#081c26", 0.6)
        K.studio(1.2)
        tako(sc, C_TAKO, ph)
        K.render(sc, f"{OUT}/tako-{i}.png")
    sc = K.reset(64)
    K.world(sc, "#b0d8e6", "#3a5a66", 1.2)
    K.studio(1.2, 0.8)
    tako(sc, "#e6f6fa", 0.0, ghost=True)
    K.render(sc, f"{OUT}/ghost.png")


# ---- 壁(1 マス = 1 単位 = 40 px。描くのは 80 px) ----
def periodic_stone(m, cell=1.0, strength=0.25, radius=0.55):
    """cell ごとに繰り返す石の地(x と z をそれぞれ円に巻いて 4 次元の雑音へ渡す)。radius で粒の細かさ。"""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])

    def trig(src, fn, r=radius):
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 2 * math.pi / cell
        nt.links.new(src, mul.inputs[0])
        f = nt.nodes.new("ShaderNodeMath")
        f.operation = fn
        nt.links.new(mul.outputs[0], f.inputs[0])
        s = nt.nodes.new("ShaderNodeMath")
        s.operation = "MULTIPLY"
        s.inputs[1].default_value = r
        nt.links.new(f.outputs[0], s.inputs[0])
        return s.outputs[0]

    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(trig(sep.outputs["X"], "COSINE"), comb.inputs["X"])
    nt.links.new(trig(sep.outputs["X"], "SINE"), comb.inputs["Y"])
    nt.links.new(trig(sep.outputs["Z"], "COSINE"), comb.inputs["Z"])
    w = trig(sep.outputs["Z"], "SINE")
    out = None
    for scale, det in ((3.0, 2.0), (9.0, 3.0)):
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.noise_dimensions = "4D"
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = det
        nt.links.new(comb.outputs[0], tex.inputs["Vector"])
        nt.links.new(w, tex.inputs["W"])
        if out is None:
            out = tex.outputs["Fac"]
        else:
            mix = nt.nodes.new("ShaderNodeMath")
            mix.operation = "ADD"
            nt.links.new(out, mix.inputs[0])
            nt.links.new(tex.outputs["Fac"], mix.inputs[1])
            out = mix.outputs[0]
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = 0.05
    nt.links.new(out, bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def wall(cols, rows, name):
    sc = K.reset(96)
    K.world(sc, "#5c8fa3", "#06141c", 0.55)
    K.sun_light(3.8)
    K.sun_light(5.0, (-12, 0, 0), "#d8fbff")  # 真上から: 上の縁を明るく(前の版の明るい縁の線の代わり)
    m = periodic_stone(K.material("stone", C_WALL, rough=0.62, coat=0.15))
    # 前の面が y = -0.5。中心をマスの角に合わせる(左上のマスの中心が (0.5, -0.5))
    K.rbox("slab", cols, rows, 1.0, 0.25, (cols / 2.0, 0, -rows / 2.0), m, seg=6)
    K.ortho_cam(sc, cols, (cols * 80, rows * 80), (cols / 2.0, -rows / 2.0))
    K.render(sc, f"{OUT}/wall-{name}.png")


def tile_spike():
    sc = K.reset(96)
    K.world(sc, "#5c8fa3", "#06141c", 0.7)
    K.studio(1.0)
    m = K.material("spike", C_SPIKE, rough=0.3, coat=0.6, sss=0.15)
    base = K.material("base", "#7a1f2a", rough=0.5)
    for h in range(2):
        x = 0.25 + 0.5 * h
        K.cone(f"s{h}", 0.22, 0.86, (x, 0, -0.55), (0, 0, 0), m)
        K.ball(f"b{h}", 0.2, (x, 0, -0.95), (1.1, 1.0, 0.45), base)
    K.ortho_cam(sc, 1.0, (80, 80), (0.5, -0.5))
    K.render(sc, f"{OUT}/spike.png")


def tile_slick():
    sc = K.reset(96)
    K.world(sc, "#d8f2ff", "#2a4a58", 0.5)
    K.sun_light(2.2)
    # 平らな氷(縁を付けない。並べて 1 枚に見える)。白い筋はコードが上に引く
    m = periodic_stone(K.material("ice", "#8fb8c8", rough=0.12, coat=1.0), strength=0.08)
    K.rbox("ice", 1.0, 1.0, 1.0, 0.0, (0.5, 0, -0.5), m)
    K.ortho_cam(sc, 1.0, (80, 80), (0.5, -0.5))
    K.render(sc, f"{OUT}/slick.png")


def tile_brittle():
    sc = K.reset(96)
    K.world(sc, "#5c8fa3", "#06141c", 0.8)
    K.studio(1.0)
    m = K.material("sand", C_BRITTLE, rough=0.85)
    K.bump(m, scale=22.0, strength=0.45, detail=6.0)
    # 4 つの欠けた塊(崩れそうに見える)
    for q in range(4):
        cx = 0.29 + 0.42 * (q % 2)
        cz = -0.29 - 0.42 * (q // 2)
        o = K.rbox(f"c{q}", 0.4, 0.4, 0.6, 0.09, (cx, 0, cz), m, seg=3)
        o.rotation_euler = (0, math.radians((q * 37) % 9 - 4), 0)
    K.ortho_cam(sc, 1.0, (80, 80), (0.5, -0.5))
    K.render(sc, f"{OUT}/brittle.png")


# ---- 遊びの画面の塔の奥の壁(720×1280 = 7.2×12.8 単位)。縦に繰り返して流すので、上下の端がつながる ----
def deep():
    sc = K.reset(64)
    K.world(sc, "#3d7186", "#071820", 0.5)
    K.sun_light(2.4, (35, 0, -25), "#cfefff")
    import random
    rnd = random.Random(11)
    # 石積み: 1 段 0.8(80 px)、石の幅 1.6。16 段 = 12.8 でちょうど 1 周なので、縦に並べても段がずれない
    mortar = K.material("mortar", "#0f2129", rough=0.95)
    K.rbox("back", 7.6, 12.8, 0.2, 0.0, (3.6, 0.3, -6.4), mortar)
    looks = [periodic_stone(K.material(f"stone{i}", c, rough=0.8), cell=12.8, strength=0.3, radius=9.0)
             for i, c in enumerate(("#4f7384", "#46697a", "#587c8c", "#3f6171"))]
    for row in range(16):
        z = -0.4 - 0.8 * row
        x = -0.8 if row % 2 else 0.0
        while x < 7.2:
            w = 1.6 - 0.06
            o = K.rbox(f"b{row}_{x:.1f}", w, 0.74, 0.5, 0.09, (x + 0.8, rnd.uniform(-0.04, 0.04), z), rnd.choice(looks), seg=3)
            o.rotation_euler = (0, math.radians(rnd.uniform(-1.2, 1.2)), 0)
            x += 1.6
    K.ortho_cam(sc, 7.2, (720, 1280), (3.6, -6.4))
    K.render(sc, f"{OUT}/deep.png")


# ---- 海の背景(720×1280 の画面 = 7.2×12.8 単位) ----
def sea():
    sc = K.reset(48)
    sc.render.film_transparent = False
    K.world(sc, "#14506a", "#061a25", 1.0)
    els = [n for n in sc.world.node_tree.nodes if n.type == "VALTORGB"][0].color_ramp.elements
    els[0].position, els[1].position = 0.42, 0.62  # 見えている空の範囲(カメラはほぼ水平)に濃淡を収める
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 2.2
    sun.color = K.lin("#bff6ff")[:3]
    so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(20), math.radians(-12), 0)
    bpy.context.collection.objects.link(so)
    rock = K.material("rock", "#0c2a36", rough=0.9)
    K.bump(rock, scale=1.4, strength=0.6, detail=8.0)
    kelp = K.material("kelp", "#0f4a46", rough=0.7, sss=0.2)
    coral = K.material("coral", "#a8455a", rough=0.6)
    K.bump(rock, scale=3.0, strength=0.5, kind="voronoi")
    for m in (rock, kelp, coral):
        K.fog(m, "#12485e", "#071d28", start=3.0, end=24.0, low_z=-7.0, high_z=6.0)
    # 海の底と、奥の岩の柱(不ぞろいな石を積む。遠いほど霧に溶ける)
    K.rbox("floor", 40, 2, 40, 0.5, (0, 10, -7.4), rock)
    import random
    rnd = random.Random(7)
    for i, (x, y, h, w) in enumerate(((-3.6, 6, 9, 1.6), (3.9, 9, 12, 2.2), (-1.0, 22, 16, 3.0), (2.0, 4, 4.5, 1.2), (-4.5, 14, 13, 2.6))):
        z = -6.4
        while z < -6.4 + h:
            s = w * rnd.uniform(0.42, 0.62)
            o = K.ball(f"stone{i}_{z:.1f}", s, (x + rnd.uniform(-0.25, 0.25) * w, y, z + s * 0.6),
                       (rnd.uniform(0.9, 1.3), rnd.uniform(0.8, 1.1), rnd.uniform(0.55, 0.8)), rock, seg=16)
            o.rotation_euler = (rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), rnd.uniform(0, 3.1))
            z += s * 1.05
    # 昆布(幅のある帯が揺れて立つ)
    for i in range(11):
        x = -3.6 + i * 0.72 + rnd.uniform(-0.2, 0.2)
        y = 1.2 + (i % 4) * 2.0
        n = 9
        tall = rnd.uniform(0.45, 0.7)
        pts = [(x + 0.3 * math.sin(k * 0.8 + i), y, -6.4 + k * tall) for k in range(n)]
        K.tube(f"kelp{i}", pts, [0.16 * (1 - 0.55 * k / n) for k in range(n)], kelp, res=2)
    # 枝の珊瑚
    for i in range(6):
        x, y = -3.3 + i * 1.35 + rnd.uniform(-0.2, 0.2), 1.6 + (i % 3) * 1.4
        for b in range(5):
            a = -1.0 + b * 0.5 + rnd.uniform(-0.2, 0.2)
            ln = rnd.uniform(0.5, 0.9)
            pts = [(x, y, -6.4), (x + math.sin(a) * ln * 0.4, y, -6.4 + ln * 0.5), (x + math.sin(a) * ln, y + rnd.uniform(-0.2, 0.2), -6.4 + ln)]
            K.tube(f"coral{i}_{b}", pts, [0.09, 0.07, 0.06], coral, res=3)
    cd = bpy.data.cameras.new("cam")
    cd.lens = 32
    cam = bpy.data.objects.new("cam", cd)
    cam.location = (0, -9.0, -1.2)
    cam.rotation_euler = (math.radians(93), 0, 0)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 720, 1280
    sc.render.resolution_percentage = 100
    K.render(sc, f"{OUT}/sea.png")


# ---- README とアイコンの絵 ----
def promo():
    # アイコン: 正方形 1024、タコだけ(背景は pack.py が丸い海の板を敷く)
    sc = K.reset(160)
    K.world(sc, "#3d6d80", "#081c26", 0.6)
    K.studio(1.2)
    tako(sc, C_TAKO, 0.0)
    eye = K.material("eye", "#0f1216", rough=0.1, coat=1.0)
    for s in (-1, 1):
        K.ball(f"eye{s}", 0.16, (s * 0.36, -0.86, 0.26), (1, 0.6, 1.15), eye)
    sc.camera.data.ortho_scale = 4.2
    sc.render.resolution_x = sc.render.resolution_y = 1024
    K.render(sc, f"{OUT}/promo-tako.png")
    # 見出し: 横 1280×640。塔の壁に張り付いて腕を伸ばすタコを、少し斜めから
    sc = K.reset(160)
    sc.render.film_transparent = True
    K.world(sc, "#3d6d80", "#081c26", 0.7)
    K.studio(3.0)
    stone = periodic_stone(K.material("stone", C_WALL, rough=0.62, coat=0.15))
    spike = K.material("spike", C_SPIKE, rough=0.3, coat=0.6)
    for (x, z, w, h) in ((-0.5, 0, 1, 9), (6.5, 0, 1, 9), (1.5, 2.0, 3, 0.8), (3.5, 5.0, 3, 0.8), (1.0, 7.5, 2.5, 0.8)):
        K.rbox(f"w{x}{z}", w, h, 1.2, 0.22, (x + w / 2.0, 0.4, z - h / 2.0 + (h if h > 1 else 0)), stone, seg=6)
    for k in range(4):
        K.cone(f"sp{k}", 0.2, 0.7, (3.8 + 0.5 * k, 0.4, 5.75), (0, 0, 0), spike)
    skin = K.material("skin", C_TAKO, rough=0.38, sss=0.35, coat=0.35)
    bx, bz = 5.55, 2.9  # 右の壁に張り付いた体
    K.ball("mantle", 0.8, (bx, -0.3, bz), (1.0, 0.92, 0.96), skin)
    for i in range(8):
        a = (i + 0.5) / 8.0 * math.pi * 2.0
        sx, sy = math.cos(a), math.sin(a)
        ts = (0, 0.25, 0.5, 0.75, 1.0)
        pts = [(bx + sx * (0.35 + 0.25 * t) + 0.55 * t * t, -0.3 + sy * 0.4, bz - 0.45 - 0.65 * t + 0.2 * t * t) for t in ts]
        K.tube(f"leg{i}", pts, [0.17 * (1 - 0.75 * t) for t in ts], skin)
    # 上の足場の端へ伸びる腕(先が足場の下の面に吸い付く)
    K.tube("arm", [(bx - 0.3, -0.3, bz + 0.55), (bx - 0.75, -0.35, bz + 1.1), (bx - 1.25, -0.3, bz + 1.5), (bx - 1.6, -0.1, bz + 1.62)],
           [0.14, 0.12, 0.1, 0.13], skin)
    eye = K.material("eye", "#0f1216", rough=0.1, coat=1.0)
    for s in (-1, 1):
        K.ball(f"eye{s}", 0.13, (bx + s * 0.28, -0.98, bz + 0.15), (1, 0.6, 1.1), eye)
    # 場面を右 6 割に寄せる(左は pack.py が題字を置く)
    K.persp_cam(sc, (-0.4, -19.0, 7.4), (0.9, 0, 3.4), 50, (1280, 640))
    K.render(sc, f"{OUT}/promo-hero.png")


if WHAT in ("game", "all"):
    render_takos()
    for c, r, n in ((3, 3, "33"), (1, 3, "13"), (3, 1, "31"), (1, 1, "11")):
        wall(c, r, n)
    tile_spike()
    tile_slick()
    tile_brittle()
    sea()
if WHAT in ("promo", "all"):
    promo()
