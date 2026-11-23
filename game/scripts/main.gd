## Courtyard slice: the pre-rendered frame as live layers, with a walking figure, crows, rain,
## flipbooks, hotspots and exits.
##
## All data comes from the scene.json named in config.json (see scene_data.gd). The parts:
##   view.gd         SubViewport at window resolution + Blender's view transform (3D LUT)
##   compositor.gd   base + light groups x flicker curves, depth, rain ripples and splashes
##   lights.gd       real-time lights that follow their group
##   flipbooks.gd    flames, smoke, mist
##   rain.gd         falling streaks in 3D
##   crows.gd        perched and flying crows
##   navigation.gd   navmesh from walk.glb, links, exits
extends Node

const SceneData := preload("res://scripts/scene_data.gd")
const Curves := preload("res://scripts/curves.gd")

const AMBIENT := Color(0.45, 0.55, 0.8)
const AMBIENT_ENERGY := 2.0
const START := Vector3(-2.0, 0.0, 2.2)

var data: SceneData
var view
var world: Node3D
var cam: Camera3D
var cam_fwd: Vector3
var compositor
var lights
var flipbooks
var rain
var crows
var nav
var overlay
var player: Node3D
var ui: CanvasLayer
var hovered = null
var pending = null              # hotspot or exit the figure is walking to
var clock := 0.0
var paused_clock := false
var _exit_cooldown = null
var _ear: AudioListener3D


func _ready() -> void:
	data = SceneData.new()
	view = preload("res://scripts/view.gd").new()
	view.name = "View"
	add_child(view)
	view.setup(data)
	world = Node3D.new()
	world.name = "World3D"
	view.sv.add_child(world)
	_setup_environment()
	_setup_camera()

	compositor = _module("compositor", "Compositor")
	compositor.setup(data)
	lights = _module("lights", "Lights")
	lights.setup(data, compositor)
	flipbooks = _module("flipbooks", "Flipbooks")
	flipbooks.setup(data, compositor)
	nav = _module("navigation", "Navigation")
	nav.setup(data)
	_spawn_player()
	crows = _module("crows", "Crows")
	crows.setup(data, player, data.config.get("crows", {}), data.config.get("audio", {}))
	rain = _module("rain", "Rain")
	rain.setup(cam, data.frame_size(), data.config.get("rain", {}))
	overlay = _module("debug_overlay", "Overlay")
	overlay.setup(nav, data.hotspots)

	ui = preload("res://scripts/ui.gd").new()
	add_child(ui)
	ui.closed.connect(func(): pending = null)
	_setup_audio()
	# debugging: --off=rain,flipbooks,crows,background hides those parts
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--off="):
			for part in arg.substr(6).split(","):
				var n = {"rain": rain, "flipbooks": flipbooks, "crows": crows, "background": compositor}.get(part)
				if n:
					n.visible = false
	if "--capture" in OS.get_cmdline_user_args():
		add_child(preload("res://scripts/capture.gd").new())
	elif "--snap" in OS.get_cmdline_user_args():
		add_child(preload("res://scripts/snap.gd").new())


func _module(script: String, name: String) -> Node3D:
	var n := Node3D.new()
	n.set_script(load("res://scripts/%s.gd" % script))
	n.name = name
	world.add_child(n)
	return n


# ---------- camera and environment ----------

func _setup_environment() -> void:
	var env := Environment.new()
	# a blue-hour sky, never seen (the frame covers the screen) but reflected in wet feathers and
	# the figure's leather; ambient light stays the flat sky fill
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.10, 0.15, 0.30)
	sky_mat.sky_horizon_color = Color(0.25, 0.30, 0.42)
	sky_mat.sky_energy_multiplier = 3.0
	sky_mat.ground_horizon_color = Color(0.08, 0.08, 0.09)
	sky_mat.ground_bottom_color = Color(0.03, 0.03, 0.035)
	sky_mat.sun_angle_max = 0.0
	var sky := Sky.new()
	sky.sky_material = sky_mat
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_sky_contribution = 0.0
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = AMBIENT
	env.ambient_light_energy = AMBIENT_ENERGY
	# linear, scaled down so nothing clips before the view transform (view.gd scales it back)
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	env.tonemap_exposure = 1.0 / view.PRESCALE
	var we := WorldEnvironment.new()
	we.environment = env
	world.add_child(we)
	var amb: Dictionary = data.scene.ambient
	var moon := DirectionalLight3D.new()
	var m: Dictionary = amb.moon
	moon.light_color = Color(m.color[0], m.color[1], m.color[2])
	moon.light_energy = 0.12
	var d := SceneData.v3(amb.moon_direction)
	world.add_child(moon)
	moon.look_at_from_position(Vector3.ZERO, d, Vector3.UP if absf(d.y) < 0.99 else Vector3.FORWARD)


func _setup_camera() -> void:
	var c: Dictionary = data.scene.camera
	cam = Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	cam.size = c.ortho_width_m
	cam.near = c.near
	cam.far = c.far
	var b := Basis(SceneData.v3(c.basis_x), SceneData.v3(c.basis_y), SceneData.v3(c.basis_z))
	cam.transform = Transform3D(b, SceneData.v3(c.origin))
	world.add_child(cam)
	cam.current = true
	cam_fwd = -b.z.normalized()


# ---------- frame pixels <-> world ----------

## The world point the frame shows at a frame pixel.
func world_at(px: Vector2) -> Vector3:
	var vp: Vector2 = view.frame_to_view(px)
	var o := cam.project_ray_origin(vp)
	var dir := cam.project_ray_normal(vp)
	var t: float = compositor.depth_at(px) - (o - cam.global_position).dot(cam_fwd)
	return o + dir * t / dir.dot(cam_fwd)


## Frame pixel of a world point.
func screen_of(p: Vector3) -> Vector2:
	return view.view_to_frame(cam.unproject_position(p))


# ---------- player ----------

func _spawn_player() -> void:
	player = preload("res://scripts/player.gd").new()
	player.name = "Player"
	player.nav = nav
	world.add_child(player)
	player.global_position = START
	player.arrived.connect(_on_arrived)


# ---------- per frame ----------

func _process(delta: float) -> void:
	if not paused_clock:
		clock += delta
	var t := clock
	compositor.set_view_width(view.sv.size.x, view.frame.x)
	compositor.update(t)
	lights.update(t)
	flipbooks.update(t)
	rain.update(t, Curves.gust(t), compositor)
	crows.update(t, delta)
	_check_exits()
	if _ear:
		_ear.global_transform = Transform3D(cam.global_basis, player.global_position + Vector3(0, 1.6, 0))


# ---------- input ----------

func _unhandled_input(event: InputEvent) -> void:
	if ui.busy:
		return
	if event is InputEventMouseMotion:
		update_hover(event.position)
	elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		click(event.position)
	elif event is InputEventKey and event.pressed:
		match event.keycode:
			KEY_F1:
				overlay.visible = not overlay.visible
			KEY_F2:
				set_rain(not rain.visible)
			KEY_ESCAPE:
				ui.close()


func set_rain(on: bool) -> void:
	rain.visible = on
	compositor.set_rain(on)


func hotspot_at(px: Vector2):
	var p := world_at(px)
	# the courtyard floor around and under a prop is not the prop
	if p.y < 0.06:
		return null
	var best = null
	var best_vol := INF
	for h in data.hotspots:
		var v: Dictionary = h.volume
		var local := Basis(Vector3.UP, -float(v.yaw_rad)) * (p - SceneData.v3(v.center))
		var half := SceneData.v3(v.size) * 0.5 + Vector3.ONE * 0.1
		if absf(local.x) <= half.x and absf(local.y) <= half.y and absf(local.z) <= half.z:
			var vol: float = v.size[0] * v.size[1] * v.size[2]
			if vol < best_vol:
				best = h
				best_vol = vol
	return best


## Hotspot or exit under the cursor; exits answer to their doorway.
func target_at(px: Vector2):
	var h = hotspot_at(px)
	if h:
		return h
	return nav.exit_near(world_at(px))


func update_hover(px: Vector2) -> void:
	hovered = target_at(px)
	Input.set_default_cursor_shape(Input.CURSOR_POINTING_HAND if hovered else Input.CURSOR_ARROW)
	var label: String = ""
	if hovered:
		label = hovered.get("label", hovered.get("name", ""))
	ui.show_hover(label, px)


func click(px: Vector2) -> void:
	var h = target_at(px)
	ui.close()
	if h:
		pending = h
		var goal: Vector3 = nav.nav_point(SceneData.v3(h.stand) if h.has("stand") else h.pos)
		if goal.distance_to(player.global_position) < 0.15:
			_on_arrived()
		elif not player.walk_to(goal):
			pending = null
	else:
		pending = null
		player.walk_to(nav.nav_point(world_at(px)))


func _on_arrived() -> void:
	if pending == null:
		return
	if pending.has("target"):
		_enter_exit(pending)
		pending = null
		return
	player.face(SceneData.v3(pending.position))
	ui.say(pending.name, pending.text)


## Walking into an exit's doorway takes it, whether it was clicked or not.
func _check_exits() -> void:
	if ui.busy:
		return
	var p := player.global_position
	if _exit_cooldown != null:
		if Vector2(p.x - _exit_cooldown.pos.x, p.z - _exit_cooldown.pos.z).length() > 1.2:
			_exit_cooldown = null
		return
	for e in nav.exits:
		var d: Vector3 = p - e.pos
		if Vector2(d.x, d.z).length() < 0.55 and absf(d.y) < 1.0:
			_enter_exit(e)
			return


func _enter_exit(e: Dictionary) -> void:
	player.stop()
	_exit_cooldown = e
	var back := _step_back(e)
	await ui.title_card("%s — not built yet" % e.label, func():
		player.global_position = back
		player.face(back + (back - e.pos)))


## A walkable point about a metre from the exit, toward the middle of the courtyard.
func _step_back(e: Dictionary) -> Vector3:
	var to_mid: Vector3 = (START - e.pos)
	to_mid.y = 0.0
	return nav.nav_point(e.pos + to_mid.normalized() * 1.3)


# ---------- audio ----------

func _setup_audio() -> void:
	var a: Dictionary = data.config.get("audio", {})
	var bed := _loop_wav(a.get("rain", ""))
	if bed:
		var p := AudioStreamPlayer.new()
		p.stream = bed
		p.volume_db = -16.0
		add_child(p)
		p.play()
	var fire := _loop_wav(a.get("fire", ""))
	var g = null
	for cand in compositor.groups:
		if cand.id == a.get("fire_group", ""):
			g = cand
	if fire and g:
		var p3 := AudioStreamPlayer3D.new()
		p3.stream = fire
		p3.position = g.anchor
		p3.unit_size = 2.0
		p3.volume_db = -6.0
		world.add_child(p3)
		p3.play()
	# heard from the figure, oriented like the camera, so left and right match the screen
	_ear = AudioListener3D.new()
	world.add_child(_ear)
	_ear.make_current()


func _loop_wav(path: String) -> AudioStreamWAV:
	if path == "" or not FileAccess.file_exists(SceneData.res(path)):
		return null
	var s := AudioStreamWAV.load_from_file(SceneData.abs_path(path))
	if s == null:
		return null
	s.loop_mode = AudioStreamWAV.LOOP_FORWARD
	s.loop_begin = 0
	s.loop_end = int(s.get_length() * s.mix_rate)
	return s
