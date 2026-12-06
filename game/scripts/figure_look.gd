## How the figures are shaded in the place they stand in: the sky rim, how much chroma their cloth keeps,
## where the irradiance of a lamp is compressed, and what the floor shadow is multiplied by. lights.gd
## sets it from scene.json before the figures are made; player.gd reads it when it builds a material.
## The shader is shaders/figure.gdshader, the floor shadow shaders/figure_shadow.gdshader.
##
## A location whose scene.json has layers.figure_style = "painted" gets the painted style: figure.gdshader
## with `painted` on, and shaders/figure_outline.gdshader as the next pass of every surface but the eyes.
## Both read the painting of the hour around the figure; main.gd hands it over with set_plates().
extends RefCounted

## Cool light from the sky on the edges that face up (scaled by rim_strength in the shader).
static var rim_color := Color(0.30, 0.42, 0.75)
static var rim_strength := 0.30
## Share of the albedo's chroma that is kept. The sacks and banners of the set are close to grey wool; a
## brown with the recipe's chroma turns crimson under a 2000 K fire and the Punchy view transform.
static var saturation := 0.70
static var brightness := 1.2
## Energy units: a lamp's irradiance above this is compressed, so a fire close to a figure does not clip.
static var irr_knee := 5.0
## Multiplies the cloth's albedo to take the cast out of the light: under the fires and the blue windows of a
## room, a brown wool has little green to reflect and turns plum.
static var balance := Vector3(1.0, 1.0, 1.0)
## What the frame is multiplied by in the full shadow of a figure (the floor with only the sky on it).
static var shade := Color(0.20, 0.24, 0.38)

## "painted" or "" (the photoreal look), from the location's layers.figure_style.
static var style := ""
## World position -> uv of the location's picture (the plates): u = dot(xyz, u.xyz) + u.w.
static var _plate_u := Vector4.ZERO
static var _plate_v := Vector4.ZERO
## The plates of the hour and their mix; every painted material made since use_location().
static var _plate_a: Texture2D
static var _plate_b: Texture2D
static var _plate_mix := 0.0
static var _ambient := Vector3.ONE
static var _painted: Array[WeakRef] = []
## The picture's depth and camera for the figure shadows (figure_shadow.gdshader), set by use_picture();
## a material takes them in fit_shadow() when their generation changes.
static var _shadow := {}
static var _shadow_gen := 0
## The camera's view direction on the floor (unit, y = 0): a shadow that climbs a wall is drawn this way
## up the screen from where it would fall on the floor.
static var cam_back := Vector3(0.0, 0.0, -1.0)


## `interior`: a room (scene.json "rain": false) has no sky, only dusk through windows and the neutral
## bounce of its own walls.
static func apply_scene(interior: bool) -> void:
	if interior:
		rim_color = Color(0.40, 0.46, 0.62)
		rim_strength = 0.18
		shade = Color(0.24, 0.24, 0.32)
		balance = Vector3(0.93, 1.12, 0.97)
	else:
		rim_color = Color(0.30, 0.42, 0.75)
		rim_strength = 0.24
		shade = Color(0.20, 0.24, 0.38)
		balance = Vector3(0.96, 1.08, 0.98)


## Called by main.gd when a location is loaded, before any figure is made. `--figure-style=<s>` (or
## `--figure-style=` for the photoreal look) overrides the location's style, for comparisons.
static func use_location(scene: Dictionary) -> void:
	style = String(scene.get("layers", {}).get("figure_style", ""))
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--figure-style="):
			style = arg.substr(15)
	_painted.clear()
	_plate_a = null
	_plate_b = null
	var cam: Dictionary = scene.get("camera", {})
	if style != "painted" or not cam.has("basis_x"):
		return
	var o := Vector3(cam.origin[0], cam.origin[1], cam.origin[2])
	var right := Vector3(cam.basis_x[0], cam.basis_x[1], cam.basis_x[2])
	var up := Vector3(cam.basis_y[0], cam.basis_y[1], cam.basis_y[2])
	var res: Array = cam.get("resolution", [2560, 1440])
	var ppm := float(cam.px_per_m)
	# the camera is orthographic: picture px = (d.right * ppm + w / 2, h / 2 - d.up * ppm), d = p - origin
	var au := right * ppm / float(res[0])
	var av := -up * ppm / float(res[1])
	_plate_u = Vector4(au.x, au.y, au.z, 0.5 - o.dot(au))
	_plate_v = Vector4(av.x, av.y, av.z, 0.5 - o.dot(av))


## The picture's depth texture (metres along the camera axis) and scene.json's camera, for the figure
## shadows: they fall on the surface the picture shows, not on a flat floor. Called by lights.gd once the
## compositor has loaded the depth. Without a depth texture the shadows fall on the floor plane, depth-tested.
static func use_picture(scene: Dictionary, depth: Texture2D) -> void:
	_shadow_gen += 1
	var cam: Dictionary = scene.get("camera", {})
	# `--flat-shadows`: on the floor plane only, for comparisons
	if depth == null or not cam.has("basis_z") or "--flat-shadows" in OS.get_cmdline_user_args():
		_shadow = {picture_on = false}
		return
	var res: Array = cam.get("resolution", [2560, 1440])
	var ppm := float(cam.px_per_m)
	var fwd := -Vector3(cam.basis_z[0], cam.basis_z[1], cam.basis_z[2]).normalized()
	_shadow = {picture_on = true, picture_depth = depth,
		cam_origin = Vector3(cam.origin[0], cam.origin[1], cam.origin[2]),
		cam_right = Vector3(cam.basis_x[0], cam.basis_x[1], cam.basis_x[2]),
		cam_up = Vector3(cam.basis_y[0], cam.basis_y[1], cam.basis_y[2]),
		cam_fwd = fwd, cam_size_m = Vector2(float(res[0]), float(res[1])) / ppm}
	var flat := Vector3(fwd.x, 0.0, fwd.z)
	if flat.length() > 0.01:
		cam_back = flat.normalized()


## Gives a figure shadow material the picture of the current location (no-op when it has it).
static func fit_shadow(m: ShaderMaterial) -> void:
	if int(m.get_meta("shadow_gen", -1)) == _shadow_gen:
		return
	for key in _shadow:
		m.set_shader_parameter(key, _shadow[key])
	m.set_meta("shadow_gen", _shadow_gen)


## The two plates of the hour, their mix as the background shows them, and the hour's ambient light
## (colour times energy). Painted materials are updated only when this changes.
static func set_plates(a: Texture2D, b: Texture2D, k: float, ambient: Vector3) -> void:
	if a == null or b == null or (a == _plate_a and b == _plate_b and absf(k - _plate_mix) < 0.01
			and ambient.distance_to(_ambient) < 0.02):
		return
	_plate_a = a
	_plate_b = b
	_plate_mix = k
	_ambient = ambient
	var alive: Array[WeakRef] = []
	for ref in _painted:
		var m: ShaderMaterial = ref.get_ref()
		if m != null:
			_set_plates(m)
			alive.append(ref)
	_painted = alive


static func _set_plates(m: ShaderMaterial) -> void:
	m.set_shader_parameter("plate_on", _plate_a != null)
	m.set_shader_parameter("plate_a", _plate_a)
	m.set_shader_parameter("plate_b", _plate_b)
	m.set_shader_parameter("plate_mix", _plate_mix)
	m.set_shader_parameter("ambient_light", _ambient)


static func _paint(m: ShaderMaterial) -> void:
	m.set_shader_parameter("plate_u", _plate_u)
	m.set_shader_parameter("plate_v", _plate_v)
	_set_plates(m)
	_painted.append(weakref(m))


## A ShaderMaterial of the figure shader for a glTF surface. `src` is the importer's StandardMaterial3D
## (named "cloth", "skin" or "eyes" by the exporter); the part is taken from its name.
static func material(src: StandardMaterial3D, cloth_tint = null) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/figure.gdshader")
	var part := 0
	match src.resource_name:
		"skin":
			part = 1
		"eyes":
			part = 2
	m.set_shader_parameter("part", part)
	if src.albedo_texture != null:
		m.set_shader_parameter("has_tex", true)
		m.set_shader_parameter("tex", src.albedo_texture)
	var t := Color.WHITE
	if part == 0 and cloth_tint is Color:
		t = cloth_tint
	m.set_shader_parameter("tint", Vector3(t.r, t.g, t.b))
	m.set_shader_parameter("saturation", saturation)
	m.set_shader_parameter("brightness", brightness)
	m.set_shader_parameter("balance", balance)
	m.set_shader_parameter("irr_knee", irr_knee)
	m.set_shader_parameter("rim_color", Vector3(rim_color.r, rim_color.g, rim_color.b))
	m.set_shader_parameter("rim_strength", rim_strength)
	if style == "painted":
		m.set_shader_parameter("painted", true)
		_paint(m)
		if part != 2:
			var o := ShaderMaterial.new()
			o.shader = load("res://shaders/figure_outline.gdshader")
			o.set_shader_parameter("part", part)
			if src.albedo_texture != null:
				o.set_shader_parameter("has_tex", true)
				o.set_shader_parameter("tex", src.albedo_texture)
			o.set_shader_parameter("tint", Vector3(t.r, t.g, t.b))
			_paint(o)
			m.next_pass = o
	return m
