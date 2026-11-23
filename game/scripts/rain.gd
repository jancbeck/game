## Falling rain as real 3D streaks: one mesh of camera-facing quads, each a drop that falls through
## a box over the courtyard on its own loop (all motion in the vertex shader, no simulation).
## The streaks are depth-tested against the frame's depth and the real-time objects, so rain falls
## behind walls and in front of them as it should. Splashes and ripples are in background.gdshader.
extends Node3D

const TOP_M := 15.0      # box height above the courtyard floor; above the towers (11 m)

var mat: ShaderMaterial
var mi: MeshInstance3D


func setup(cam: Camera3D, frame: Vector2i, cfg: Dictionary) -> void:
	var drops := int(cfg.get("drops", 26000))
	var box := _box(cam, frame)
	mat = ShaderMaterial.new()
	mat.shader = load("res://shaders/rain.gdshader")
	mat.set_shader_parameter("box_min", box.position)
	mat.set_shader_parameter("box_size", box.size)
	mat.set_shader_parameter("fall", float(cfg.get("fall_m_s", 8.5)))
	mat.set_shader_parameter("intensity", float(cfg.get("intensity", 1.0)))
	mat.render_priority = 0
	mi = MeshInstance3D.new()
	mi.name = "Rain"
	mi.mesh = _mesh(drops)
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.custom_aabb = AABB(box.position - Vector3.ONE * 20.0, box.size + Vector3.ONE * 40.0)
	add_child(mi)
	print("rain: %d drops in a %.0f x %.0f x %.0f m box" % [drops, box.size.x, box.size.y, box.size.z])


## The part of the world the camera sees between the floor and TOP_M.
func _box(cam: Camera3D, frame: Vector2i) -> AABB:
	var vs := Vector2(cam.get_viewport().size)
	var pts: Array[Vector3] = []
	for c in [Vector2(0, 0), Vector2(1, 0), Vector2(0, 1), Vector2(1, 1)]:
		var o := cam.project_ray_origin(c * vs)
		var d := cam.project_ray_normal(c * vs)
		for h in [-1.0, TOP_M]:
			pts.append(o + d * (h - o.y) / d.y)
	var box := AABB(pts[0], Vector3.ZERO)
	for p in pts:
		box = box.expand(p)
	box.position.y = -1.0
	box.size.y = TOP_M + 1.0
	return box


func _mesh(n: int) -> ArrayMesh:
	var verts := PackedVector3Array()
	var uv := PackedVector2Array()
	var uv2 := PackedVector2Array()
	var idx := PackedInt32Array()
	verts.resize(n * 4)
	uv.resize(n * 4)
	uv2.resize(n * 4)
	idx.resize(n * 6)
	var rng := RandomNumberGenerator.new()
	rng.seed = 1931
	var corners := [Vector2(-1, 0), Vector2(1, 0), Vector2(1, 1), Vector2(-1, 1)]
	for i in n:
		var h := Vector2(rng.randf(), rng.randf())
		for k in 4:
			verts[i * 4 + k] = Vector3.ZERO
			uv[i * 4 + k] = corners[k]
			uv2[i * 4 + k] = h
		var b := i * 4
		var j := i * 6
		idx[j] = b; idx[j + 1] = b + 1; idx[j + 2] = b + 2
		idx[j + 3] = b; idx[j + 4] = b + 2; idx[j + 5] = b + 3
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_TEX_UV] = uv
	arrays[Mesh.ARRAY_TEX_UV2] = uv2
	arrays[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return m


func update(t: float, wind: float, compositor) -> void:
	mat.set_shader_parameter("time", t)
	mat.set_shader_parameter("gust", wind)
	var fires := []
	for g in compositor.groups:
		if g.curve == "fire" and g.anchor != Vector3.INF and fires.size() < 4:
			fires.append(Vector4(g.anchor.x, g.anchor.y, g.anchor.z, compositor.intensity(g.id)))
	mat.set_shader_parameter("fires", fires)
	mat.set_shader_parameter("fire_count", fires.size())
