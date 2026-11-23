## Courtyard vertical slice: pre-rendered still + depth, proxy navmesh, a walking figure, hotspots.
##
## Everything comes from data/ and assets/, written by scene/export_game.py. The files in assets/
## are loaded raw at run time (assets/.gdignore keeps the editor from importing them), so a new
## export shows up on the next run without an import step.
extends Node3D

const LIGHT_GAIN := 0.012      # Godot energy per Blender watt (inverse-square falloff on both sides)
const AMBIENT := Color(0.45, 0.55, 0.8)
const AMBIENT_ENERGY := 2.0
const START := Vector3(-2.0, 0.0, 2.2)

var scene_data: Dictionary
var hotspots: Array = []
var cam: Camera3D
var cam_fwd: Vector3
var depth_img: Image
var nav_region: NavigationRegion3D
var nav_height := 0.0
var player: Node3D
var overlay: Node3D
var ui: CanvasLayer
var rain: ColorRect
var hovered = null
var pending = null
var proxy_meshes: Array = []   # [name, PackedVector3Array faces in world space]


func _ready() -> void:
	scene_data = _json("res://data/scene.json")
	hotspots = _json("res://data/hotspots.json")
	_setup_environment()
	_setup_camera()
	_setup_background()
	_load_proxies()
	_bake_navigation()
	_setup_lights()
	_spawn_player()
	_build_overlay()
	ui = preload("res://scripts/ui.gd").new()
	add_child(ui)
	ui.closed.connect(func(): pending = null)
	_setup_rain()
	if "--capture" in OS.get_cmdline_user_args():
		add_child(preload("res://scripts/capture.gd").new())
	else:
		_setup_audio()


# ---------- loading ----------

func _json(path: String) -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string(path))


func _v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _raw(path: String) -> String:
	return ProjectSettings.globalize_path("res://" + path)


# ---------- camera, still, depth ----------

func _setup_environment() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color.BLACK
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = AMBIENT
	env.ambient_light_energy = AMBIENT_ENERGY
	# linear tonemapping passes the still through unchanged
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var amb: Dictionary = scene_data.ambient
	var moon := DirectionalLight3D.new()
	var m: Dictionary = amb.moon
	moon.light_color = Color(m.color[0], m.color[1], m.color[2])
	moon.light_energy = 0.12
	var d := _v3(amb.moon_direction)
	moon.look_at_from_position(Vector3.ZERO, d, Vector3.UP if absf(d.y) < 0.99 else Vector3.FORWARD)
	add_child(moon)


func _setup_camera() -> void:
	var c: Dictionary = scene_data.camera
	cam = Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	cam.size = c.ortho_width_m
	cam.near = c.near
	cam.far = c.far
	var b := Basis(_v3(c.basis_x), _v3(c.basis_y), _v3(c.basis_z))
	cam.transform = Transform3D(b, _v3(c.origin))
	add_child(cam)
	cam.current = true
	cam_fwd = -b.z.normalized()


func _setup_background() -> void:
	var dm: Dictionary = scene_data.depth
	var img := Image.load_from_file(_raw(scene_data.background))
	var bytes := FileAccess.get_file_as_bytes("res://" + dm.file)
	depth_img = Image.create_from_data(int(dm.width), int(dm.height), false, Image.FORMAT_RF, bytes)
	if img.get_size() != depth_img.get_size():
		push_error("background %s and depth %s differ in size" % [img.get_size(), depth_img.get_size()])
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/background.gdshader")
	mat.set_shader_parameter("background", ImageTexture.create_from_image(img))
	mat.set_shader_parameter("depth_m", ImageTexture.create_from_image(depth_img))
	var quad := QuadMesh.new()
	quad.size = Vector2(2, 2)
	var mi := MeshInstance3D.new()
	mi.mesh = quad
	mi.material_override = mat
	mi.extra_cull_margin = 16384.0
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


## Depth of the still at a viewport pixel, in metres along the camera axis.
func depth_at(pos: Vector2) -> float:
	var x := clampi(int(pos.x), 0, depth_img.get_width() - 1)
	var y := clampi(int(pos.y), 0, depth_img.get_height() - 1)
	return depth_img.get_pixel(x, y).r


## The world point the still shows at a viewport pixel.
func world_at(pos: Vector2) -> Vector3:
	var o := cam.project_ray_origin(pos)
	var dir := cam.project_ray_normal(pos)
	var t := depth_at(pos) - (o - cam.global_position).dot(cam_fwd)
	return o + dir * t / dir.dot(cam_fwd)


# ---------- proxies and navigation ----------

func _load_proxies() -> void:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(_raw(scene_data.proxy), state)
	if err != OK:
		push_error("cannot load proxy glTF: %s" % err)
		return
	var root := doc.generate_scene(state)
	add_child(root)
	for mi in root.find_children("*", "MeshInstance3D", true, false):
		var xf: Transform3D = mi.global_transform
		var faces: PackedVector3Array = mi.mesh.get_faces()
		for i in faces.size():
			faces[i] = xf * faces[i]
		proxy_meshes.append([String(mi.name), faces])
		# invisible, but walls and props still shadow the real-time figure
		if String(mi.name).begins_with("floor"):
			mi.visible = false
		else:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY


func _bake_navigation() -> void:
	var nm := NavigationMesh.new()
	nm.cell_size = 0.1
	nm.cell_height = 0.1
	nm.agent_radius = 0.3
	nm.agent_height = 1.8
	nm.agent_max_climb = 0.3
	var src := NavigationMeshSourceGeometryData3D.new()
	for entry in proxy_meshes:
		var faces: PackedVector3Array = entry[1]
		if entry[0].begins_with("floor"):
			src.add_faces(faces, Transform3D.IDENTITY)
			continue
		var flat := PackedVector2Array()
		var lo := INF
		var hi := -INF
		for v in faces:
			flat.append(Vector2(v.x, v.z))
			lo = minf(lo, v.y)
			hi = maxf(hi, v.y)
		var hull := Geometry2D.convex_hull(flat)
		hull.remove_at(hull.size() - 1)
		var outline := PackedVector3Array()
		for p in hull:
			outline.append(Vector3(p.x, 0.0, p.y))
		# the footprint, grown by the agent radius, removes the floor under walls and props
		src.add_projected_obstruction(outline, minf(lo, -0.5), hi - minf(lo, -0.5) + 0.5, false)
	NavigationServer3D.bake_from_source_geometry_data(nm, src)
	nav_region = NavigationRegion3D.new()
	nav_region.navigation_mesh = nm
	add_child(nav_region)
	# recast puts the polygons up to a cell above the floor
	nav_height = 0.0
	for v in nm.get_vertices():
		nav_height = maxf(nav_height, v.y) if absf(v.y) < 0.5 else nav_height
	print("navmesh: %d polygons, %.2f m above the floor" % [nm.get_polygon_count(), nav_height])


func nav_point(p: Vector3) -> Vector3:
	return NavigationServer3D.map_get_closest_point(get_world_3d().navigation_map, Vector3(p.x, 0.0, p.z))


# ---------- lights ----------

func _setup_lights() -> void:
	for l in scene_data.lights:
		var o := OmniLight3D.new()
		o.name = l.name
		o.position = _v3(l.position)
		o.light_color = Color(l.color[0], l.color[1], l.color[2])
		o.light_energy = l.watts * LIGHT_GAIN
		o.omni_range = l.reach_m
		o.omni_attenuation = 2.0
		o.light_size = l.radius_m
		o.shadow_enabled = l.watts >= 100.0 and not l.inside_wall
		o.light_specular = 0.3
		add_child(o)


# ---------- player ----------

func _spawn_player() -> void:
	player = preload("res://scripts/player.gd").new()
	add_child(player)
	player.global_position = START
	player.agent.path_height_offset = nav_height
	player.arrived.connect(_on_arrived)


# ---------- input ----------

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		update_hover(event.position)
	elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		click(event.position)
	elif event is InputEventKey and event.pressed:
		match event.keycode:
			KEY_F1:
				overlay.visible = not overlay.visible
			KEY_F2:
				rain.visible = not rain.visible
			KEY_ESCAPE:
				ui.close()


func hotspot_at(pos: Vector2):
	var p := world_at(pos)
	# the courtyard floor around and under a prop is not the prop
	if p.y < 0.06:
		return null
	var best = null
	var best_vol := INF
	for h in hotspots:
		var v: Dictionary = h.volume
		var local := Basis(Vector3.UP, -float(v.yaw_rad)) * (p - _v3(v.center))
		var half := _v3(v.size) * 0.5 + Vector3.ONE * 0.1
		if absf(local.x) <= half.x and absf(local.y) <= half.y and absf(local.z) <= half.z:
			var vol: float = v.size[0] * v.size[1] * v.size[2]
			if vol < best_vol:
				best = h
				best_vol = vol
	return best


func update_hover(pos: Vector2) -> void:
	hovered = hotspot_at(pos)
	Input.set_default_cursor_shape(Input.CURSOR_POINTING_HAND if hovered else Input.CURSOR_ARROW)
	ui.show_hover(hovered.name if hovered else "", pos)


func click(pos: Vector2) -> void:
	var h = hotspot_at(pos)
	ui.close()
	if h:
		pending = h
		var stand := nav_point(_v3(h.stand))
		if Vector2(stand.x - player.global_position.x, stand.z - player.global_position.z).length() < 0.15:
			_on_arrived()
		else:
			player.walk_to(stand)
	else:
		pending = null
		player.walk_to(nav_point(world_at(pos)))


func _on_arrived() -> void:
	if pending == null:
		return
	player.face(_v3(pending.position))
	ui.say(pending.name, pending.text)


# ---------- debug overlay: proxy edges over the still ----------

func _build_overlay() -> void:
	overlay = Node3D.new()
	overlay.visible = false
	add_child(overlay)
	var im := ImmediateMesh.new()
	im.surface_begin(Mesh.PRIMITIVE_LINES)
	for entry in proxy_meshes:
		var col := Color(0.3, 1.0, 1.0)
		if entry[0].begins_with("prop"):
			col = Color(1.0, 0.85, 0.2)
		elif entry[0].begins_with("floor"):
			col = Color(0.3, 1.0, 0.3)
		for e in _feature_edges(entry[1]):
			im.surface_set_color(col)
			im.surface_add_vertex(e[0])
			im.surface_set_color(col)
			im.surface_add_vertex(e[1])
	im.surface_end()
	for xray in [true, false]:
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.vertex_color_use_as_albedo = true
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.no_depth_test = xray
		m.albedo_color = Color(1, 1, 1, 0.3 if xray else 1.0)
		m.render_priority = 0 if xray else 1
		var mi := MeshInstance3D.new()
		mi.mesh = im
		mi.material_override = m
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.extra_cull_margin = 1000.0
		overlay.add_child(mi)
	# stand points and hotspot volumes
	var marks := ImmediateMesh.new()
	marks.surface_begin(Mesh.PRIMITIVE_LINES)
	for h in hotspots:
		var s := _v3(h.stand)
		for d in [Vector3(0.2, 0, 0), Vector3(0, 0, 0.2)]:
			marks.surface_set_color(Color(1, 0.3, 0.3))
			marks.surface_add_vertex(s - d)
			marks.surface_set_color(Color(1, 0.3, 0.3))
			marks.surface_add_vertex(s + d)
	marks.surface_end()
	var mm := StandardMaterial3D.new()
	mm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mm.vertex_color_use_as_albedo = true
	mm.no_depth_test = true
	var mmi := MeshInstance3D.new()
	mmi.mesh = marks
	mmi.material_override = mm
	overlay.add_child(mmi)


## Edges where the surface folds (or ends), skipping the diagonals inside flat quads.
func _feature_edges(faces: PackedVector3Array) -> Array:
	var edges := {}
	for i in range(0, faces.size(), 3):
		var a := faces[i]
		var b := faces[i + 1]
		var c := faces[i + 2]
		var n := (b - a).cross(c - a)
		if n.length() < 1e-9:
			continue
		n = n.normalized()
		for pair in [[a, b], [b, c], [c, a]]:
			var k := _edge_key(pair[0], pair[1])
			if not edges.has(k):
				edges[k] = [pair[0], pair[1], []]
			edges[k][2].append(n)
	var out := []
	for k in edges:
		var e: Array = edges[k]
		var ns: Array = e[2]
		if ns.size() != 2 or ns[0].dot(ns[1]) < 0.999:
			out.append([e[0], e[1]])
	return out


func _edge_key(a: Vector3, b: Vector3) -> String:
	var ka := "%.3f,%.3f,%.3f" % [a.x, a.y, a.z]
	var kb := "%.3f,%.3f,%.3f" % [b.x, b.y, b.z]
	return ka + "|" + kb if ka < kb else kb + "|" + ka


# ---------- atmosphere ----------

func _setup_rain() -> void:
	var layer := CanvasLayer.new()
	layer.layer = 1
	add_child(layer)
	rain = ColorRect.new()
	rain.set_anchors_preset(Control.PRESET_FULL_RECT)
	rain.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/rain.gdshader")
	rain.material = mat
	layer.add_child(rain)


func _setup_audio() -> void:
	var bed := _loop_wav("assets/audio/rain_bed_t1_loop.wav")
	if bed:
		var p := AudioStreamPlayer.new()
		p.stream = bed
		p.volume_db = -16.0
		add_child(p)
		p.play()
	var fire := _loop_wav("assets/audio/brazier_t1_loop.wav")
	var basket = hotspots.filter(func(h): return h.id == "fire_basket")
	if fire and basket:
		var p3 := AudioStreamPlayer3D.new()
		p3.stream = fire
		p3.position = _v3(basket[0].position) + Vector3(0, 0.8, 0)
		p3.unit_size = 2.0
		p3.volume_db = -6.0
		add_child(p3)
		p3.play()
	# heard from the figure, oriented like the camera, so left and right match the screen
	var ear := AudioListener3D.new()
	add_child(ear)
	ear.make_current()
	set_process(true)
	_ear = ear


var _ear: AudioListener3D


func _process(_delta: float) -> void:
	if _ear:
		_ear.global_transform = Transform3D(cam.global_basis, player.global_position + Vector3(0, 1.6, 0))


func _loop_wav(path: String) -> AudioStreamWAV:
	if not FileAccess.file_exists("res://" + path):
		return null
	var s := AudioStreamWAV.load_from_file(_raw(path))
	if s == null:
		return null
	s.loop_mode = AudioStreamWAV.LOOP_FORWARD
	s.loop_begin = 0
	s.loop_end = int(s.get_length() * s.mix_rate)
	return s
