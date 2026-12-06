## One person of a crowd: the skinned figure of assets/characters/<model>.glb with what a person in a
## crowd needs and no more. One AnimationPlayer plays idle or walk (player.gd runs idle, talk and walk
## through a blend tree), the figure shader gets its own material (lights.gd feeds each figure's
## bounce and fill), the body casts no real shadow and the floor shadow is a small quad.
##
## lights.gd drives every node of the group "figures" through global_position, set_shadow_lamps() and
## set_bounce(); this node answers the same calls and is in the group only while it is shown.
##
## set_work() gives the person something to carry or a task (crowd_pose.gd, a SkeletonModifier3D on the
## skeleton that lays arm poses, a bend and the props over the clip). The props are drawn with the
## figure shader like the clothes (crowd_props.gd) and get the same bounce and fill.
extends Node3D

const SceneData := preload("res://scripts/scene_data.gd")
const FigureLook := preload("res://scripts/figure_look.gd")
const CrowdPose := preload("res://scripts/crowd_pose.gd")
const CHARACTER_DIR := "assets/characters/"
const BLEND_S := 0.25            # seconds to cross-fade between idle and walk
const SHADOW_PAD_M := 0.35       # the shadow quad reaches this far past the body's stripe (its soft edge)
const POOL_PAD_M := 0.6          # and at least this far round the feet (the pool)
const SHADOW_REACH_M := 2.5      # a shadow is cut off this far from the feet (times the figure's size)

## model -> {doc, state, meta}: a file is parsed once for everyone who wears it.
static var _models := {}

var anim: AnimationPlayer
var shadow_mat: ShaderMaterial
var _shadow: MeshInstance3D
var body_height := 1.8
var body_radius := 0.2
var size := 1.0
var shown := false
var still := false               # neither walks nor turns: lights.gd refreshes its light only every few frames

var _skins: Array[ShaderMaterial] = []
var _walk_period := 0.9
var _pass_phase := 0.3
var _fit_mesh: MeshInstance3D
var _fit_keys: Array[int] = []       # blend shape indices of the walk's hem fit, one per phase step
var _fit_on := PackedInt32Array()    # the indices that carry a weight now
var _walking := false
var _w_walk := 0.0
var _pose: CrowdPose
var _prop_mat: ShaderMaterial

static var _prop_src: StandardMaterial3D


## Builds the figure. Returns false when the model has no walk and idle clips.
func setup(model: String, tint: Color, figure_size: float) -> bool:
	size = figure_size
	scale = Vector3.ONE * size
	var entry := _model(model)
	if entry.is_empty():
		return false
	var meta: Dictionary = entry.meta
	body_height = float(meta.get("height_m", body_height))
	body_radius = float(meta.get("radius_m", 0.15)) * 1.1
	var walk: Dictionary = meta.get("animations", {}).get("walk", {})
	_walk_period = float(walk.get("period_s", _walk_period))
	_pass_phase = float(walk.get("pass_phase_s", _pass_phase))
	var root: Node3D = entry.doc.generate_scene(entry.state)
	anim = root.find_child("AnimationPlayer", true, false)
	if anim == null or not anim.has_animation("walk") or not anim.has_animation("idle"):
		root.free()
		return false
	for n in anim.get_animation_list():
		anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	var visual := Node3D.new()
	visual.rotation.y = PI          # the model faces +Z, the figure -Z
	add_child(visual)
	visual.add_child(root)
	_style(root, tint)
	_find_fit(root, meta.get("fit", {}).get("walk", {}))
	var skeletons := root.find_children("*", "Skeleton3D", true, false)
	if not skeletons.is_empty():
		var sk: Skeleton3D = skeletons[0]
		_pose = CrowdPose.new()
		_pose.name = "Work"
		sk.add_child(_pose)
	_build_shadow()
	anim.play("idle")
	set_shown(false)
	return true


static func _model(model: String) -> Dictionary:
	if _models.has(model):
		return _models[model]
	var path := SceneData.abs_path(CHARACTER_DIR + model + ".glb")
	var entry := {}
	if FileAccess.file_exists(path):
		var doc := GLTFDocument.new()
		var state := GLTFState.new()
		if doc.append_from_file(path, state) == OK:
			var meta_path := SceneData.res(CHARACTER_DIR + model + ".json")
			var meta = JSON.parse_string(FileAccess.get_file_as_string(meta_path)) if FileAccess.file_exists(meta_path) else {}
			entry = {doc = doc, state = state, meta = meta}
	_models[model] = entry
	return entry


func _style(node: Node, tint: Color) -> void:
	if node is MeshInstance3D:
		var mi: MeshInstance3D = node
		for s in mi.mesh.get_surface_count():
			var src: Material = mi.mesh.surface_get_material(s)
			if src is StandardMaterial3D:
				var mat := FigureLook.material(src, tint)
				_skins.append(mat)
				mi.set_surface_override_material(s, mat)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for c in node.get_children():
		_style(c, tint)


## The mesh that carries the hem-fit shape keys of the walk (characters/posefit.py).
func _find_fit(node: Node, fit: Dictionary) -> void:
	if node is MeshInstance3D and _fit_mesh == null and fit.has("keys"):
		var mi: MeshInstance3D = node
		if mi.mesh != null and mi.mesh.get_blend_shape_count() > 0:
			_fit_mesh = mi
			var index := {}
			for i in mi.mesh.get_blend_shape_count():
				index[String(mi.mesh.get_blend_shape_name(i))] = i
			for k in fit["keys"]:
				if index.has(k):
					_fit_keys.append(index[k])
			return
	for c in node.get_children():
		_find_fit(c, fit)


## A quad on the floor that marks where figure_shadow.gdshader multiplies the frame: the lamps' shadows of
## the body on the surfaces the picture shows, and a pool under the feet. set_shadow_lamps() fits it to
## where those fall, so it covers few pixels.
func _build_shadow() -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	quad.orientation = PlaneMesh.FACE_Y
	_shadow = MeshInstance3D.new()
	_shadow.name = "FloorShadow"
	_shadow.mesh = quad
	_shadow.top_level = true
	shadow_mat = ShaderMaterial.new()
	shadow_mat.shader = load("res://shaders/figure_shadow.gdshader")
	shadow_mat.set_shader_parameter("shade", Vector3(FigureLook.shade.r, FigureLook.shade.g, FigureLook.shade.b))
	_shadow.material_override = shadow_mat
	_shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_shadow)


## What the person carries or does (crowd_pose.gd CARRIES and TASKS; "" for nothing). Returns false
## when the kind is unknown or the model has no skeleton.
func set_work(kind: String, person_seed: float) -> bool:
	if _pose == null:
		return kind == ""
	if _prop_mat == null:
		if _prop_src == null:
			_prop_src = StandardMaterial3D.new()
			_prop_src.resource_name = "cloth"
		_prop_mat = FigureLook.material(_prop_src)
		_skins.append(_prop_mat)
	return _pose.setup(kind, _prop_mat, person_seed)


func work() -> String:
	return _pose.kind if _pose != null else ""


## A figure that is out of the picture is hidden and neither animated nor lit. Its floor shadow shows
## again once lights.gd has given it lamps.
func set_shown(on: bool) -> void:
	if on == shown:
		return
	shown = on
	visible = on
	_shadow.visible = false
	set_process(on)
	anim.active = on
	if _pose != null:
		_pose.active = on
	if on:
		add_to_group("figures")
	else:
		remove_from_group("figures")


## Walking plays the walk clip at `ratio` of the speed it is baked for (the player's SPEED), standing the idle.
func set_motion(moving: bool, ratio: float) -> void:
	if moving != _walking:
		_walking = moving
		if moving:
			anim.play("walk", BLEND_S)
			anim.seek(_pass_phase)      # the legs pass: close to standing
		else:
			anim.play("idle", BLEND_S)
	anim.speed_scale = clampf(ratio, 0.3, 1.2) if moving else 1.0
	if _pose != null:
		_pose.walking = moving


## Starts the idle clip somewhere in its loop, so people standing together do not breathe in step.
func randomise_idle(t: float) -> void:
	anim.seek(t * anim.get_animation("idle").length)


func _process(delta: float) -> void:
	if _pose != null and _walking:
		_pose.walk_phase = fposmod(anim.current_animation_position, _walk_period) / _walk_period
	if _fit_mesh == null:
		return
	_w_walk = move_toward(_w_walk, 1.0 if _walking else 0.0, delta / BLEND_S)
	for i in _fit_on:
		_fit_mesh.set_blend_shape_value(i, 0.0)
	_fit_on.clear()
	if _w_walk <= 0.001:
		return
	var n := _fit_keys.size()
	var phase := fposmod(anim.current_animation_position, _walk_period) / _walk_period * n
	var i0 := int(floorf(phase)) % n
	var f := phase - floorf(phase)
	var a := _fit_keys[i0]
	var b := _fit_keys[(i0 + 1) % n]
	_fit_mesh.set_blend_shape_value(a, (1.0 - f) * _w_walk)
	_fit_mesh.set_blend_shape_value(b, f * _w_walk)
	_fit_on.append(a)
	_fit_on.append(b)


## lights.gd: the light the floor under the figure throws up at it, and the room's indirect light.
func set_bounce(c: Color, fill: Color) -> void:
	for m in _skins:
		m.set_shader_parameter("bounce", Vector3(c.r, c.g, c.b))
		m.set_shader_parameter("fill", Vector3(fill.r, fill.g, fill.b))


## lights.gd: the lamps (xyz, weight) whose light this figure blocks, for the floor shadow.
func set_shadow_lamps(a: Vector4, b: Vector4, c: Vector4) -> void:
	var foot := global_position
	var h := body_height * size
	var r := body_radius * size
	var reach := SHADOW_REACH_M * size
	FigureLook.fit_shadow(shadow_mat)
	shadow_mat.set_shader_parameter("reach", reach)
	shadow_mat.set_shader_parameter("foot", foot)
	shadow_mat.set_shader_parameter("pool_yaw", rotation.y)
	shadow_mat.set_shader_parameter("body_height", h)
	shadow_mat.set_shader_parameter("body_radius", r)
	shadow_mat.set_shader_parameter("lamp_a", a)
	shadow_mat.set_shader_parameter("lamp_b", b)
	shadow_mat.set_shader_parameter("lamp_c", c)
	# the quad: the feet and the head's shadow from each lamp, with room for the soft edge and the pool
	var f := Vector2(foot.x, foot.z)
	var ta := f + (_head_shadow(a, foot, h) - f).limit_length(reach)
	var tb := f + (_head_shadow(b, foot, h) - f).limit_length(reach)
	var tc := f + (_head_shadow(c, foot, h) - f).limit_length(reach)
	var lo := f.min(ta).min(tb).min(tc)
	var hi := f.max(ta).max(tb).max(tc)
	# a shadow that climbs a wall shows further up the screen than on the floor: as far as the body is tall
	var up := Vector2(FigureLook.cam_back.x, FigureLook.cam_back.z) * h
	lo = lo.min(lo + up)
	hi = hi.max(hi + up)
	var pad := maxf(r + SHADOW_PAD_M, POOL_PAD_M)
	var span := hi - lo + Vector2(pad, pad) * 2.0
	var mid := (lo + hi) * 0.5
	_shadow.global_transform = Transform3D(Basis.from_scale(Vector3(span.x, 1.0, span.y)), Vector3(mid.x, foot.y + 0.02, mid.y))
	_shadow.visible = true


## Where the head's shadow from `lamp` lands on the floor, as figure_shadow.gdshader draws it; the feet
## for a lamp that gives no shadow.
static func _head_shadow(lamp: Vector4, foot: Vector3, h: float) -> Vector2:
	var f := Vector2(foot.x, foot.z)
	if lamp.w <= 0.001:
		return f
	var l := Vector2(lamp.x, lamp.z)
	var lh := lamp.y - foot.y
	var k := minf(lh / (lh - h) if lh > h + 0.25 else 3.5, 3.5)
	return l + (f - l) * k
