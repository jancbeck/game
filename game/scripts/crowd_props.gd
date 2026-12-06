## Low-poly things the people of a crowd carry or work with: sacks, baskets, crates, an amphora, a yoke
## with buckets, a bundle of firewood, a broom, an axe and its block, a rope, a cloth, a jug.
##
## The meshes follow the figure GLB's contract (player.gd, figure.gdshader): COLOR is the sRGB albedo and
## UV2 = (occlusion, kind), kind 0 wool (matte), 0.35 leather (a little sheen), 0.7 linen. Each figure
## draws its props with one material of its own made by FigureLook.material() from a StandardMaterial3D
## named "cloth", so the props are lit and styled exactly like the figure's clothes. Sizes are metres of
## the model at scale 1; the figure's scale applies on top. A part's own axis is +Y; crowd_pose.gd places
## the parts every frame.
extends RefCounted

const WOOL := 0.0
const LEATHER := 0.35
const LINEN := 0.7

const LINEN_SACK := Color(0.66, 0.58, 0.45)
const WOOD := Color(0.44, 0.31, 0.19)
const WOOD_DARK := Color(0.30, 0.21, 0.14)
const WICKER := Color(0.47, 0.34, 0.19)
const TERRACOTTA := Color(0.5, 0.28, 0.17)
const STRAW := Color(0.76, 0.65, 0.38)
const ROPE := Color(0.56, 0.48, 0.34)
const IRON := Color(0.30, 0.30, 0.32)
const APPLE := Color(0.62, 0.17, 0.11)
const CABBAGE := Color(0.3, 0.42, 0.17)
const BREAD := Color(0.6, 0.38, 0.18)
const CLOTH := Color(0.80, 0.76, 0.68)
const FISH := Color(0.62, 0.64, 0.66)

## The parts each kind of work needs, by name.
const PARTS := {
	"sack": ["sack"],
	"basket_head": ["basket_head"],
	"crate": ["crate"],
	"amphora": ["amphora"],
	"yoke": ["yoke", "bucket_l", "bucket_r", "rope_l", "rope_r"],
	"bundle": ["bundle"],
	"bucket": ["bucket"],
	"basket_hip": ["basket_hip"],
	"fish": ["fish"],
	"sweep": ["broom"],
	"haul": ["rope"],
	"goods": ["item"],
	"wash": ["cloth"],
	"mend": ["shuttle"],
	"chop": ["axe", "block", "log"],
	"kneel": ["crate_ground"],
	"load": ["sack"],
	"inspect": ["jug"],
}

static var _meshes := {}


## A MeshInstance3D per part of `kind`, by part name, under `parent`, drawn with `mat`.
static func make(kind: String, parent: Node3D, mat: Material) -> Dictionary:
	var out := {}
	for part in PARTS.get(kind, []):
		var mi := MeshInstance3D.new()
		mi.name = part
		mi.mesh = mesh(part)
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(mi)
		out[part] = mi
	return out


static func mesh(part: String) -> ArrayMesh:
	if not _meshes.has(part):
		var b := Builder.new()
		_build(part, b)
		_meshes[part] = b.commit()
	return _meshes[part]


static func _build(part: String, b: Builder) -> void:
	match part:
		"sack":            # lies along +Y (front to back on a shoulder), slack at both ends
			b.lathe([[0.0, -0.28], [0.08, -0.27], [0.13, -0.2], [0.14, 0.0], [0.13, 0.19], [0.07, 0.27], [0.02, 0.31], [0.0, 0.31]], 9, LINEN_SACK, LINEN, Vector3(1.0, 1.0, 0.8))
		"basket_head":     # a flat round basket with bread
			b.lathe([[0.0, 0.0], [0.17, 0.0], [0.24, 0.12], [0.23, 0.13], [0.0, 0.13]], 10, WICKER, WOOL)
			for k in 5:
				var a := TAU * k / 5.0
				b.blob(Vector3(cos(a) * 0.1, 0.15, sin(a) * 0.1), Vector3(0.08, 0.05, 0.06), BREAD, WOOL)
			b.blob(Vector3(0.0, 0.17, 0.0), Vector3(0.09, 0.06, 0.07), BREAD, WOOL)
		"basket_hip":      # a deep basket with apples and cabbages
			b.lathe([[0.0, -0.1], [0.11, -0.1], [0.15, 0.08], [0.14, 0.09], [0.0, 0.09]], 10, WICKER, WOOL)
			b.blob(Vector3(0.06, 0.13, 0.03), Vector3(0.07, 0.06, 0.07), CABBAGE, WOOL)
			b.blob(Vector3(-0.07, 0.12, 0.04), Vector3(0.045, 0.045, 0.045), APPLE, LEATHER)
			b.blob(Vector3(-0.02, 0.13, -0.08), Vector3(0.045, 0.045, 0.045), APPLE, LEATHER)
		"crate":           # an open crate with cabbages
			b.box(Vector3(0.0, 0.0, 0.0), Vector3(0.38, 0.24, 0.3), WOOD, WOOL)
			b.box(Vector3(0.0, 0.0, 0.0), Vector3(0.4, 0.04, 0.32), WOOD_DARK, WOOL)
			b.blob(Vector3(-0.09, 0.14, 0.0), Vector3(0.08, 0.06, 0.08), CABBAGE, WOOL)
			b.blob(Vector3(0.09, 0.14, 0.02), Vector3(0.08, 0.06, 0.08), CABBAGE, WOOL)
		"crate_ground":    # a crate standing on the floor, its foot at y = 0
			b.box(Vector3(0.0, 0.2, 0.0), Vector3(0.5, 0.4, 0.4), WOOD, WOOL)
			b.box(Vector3(0.0, 0.38, 0.0), Vector3(0.52, 0.04, 0.42), WOOD_DARK, WOOL)
			b.blob(Vector3(-0.1, 0.42, 0.0), Vector3(0.09, 0.05, 0.09), CABBAGE, WOOL)
			b.blob(Vector3(0.12, 0.41, 0.05), Vector3(0.08, 0.05, 0.08), CABBAGE, WOOL)
		"amphora":         # its axis +Y, the mouth up
			b.lathe([[0.0, -0.3], [0.03, -0.3], [0.09, -0.18], [0.13, 0.0], [0.12, 0.12], [0.06, 0.2], [0.045, 0.27], [0.06, 0.3], [0.0, 0.3]], 10, TERRACOTTA, WOOL)
		"jug":
			b.lathe([[0.0, -0.1], [0.06, -0.1], [0.08, -0.02], [0.06, 0.06], [0.035, 0.1], [0.045, 0.12], [0.0, 0.12]], 9, TERRACOTTA, WOOL)
		"yoke":            # a shoulder pole across +Y
			b.lathe([[0.0, -0.44], [0.025, -0.44], [0.03, 0.0], [0.025, 0.44], [0.0, 0.44]], 6, WOOD, LEATHER)
		"bucket_l", "bucket", "bucket_r":   # its rim at y = 0, hanging down
			b.lathe([[0.0, -0.24], [0.1, -0.24], [0.12, 0.0], [0.11, 0.0], [0.0, -0.03]], 10, WOOD, WOOL)
			b.box(Vector3(0.0, -0.06, 0.0), Vector3(0.25, 0.025, 0.25), IRON, LEATHER)
		"rope_l", "rope_r", "rope":       # a unit of rope along +Y from y = 0; scaled to its length
			b.lathe([[0.0, 0.0], [0.012, 0.0], [0.012, 1.0], [0.0, 1.0]], 5, ROPE, WOOL)
		"bundle":          # firewood across the back: sticks along +Y
			for k in 7:
				var a := TAU * k / 7.0
				var o := Vector3(cos(a) * 0.07, 0.0, sin(a) * 0.06) + Vector3(0.0, 0.03 * sin(k * 2.3), 0.0)
				b.lathe([[0.0, -0.32], [0.03, -0.32], [0.03, 0.32], [0.0, 0.32]], 5, WOOD if k % 2 == 0 else WOOD_DARK, WOOL, Vector3.ONE, o)
			b.box(Vector3(0.0, 0.12, 0.0), Vector3(0.2, 0.03, 0.18), ROPE, WOOL)
			b.box(Vector3(0.0, -0.12, 0.0), Vector3(0.2, 0.03, 0.18), ROPE, WOOL)
		"broom":           # the handle's end at y = 0, the brush at y = 1.3
			b.lathe([[0.0, 0.0], [0.018, 0.0], [0.018, 1.12], [0.0, 1.12]], 5, WOOD, WOOL)
			b.lathe([[0.0, 1.05], [0.05, 1.08], [0.1, 1.3], [0.0, 1.32]], 7, STRAW, WOOL, Vector3(1.0, 1.0, 0.55))
		"axe":             # the handle's end at y = 0, the head at y = 0.68
			b.lathe([[0.0, 0.0], [0.02, 0.0], [0.016, 0.72], [0.0, 0.72]], 5, WOOD, LEATHER)
			b.box(Vector3(0.0, 0.67, 0.06), Vector3(0.03, 0.07, 0.15), IRON, LEATHER)
		"block":           # a chopping block, its foot at y = 0
			b.lathe([[0.0, 0.0], [0.2, 0.0], [0.19, 0.3], [0.0, 0.3]], 9, WOOD, WOOL)
		"log":             # a log split on the block, standing on it
			b.lathe([[0.0, 0.0], [0.08, 0.0], [0.08, 0.22], [0.0, 0.22]], 7, WOOD_DARK, WOOL)
		"cloth":           # a wet cloth wrung between the hands, along +Y
			b.lathe([[0.0, -0.18], [0.03, -0.16], [0.035, 0.0], [0.03, 0.16], [0.0, 0.18]], 6, CLOTH, LINEN, Vector3(1.0, 1.0, 0.6))
		"item":            # a fish from the stall's table
			b.blob(Vector3.ZERO, Vector3(0.04, 0.13, 0.025), FISH, LEATHER)
		"shuttle":         # a netting needle with twine
			b.box(Vector3.ZERO, Vector3(0.025, 0.14, 0.012), WOOD, WOOL)
		"fish":            # a string of fish on a pole over the shoulder, along +Y
			b.lathe([[0.0, -0.4], [0.018, -0.4], [0.018, 0.4], [0.0, 0.4]], 5, WOOD, WOOL)
			for k in 4:
				b.blob(Vector3(0.0, -0.3 + k * 0.08, -0.12), Vector3(0.035, 0.03, 0.1), FISH, LEATHER)
		_:
			push_warning("crowd_props: no mesh for %s" % part)


## Collects triangles with the figure's vertex layout.
class Builder:
	extends RefCounted
	var st := SurfaceTool.new()

	func _init() -> void:
		st.begin(Mesh.PRIMITIVE_TRIANGLES)

	func commit() -> ArrayMesh:
		st.index()
		return st.commit()

	func _v(p: Vector3, n: Vector3, c: Color, kind: float, occ := 0.0) -> void:
		st.set_color(c)
		st.set_normal(n)
		st.set_uv2(Vector2(occ, kind))
		st.add_vertex(p)

	## A surface of revolution round +Y through `profile` [[radius, y], ...], squashed by `squash`,
	## moved by `offset`.
	func lathe(profile: Array, segments: int, c: Color, kind: float, squash := Vector3.ONE, offset := Vector3.ZERO) -> void:
		for i in range(1, profile.size()):
			var r0 := float(profile[i - 1][0])
			var y0 := float(profile[i - 1][1])
			var r1 := float(profile[i][0])
			var y1 := float(profile[i][1])
			var slope := Vector2(y1 - y0, -(r1 - r0)).normalized()   # outward normal in (r, y)
			var occ := 0.25 if slope.y < -0.5 else 0.0                # faces turned down are in shade
			for k in segments:
				var a0 := TAU * k / segments
				var a1 := TAU * (k + 1) / segments
				var d0 := Vector3(cos(a0), 0.0, sin(a0))
				var d1 := Vector3(cos(a1), 0.0, sin(a1))
				var n0 := (d0 * slope.x + Vector3.UP * slope.y) / squash
				var n1 := (d1 * slope.x + Vector3.UP * slope.y) / squash
				var p00 := (d0 * r0 + Vector3.UP * y0) * squash + offset
				var p01 := (d1 * r0 + Vector3.UP * y0) * squash + offset
				var p10 := (d0 * r1 + Vector3.UP * y1) * squash + offset
				var p11 := (d1 * r1 + Vector3.UP * y1) * squash + offset
				# clockwise seen from outside: Godot's front face
				_v(p00, n0.normalized(), c, kind, occ)
				_v(p11, n1.normalized(), c, kind, occ)
				_v(p10, n0.normalized(), c, kind, occ)
				_v(p00, n0.normalized(), c, kind, occ)
				_v(p01, n1.normalized(), c, kind, occ)
				_v(p11, n1.normalized(), c, kind, occ)

	## A rounded lump: an ellipsoid of radii `r` round `at`.
	func blob(at: Vector3, r: Vector3, c: Color, kind: float) -> void:
		var prof: Array = []
		for k in 6:
			var a := PI * k / 5.0
			prof.append([sin(a), -cos(a)])
		lathe(prof, 8, c, kind, r, at)

	func box(at: Vector3, size: Vector3, c: Color, kind: float) -> void:
		var h := size * 0.5
		var faces := [
			[Vector3.RIGHT, Vector3.UP, Vector3.BACK], [Vector3.LEFT, Vector3.UP, Vector3.FORWARD],
			[Vector3.UP, Vector3.BACK, Vector3.RIGHT], [Vector3.DOWN, Vector3.FORWARD, Vector3.RIGHT],
			[Vector3.BACK, Vector3.UP, Vector3.LEFT], [Vector3.FORWARD, Vector3.UP, Vector3.RIGHT],
		]
		for f in faces:
			var n: Vector3 = f[0]
			var u: Vector3 = f[1]
			var v: Vector3 = f[2]
			var centre := at + n * h
			var du := u * h
			var dv := v * h
			var occ := 0.25 if n.y < -0.5 else 0.0
			var q := [centre - du - dv, centre + du - dv, centre + du + dv, centre - du + dv]
			# wind so that the face looks along n
			if (q[1] - q[0]).cross(q[2] - q[0]).dot(n) > 0.0:
				q.reverse()
			_v(q[0], n, c, kind, occ)
			_v(q[1], n, c, kind, occ)
			_v(q[2], n, c, kind, occ)
			_v(q[0], n, c, kind, occ)
			_v(q[2], n, c, kind, occ)
			_v(q[3], n, c, kind, occ)
