# 塔とタコの描画と演出(画面設計書 §3・§9、仕様書 §9.13)。見えている行のマスだけを描く。塔の座標で描き、play が位置をずらす。
# climb.snapshot() と events を読むだけで、ゲームの決まりは持たない(INV-1)。演出の時間は実時間(ms)で数える。
extends Node2D

const B := preload("res://core/balance.gd")
const Grid := preload("res://core/grid.gd")
const Climb := preload("res://core/climb.gd")
const Kit := preload("res://ui/kit.gd")

var climb: RefCounted
var ghost: RefCounted = null  # 影の Climb(無ければ null)
var view_top := 0.0
var now_ms := 0
var draws := 0  # 描いた回数(smoke が読む)

var _arm_at := -100000  # cast_ok の時刻
var _squash_at := -100000
var _squash_axis := Vector2.ZERO  # つぶれる向き(張り付き・着地)
var _rings: Array = []  # [{p, at}]
var _misses: Array = []  # 空振りの腕 [{from, to, kind, at}]
var _miss_circle_at := -100000
var _pieces: Array = []  # 崩れたマスの破片 [{col, row, at}]
# 磨きで足した物(仕様書 §14): 目の向き・ミスの散る線・ゴールの輪
var _look := Vector2.ZERO  # 目を寄せる向き(最後に腕を出した向き)
var _last_p := Vector2.ZERO  # 前に描いた体の位置(ミスの時、散る線をここに出す)
var _bursts: Array = []  # [{p, at, color, ms}]
const GONE_ALPHA := 0.2  # 崩れた跡の点線の濃さ
# 遊びの画面の海(v0.3.1): タイトルと同じ上からの光と泡を、塔のマスより後ろに薄く描く。画面に止まった位置で描く(塔と一緒に流れない)
var still := false  # 点滅を弱める: 光を揺らさず、泡を半分の速さに
const BUBBLES := 9
var _bubbles: Array = Kit.bubble_seeds(BUBBLES, 777)


func event(e: Dictionary) -> void:
	match e["type"]:
		"cast_ok":
			_arm_at = now_ms
			_look = (Vector2(e["x"], e["y"]) - Vector2(climb.x, climb.y)).normalized()
		"stick":
			_squash_at = now_ms
			_squash_axis = Vector2(e["dx"], e["dy"])
			# 続けて張り付くほど輪が少し大きい(上限 6 回分)
			_rings.append({"p": Vector2(e["x"], e["y"]), "at": now_ms, "grow": 28.0 + 4.0 * mini(int(e["chain"]) - 1, 6)})
		"land":
			_squash_at = now_ms
			_squash_axis = Vector2(0, 1)
		"cast_miss":
			_misses.append({"from": Vector2(e["from_x"], e["from_y"]), "to": Vector2(e["x"], e["y"]), "kind": e["result"], "at": now_ms})
			_miss_circle_at = now_ms
			_look = (Vector2(e["x"], e["y"]) - Vector2(e["from_x"], e["from_y"])).normalized()
		"miss":
			_bursts.append({"p": _last_p, "at": now_ms, "color": Kit.C_SPIKE, "ms": 300.0})
		"goal":
			_bursts.append({"p": Vector2(climb.x, climb.y), "at": now_ms, "color": Kit.C_FAST, "ms": 400.0})
		"crumble":
			_pieces.append({"col": e["col"], "row": e["row"], "at": now_ms})


func _draw() -> void:
	if climb == null:
		return
	draws += 1
	var grid: RefCounted = climb.grid
	var t := float(B.TILE)
	var top := view_top
	var bottom := view_top + B.VIEW_H
	# 背景: 区画ごとに少しずつ明るく(下が暗い)
	var tower: RefCounted = climb.tower
	for i in B.SEGMENTS:
		var y0 := float(tower.seg_top_row(i) * B.TILE)
		draw_rect(Rect2(0, y0, B.VIEW_W, B.ROWS * t), Kit.C_BG.lerp(Kit.C_FIELD_TOP, i / float(B.SEGMENTS)))
	draw_rect(Rect2(0, 0, B.VIEW_W, B.GOAL_ROWS * t), Kit.C_FIELD_TOP)
	_draw_deep(top)
	_draw_water(top)
	var shake := {}
	for b: Dictionary in climb.snapshot()["brittle"]:
		if not b["gone"]:
			shake[int(b["row"]) * grid.cols + int(b["col"])] = int(b["left"])
		else:
			# 崩れて空いたマスに、薄い点線の跡を残す。戻る前の 0.5 秒で濃くなる(予告なしに戻らないように。磨きで足した物)
			var a := GONE_ALPHA + (1.0 - clampf(int(b["left"]) / 60.0, 0.0, 1.0)) * 0.35
			_dotted(Rect2(int(b["col"]) * t, int(b["row"]) * t, t, t).grow(-3), Color(Kit.C_BRITTLE, a))
	var r0 := maxi(floori(top / t) - 1, 0)
	var r1 := mini(floori(bottom / t) + 1, grid.rows - 1)
	_draw_shadows(grid, r0, r1, t)
	for row in range(r0, r1 + 1):
		for col in grid.cols:
			var k: int = grid.kind(col, row)
			if k == Grid.EMPTY:
				continue
			var rect := Rect2(col * t, row * t, t, t)
			match k:
				Grid.WALL:
					Kit.draw_block(self, rect, open_sides(grid, col, row))
					if (row - (B.GOAL_ROWS - 1)) % B.ROWS == 0 and col >= 7 and col <= 10:
						draw_line(rect.position, rect.position + Vector2(t, 0), Kit.C_LEDGE, 2.0)
				Grid.SLICK:
					var ice := Kit.art("slick")
					if ice != null:
						draw_texture_rect(ice, rect, false)
					else:
						draw_rect(rect, Kit.C_SLICK)
					var dark := Color(1, 1, 1, 0.75)
					for s: float in [0.2, 0.5, 0.8]:
						draw_line(rect.position + Vector2(s * t - 6, t - 4), rect.position + Vector2(s * t + 6, 4), dark, 1.5, true)
				Grid.SPIKE:
					var sp := Kit.art("spike")
					if sp != null:
						draw_texture_rect(sp, rect, false)
					else:
						for h in 2:
							var x0 := rect.position.x + h * t / 2.0
							draw_colored_polygon(PackedVector2Array([Vector2(x0 + 1, rect.end.y), Vector2(x0 + t / 4.0, rect.position.y + 4),
								Vector2(x0 + t / 2.0 - 1, rect.end.y)]), Kit.C_SPIKE)
				Grid.BRITTLE:
					var left: int = shake.get(row * grid.cols + col, -1)
					var off := Vector2.ZERO
					var cracks := 1
					if left >= 0:
						off = Vector2(1.5 * sin(now_ms * 0.09 + col), 0)  # 震える
						cracks = 1 + int(3.0 * (1.0 - left / float(B.CRUMBLE_TICKS)))
					_draw_brittle(rect.grow(-3).get_center() + off, t - 6, cracks)
	for p: Dictionary in _pieces:
		var age := (now_ms - int(p["at"])) / 300.0
		if age >= 1.0:
			continue
		var base := Vector2(int(p["col"]) * t, int(p["row"]) * t)
		for q in 4:
			var o := Vector2((q % 2) * t / 2.0, (q / 2) * t / 2.0)
			var fall := Vector2((q % 2 - 0.5) * 30.0 * age, 160.0 * age * age)
			draw_rect(Rect2(base + o + fall, Vector2(t / 2.0 - 2, t / 2.0 - 2)), Color(Kit.C_BRITTLE, 1.0 - age))
	_draw_fx()
	if ghost != null and not ghost.is_over():
		Kit.draw_tako(self, Vector2(ghost.x, ghost.y), 1.0, 1.0, Color(1, 1, 1, 0.35))
	_draw_tako()


# 塔の奥の石積み(v0.4.0): 縦に繰り返す絵を、塔の半分の速さで流して薄く重ねる(奥行き)。絵が無ければ描かない
const DEEP_ALPHA := 0.18
const DEEP_PARALLAX := 0.5


func _draw_deep(top: float) -> void:
	var tex := Kit.art("deep")
	if tex == null:
		return
	var h := float(B.VIEW_H)
	var o := fposmod(-top * DEEP_PARALLAX, h)
	for k in 2:
		draw_texture_rect(tex, Rect2(0, top + o - h + k * h, B.VIEW_W, h), false, Color(1, 1, 1, DEEP_ALPHA))


# 立体のマスが奥の壁へ落とす影(v0.4.0)。マスより先に描くので、隣のマスの上には出ない。絵が無ければ描かない
func _draw_shadows(grid: RefCounted, r0: int, r1: int, t: float) -> void:
	if Kit.art("wall") == null:
		return
	for row in range(r0, r1 + 1):
		for col in grid.cols:
			var k: int = grid.kind(col, row)
			if k == Grid.EMPTY:
				continue
			var rect := Rect2(Vector2(col * t, row * t) + Kit.SHADOW_OFF, Vector2(t, t))
			match k:
				Grid.WALL:
					Kit.draw_block(self, rect, open_sides(grid, col, row), Kit.SHADOW)
				Grid.SPIKE:
					draw_texture_rect(Kit.art("spike"), rect, false, Kit.SHADOW)
				Grid.SLICK:
					draw_texture_rect(Kit.art("slick"), rect, false, Kit.SHADOW)
				Grid.BRITTLE:
					draw_texture_rect(Kit.art("brittle"), rect.grow(-3), false, Kit.SHADOW)


# 壁のマスの外に出た辺(Kit.draw_block の open: 1 上・2 下・4 左・8 右)。隣が壁でない辺だけ縁を引く。塔の外の列は閉じた扱い(v0.3.1)。
static func open_sides(grid: RefCounted, col: int, row: int) -> int:
	return (1 if grid.kind(col, row - 1) != Grid.WALL else 0) | (2 if grid.kind(col, row + 1) != Grid.WALL else 0) \
		| (4 if col > 0 and grid.kind(col - 1, row) != Grid.WALL else 0) | (8 if col < grid.cols - 1 and grid.kind(col + 1, row) != Grid.WALL else 0)


# 海の空気(画面の座標で描き、top で塔の座標へ直す): 上ほど水の青緑が差し、光の筋 3 本、泡 9 個。
# どれも薄く、マスより先に描くので、トゲ・もろい壁・タコ・届く輪の手前には出ない。
func _draw_water(top: float) -> void:
	var w := float(B.VIEW_W)
	var h := float(B.VIEW_H)
	for i in 6:
		draw_rect(Rect2(0, top + h * 0.1 * i, w, h * 0.1), Color(Kit.C_AQUA, 0.035 * (1.0 - i / 6.0)))
	var sec := now_ms / 1000.0
	Kit.draw_rays(self, Rect2(0, top, w, h), sec, still, 0.025)
	var span := h + 80.0
	var speed := 0.5 if still else 1.0
	for b: Array in _bubbles:
		var y: float = top + h + 40.0 - fmod(sec * speed * float(b[1]) + float(b[3]) * span, span)
		var x: float = w * (0.12 + 0.76 * float(b[0])) + (0.0 if still else sin(sec * 0.9 + float(b[3]) * 6.0) * 10.0)
		Kit.draw_bubble(self, Vector2(x, y), b[2], 0.4)


func _draw_brittle(c: Vector2, s: float, cracks: int) -> void:
	var rect := Rect2(c - Vector2(s, s) / 2.0, Vector2(s, s))
	var sand := Kit.art("brittle")
	if sand != null:
		draw_texture_rect(sand, rect, false)
	else:
		draw_rect(rect, Color(Kit.C_BRITTLE, 0.35))
	_dotted(rect, Kit.C_BRITTLE)
	var lines := [[Vector2(-0.3, -0.35), Vector2(0.05, 0.0), Vector2(-0.1, 0.35)], [Vector2(0.05, 0.0), Vector2(0.35, 0.15)],
		[Vector2(0.05, 0.0), Vector2(0.25, -0.35)], [Vector2(-0.1, 0.35), Vector2(-0.35, 0.2)]]
	for i in mini(cracks, lines.size()):
		var pts := PackedVector2Array()
		for v: Vector2 in lines[i]:
			pts.append(c + v * s)
		draw_polyline(pts, Kit.C_BRITTLE, 1.5)


# 点線の縁(もろい壁と、崩れた跡)
func _dotted(rect: Rect2, color: Color) -> void:
	var corners := [rect.position, Vector2(rect.end.x, rect.position.y), rect.end, Vector2(rect.position.x, rect.end.y)]
	for i in 4:
		var a: Vector2 = corners[i]
		var b: Vector2 = corners[(i + 1) % 4]
		for d in 5:
			draw_line(a.lerp(b, d / 5.0), a.lerp(b, (d + 0.55) / 5.0), color, 2.0)


func _draw_fx() -> void:
	for r: Dictionary in _rings:
		var age := (now_ms - int(r["at"])) / 200.0
		if age < 1.0:
			draw_arc(r["p"], 16.0 + float(r["grow"]) * age, 0, TAU, 32, Color(Kit.C_SUCKER, 1.0 - age), 3.0, true)
	# ミス・ゴール: 体の周りに 8 本の線が散る(色の変化は線だけで、画面全体の色は変えない)
	for b: Dictionary in _bursts:
		var age := (now_ms - int(b["at"])) / float(b["ms"])
		if age >= 1.0:
			continue
		var c: Color = b["color"]
		# 張り付いた輪(最大 44〜68 px)を超えない大きさにする(一番はっきり返すのは張り付いた瞬間。画面設計書 §9)
		for k in 8:
			var d := Vector2.from_angle(TAU * k / 8.0 + 0.2)
			draw_line(b["p"] + d * (18.0 + 24.0 * age), b["p"] + d * (26.0 + 34.0 * age), Color(c, 1.0 - age), 3.0, true)
		draw_arc(b["p"], 18.0 + 40.0 * age, 0, TAU, 40, Color(c, 0.6 * (1.0 - age)), 2.0, true)
	_bursts = _bursts.filter(func(b: Dictionary) -> bool: return now_ms - int(b["at"]) < int(b["ms"]))
	for m: Dictionary in _misses:
		var age := (now_ms - int(m["at"])) / 200.0
		if age >= 1.0:
			continue
		var reach := 1.0 - absf(age * 2.0 - 1.0)  # 伸びて戻る
		var from: Vector2 = m["from"]
		var to: Vector2 = m["to"]
		draw_line(from, from.lerp(to, reach), Color(Kit.C_TAKO, 0.8), 4.0, true)
		if m["kind"] == "slick":
			for a: Vector2 in [Vector2(8, -6), Vector2(-7, -8), Vector2(2, 9)]:
				draw_line(to, to + a, Color(1, 1, 1, 1.0 - age), 2.0)
		elif m["kind"] == "spike":
			draw_line(to + Vector2(-7, -7), to + Vector2(7, 7), Color(Kit.C_SPIKE, 1.0 - age), 3.0)
			draw_line(to + Vector2(-7, 7), to + Vector2(7, -7), Color(Kit.C_SPIKE, 1.0 - age), 3.0)
	_rings = _rings.filter(func(r: Dictionary) -> bool: return now_ms - int(r["at"]) < 200)
	_misses = _misses.filter(func(m: Dictionary) -> bool: return now_ms - int(m["at"]) < 200)
	_pieces = _pieces.filter(func(p: Dictionary) -> bool: return now_ms - int(p["at"]) < 300)


func _draw_tako() -> void:
	var p := Vector2(climb.x, climb.y)
	var st: int = climb.state
	# 届く範囲の円(空振りの後 0.3 秒は点線)。PC の画面で縮んでも見えるよう 2 px(磨きで 1 px から変えた)
	var circle := Color(1, 1, 1, 0.15)
	if st != Climb.RESPAWN:
		if now_ms - _miss_circle_at < 300:
			for k in 48:
				if k % 2 == 0:
					draw_arc(p, B.ARM_REACH, TAU * k / 48.0, TAU * (k + 1) / 48.0, 4, circle, 2.0)
		else:
			draw_arc(p, B.ARM_REACH, 0, TAU, 96, circle, 2.0)
	var legs := Vector2(0, 1)
	var wiggle := 1.5 * sin(now_ms * 0.004)
	# 腕(飛ぶ間)。体の後ろに短い流れの線 3 本
	if st == Climb.FLY:
		var dest := Vector2(climb.dest_x, climb.dest_y)
		var grow := clampf((now_ms - _arm_at) / 60.0, 0.0, 1.0)
		var tip := p.lerp(dest, grow)
		var fwd := (dest - p).normalized() if dest.distance_to(p) > 0.5 else Vector2(0, -1)
		var side := Vector2(-fwd.y, fwd.x)
		for k in 3:
			var o := side * (k - 1) * 9.0 - fwd * (22.0 + 6.0 * absf(k - 1))
			draw_line(p + o, p + o - fwd * 16.0, Color(Kit.C_TAKO, 0.35), 2.0, true)
		draw_line(p, tip, Kit.C_TAKO, 6.0, true)
		for k in 3:
			draw_circle(p.lerp(tip, (k + 1) / 4.0), 2.5, Kit.C_SUCKER)
		legs = -fwd
		wiggle = 0.0
	# 張り付いている間: 足を壁へ向け、壁に触れた所に吸盤の線
	var pad := PackedVector2Array()
	if st == Climb.STICK:
		var rect := Rect2(climb.tile_col * B.TILE, climb.tile_row * B.TILE, B.TILE, B.TILE)
		var touch := Vector2(clampf(p.x, rect.position.x, rect.end.x), clampf(p.y, rect.position.y, rect.end.y))
		if touch.distance_to(p) > 0.5:
			legs = (touch - p).normalized()
			var along := Vector2(-legs.y, legs.x)
			pad = PackedVector2Array([touch - along * 7.0, touch + along * 7.0])
	elif st == Climb.FALL:
		wiggle = 4.0 * sin(now_ms * 0.03)  # 落ちる間は足をばたつかせる
	_last_p = p
	var blink := st != Climb.FLY and now_ms % 3300 < 110
	var sx := 1.0
	var sy := 1.0
	var age := (now_ms - _squash_at) / 100.0
	if age < 1.0:
		var amount := 0.2 * (1.0 - age)
		if absf(_squash_axis.y) >= absf(_squash_axis.x):
			sy -= amount
			sx += amount
		else:
			sx -= amount
			sy += amount
	if st == Climb.FALL:
		sy *= 1.15
		sx *= 0.92
	var alpha := 1.0
	if st == Climb.RESPAWN:
		alpha = 0.2 + 0.8 * (1.0 - climb.respawn_left / float(B.RESPAWN_TICKS))
	Kit.draw_tako(self, p, sx, sy, Color(Kit.C_TAKO, alpha), _look, legs, wiggle, blink)
	if not pad.is_empty():
		draw_line(pad[0], pad[1], Kit.C_SUCKER, 4.0, true)  # 壁に触れた所の吸盤
