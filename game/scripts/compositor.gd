## Background compositor: base and light-group layers summed in linear light, each group scaled
## by its source's flicker curve, with the frame's depth written for occlusion.
##
## scene.json -> layers: base, groups [{id, image, curve, seed, anchor}], view_transform, look.
## scene.json -> depth, masks (puddle, wet).
extends Node3D

const SceneData := preload("res://scripts/scene_data.gd")
const Curves := preload("res://scripts/curves.gd")
const MAX_GROUPS := 16

var groups: Array = []            # [{id, curve, seed, anchor: Vector3}]
var levels := {}                  # id -> curve level at the current time
var intensities := {}             # id -> layer intensity (level^1.3)
var depth_img: Image
var mat: ShaderMaterial
var frozen := false               # every group at intensity 1 (tonemap check)


func setup(data: SceneData) -> void:
	var layers: Dictionary = data.scene.layers
	var fs := data.frame_size()
	mat = ShaderMaterial.new()
	mat.shader = load("res://shaders/background.gdshader")

	var t0 := Time.get_ticks_msec()
	var base := _hdr(layers.base, fs)
	mat.set_shader_parameter("base_tex", ImageTexture.create_from_image(base))
	var imgs: Array[Image] = []
	for g in layers.get("groups", []):
		if imgs.size() == MAX_GROUPS:
			push_error("more than %d light groups; the rest are ignored" % MAX_GROUPS)
			break
		var img := _hdr(g.image, fs)
		if img == null:
			continue
		imgs.append(img)
		groups.append({id = g.id, curve = g.get("curve", "fire"), seed = int(g.get("seed", Curves.seed_of(g.id))),
			anchor = SceneData.v3(g.anchor) if g.get("anchor") else Vector3.INF})
	if imgs.is_empty():
		imgs.append(Image.create(8, 8, true, Image.FORMAT_RGBAH))  # the array needs one layer
	var arr := Texture2DArray.new()
	arr.create_from_images(imgs)
	mat.set_shader_parameter("groups_tex", arr)
	mat.set_shader_parameter("group_count", groups.size())
	print("layers: base + %d groups loaded in %d ms" % [groups.size(), Time.get_ticks_msec() - t0])

	var dm: Dictionary = data.scene.depth
	depth_img = SceneData.f32_image(dm.file, int(dm.width), int(dm.height))
	if depth_img.get_size() != fs:
		push_error("depth %s differs from the frame %s" % [depth_img.get_size(), fs])
	mat.set_shader_parameter("depth_m", ImageTexture.create_from_image(depth_img))
	var masks: Dictionary = data.scene.get("masks", {})
	for key in ["puddle", "wet"]:
		var img := SceneData.image(masks.get(key, ""))
		if img == null:
			img = Image.create(4, 4, false, Image.FORMAT_L8)
			img.fill(Color(0.5, 0.5, 0.5) if key == "wet" else Color.BLACK)
		mat.set_shader_parameter(key + "_tex", ImageTexture.create_from_image(img))

	var quad := QuadMesh.new()
	quad.size = Vector2(2, 2)
	var mi := MeshInstance3D.new()
	mi.name = "Background"
	mi.mesh = quad
	mi.material_override = mat
	mi.extra_cull_margin = 16384.0
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	update(0.0)


## Half-float RGBA image with mipmaps; rescaled with a warning if it does not match the frame.
func _hdr(path: String, fs: Vector2i) -> Image:
	var img := SceneData.image(path)
	if img == null:
		return null
	if img.get_format() != Image.FORMAT_RGBAH:
		img.convert(Image.FORMAT_RGBAH)
	if img.get_size() != fs:
		push_warning("%s is %s, the frame is %s" % [path, img.get_size(), fs])
		img.resize(fs.x, fs.y, Image.INTERPOLATE_BILINEAR)
	img.generate_mipmaps()
	return img


func update(t: float) -> void:
	var arr := PackedFloat32Array()
	arr.resize(MAX_GROUPS)
	for i in groups.size():
		var g: Dictionary = groups[i]
		var lv := 1.0 if frozen else Curves.level(g.curve, t, g.seed)
		levels[g.id] = lv
		intensities[g.id] = pow(lv, 1.3)
		arr[i] = intensities[g.id]
	mat.set_shader_parameter("intensity", arr)
	mat.set_shader_parameter("time", t)


## Mip level that matches the frame to the viewport's real pixel size.
func set_view_width(px: int, frame_w: int) -> void:
	mat.set_shader_parameter("lod", maxf(0.0, log(float(frame_w) / px) / log(2.0)))


func set_rain(on: bool) -> void:
	mat.set_shader_parameter("rain", 1.0 if on else 0.0)


func intensity(id) -> float:
	return intensities.get(id, 1.0) if id != null else 1.0


func level(id) -> float:
	return levels.get(id, 1.0) if id != null else 1.0


## The group whose anchor is nearest to p, within max_m; null if none.
func nearest_group(p: Vector3, max_m := 3.0):
	var best = null
	var best_d := max_m
	for g in groups:
		var d: float = p.distance_to(g.anchor) if g.anchor != Vector3.INF else INF
		if d < best_d:
			best = g
			best_d = d
	return best


## Depth of the frame at a frame pixel, in metres along the camera axis.
func depth_at(px: Vector2) -> float:
	var x := clampi(int(px.x), 0, depth_img.get_width() - 1)
	var y := clampi(int(px.y), 0, depth_img.get_height() - 1)
	return depth_img.get_pixel(x, y).r
