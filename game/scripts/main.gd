## Courtyard slice: the pre-rendered frame as live layers, with a walking figure, crows, rain,
## flipbooks, hotspots, exits and portals, under a camera that zooms.
##
## All data comes from the scene.json named in config.json (see scene_data.gd). The parts:
##   view.gd          SubViewport at window resolution + Blender's view transform (3D LUT)
##   camera_rig.gd    zoom 0.5 (intro) / 1 / 2 (interaction), screen px <-> frame px
##   compositor.gd    base + light groups x flicker curves from the main, wide and tile sources;
##                    depth, ids, rain ripples and splashes, hover outline
##   lights.gd        real-time lights that follow their group
##   flipbooks.gd     flames, smoke, mist
##   rain.gd          rain drops as GPU particles, splashes where they land
##   crows.gd         perched and flying crows
##   navigation.gd    navmesh from walk.glb, surfaces, links, exits, portals
##   portals.gd       doors the figure goes through
##   interaction.gd   hover, clicks, outline, interactions, exits
##   audio.gd         rain bed, fire, footsteps, clicks, hotspot and door sounds
##   npc.gd           people to talk to (data/npcs/*.json): figure, conversation, talking portrait
##   perf.gd          F3 frame-time overlay; logs/perf.csv with 5 s windows and hitches
extends Node

const SceneData := preload("res://scripts/scene_data.gd")

const AMBIENT := Color(0.45, 0.55, 0.8)
const AMBIENT_ENERGY := 2.0
const START := Vector3(-2.0, 0.0, 2.2)

var data: SceneData
var view
var world: Node3D
var cam: Camera3D
var rig
var compositor
var lights
var flipbooks
var rain
var crows
var nav
var portals
var overlay
var player: Node3D
var npcs: Array = []           # npc.gd, one per data/npcs/*.json
var perf: CanvasLayer
var ui: CanvasLayer
var interaction
var audio
var clock := 0.0
var paused_clock := false


func _ready() -> void:
	data = SceneData.new()
	perf = preload("res://scripts/perf.gd").new()
	add_child(perf)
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
	compositor.perf = perf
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
	rain.setup(rig, compositor, data.config.get("rain", {}))
	overlay = _module("debug_overlay", "Overlay")
	overlay.setup(nav, data.hotspots)
	portals = _node("portals", "Portals")
	portals.setup(nav, player)

	ui = preload("res://scripts/ui.gd").new()
	add_child(ui)
	audio = _node("audio", "Audio")
	audio.setup(data, world, nav, compositor, rig)
	player.step.connect(audio.footstep)
	portals.door.connect(audio.door)
	_spawn_npcs()
	interaction = _node("interaction", "Interaction")
	interaction.setup(self)
	rig.settled.connect(_on_view_settled)
	# debugging: --off=rain,flipbooks,crows,background hides those parts
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--off="):
			for part in arg.substr(6).split(","):
				var n = {"rain": rain, "flipbooks": flipbooks, "crows": crows, "background": compositor}.get(part)
				if n:
					n.visible = false
	if "--capture" in OS.get_cmdline_user_args():
		add_child(preload("res://scripts/capture.gd").new())
	elif Array(OS.get_cmdline_user_args()).any(func(a): return a.begins_with("--clip=")):
		add_child(preload("res://scripts/clip.gd").new())
	elif "--snap" in OS.get_cmdline_user_args():
		add_child(preload("res://scripts/snap.gd").new())
	elif "--npc-check" in OS.get_cmdline_user_args():
		add_child(preload("res://scripts/npc_check.gd").new())
	elif "--perf-check" in OS.get_cmdline_user_args():
		add_child(preload("res://scripts/perf_check.gd").new())


func _module(script: String, name: String) -> Node3D:
	var n := Node3D.new()
	n.set_script(load("res://scripts/%s.gd" % script))
	n.name = name
	world.add_child(n)
	return n


func _node(script: String, name: String) -> Node:
	var n := Node.new()
	n.set_script(load("res://scripts/%s.gd" % script))
	n.name = name
	add_child(n)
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
	rig = preload("res://scripts/camera_rig.gd").new()
	rig.name = "CameraRig"
	add_child(rig)
	var cfg: Dictionary = data.config.get("camera", {})
	if "--no-intro" in OS.get_cmdline_user_args():
		cfg = cfg.merged({intro = false}, true)
		data.config.camera = cfg
	rig.setup(data, cam, cfg)


func _on_view_settled() -> void:
	# the wide view is only seen in the intro
	if not rig.in_intro() and rig.zoom >= 0.999 and not compositor.wide.is_empty():
		compositor.drop_wide()
		rain.drop_wide()


# ---------- screen pixels <-> world ----------

## The world point the screen shows at a screen (canvas) pixel.
func world_at(px: Vector2) -> Vector3:
	var vp: Vector2 = view.frame_to_view(px)
	var o := cam.project_ray_origin(vp)
	var dir := cam.project_ray_normal(vp)
	var depth: float = compositor.depth_at(rig.screen_to_frame(px))
	var t: float = depth - (o - rig.origin).dot(rig.fwd)
	return o + dir * t / dir.dot(rig.fwd)


## Screen (canvas) pixel of a world point.
func screen_of(p: Vector3) -> Vector2:
	return view.view_to_frame(cam.unproject_position(p))


# ---------- people ----------

func _spawn_npcs() -> void:
	var dir := "data/npcs"
	for f in DirAccess.get_files_at(SceneData.res(dir)):
		if f.ends_with(".json"):
			var n = preload("res://scripts/npc.gd").new()
			world.add_child(n)
			n.setup(self, "%s/%s" % [SceneData.res(dir), f])
			npcs.append(n)
	if not npcs.is_empty():
		print("people: %s" % ", ".join(npcs.map(func(n): return n.display_name())))


# ---------- player ----------

func _spawn_player() -> void:
	player = preload("res://scripts/player.gd").new()
	player.name = "Player"
	player.nav = nav
	world.add_child(player)
	player.global_position = START


# ---------- per frame ----------

func _process(delta: float) -> void:
	if not paused_clock:
		clock += delta
	var t := clock
	rig.update(delta)
	var vr: Rect2 = rig.view_rect()
	compositor.set_view(vr, Vector2(view.sv.size), rig.zoom)
	compositor.update(t)
	flipbooks.set_view(vr, rig.frame, compositor.tile.get("rect", Rect2()), compositor.tile_mix)
	lights.update(t)
	flipbooks.update(t)
	rain.update(t, compositor)
	crows.update(t, delta)
	portals.update()
	interaction.update()
	audio.update(player.global_position, cam.global_basis)


# ---------- input ----------

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.keycode == KEY_TAB and not event.echo:
		interaction.set_tab(event.pressed)
		return
	if ui.busy:
		return
	if event is InputEventMouseMotion:
		interaction.update_hover(event.position)
	elif event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
		interaction.click(event.position, event.shift_pressed or event.button_index == MOUSE_BUTTON_RIGHT)
	elif event is InputEventKey and event.pressed:
		match event.keycode:
			KEY_F1:
				overlay.visible = not overlay.visible
			KEY_F2:
				set_rain(not rain.visible)
			KEY_ESCAPE:
				ui.close()
			KEY_SHIFT:
				interaction.update_hover(get_viewport().get_mouse_position())


func set_rain(on: bool) -> void:
	rain.visible = on
	compositor.set_rain(on)


# capture.gd calls these
func update_hover(px: Vector2) -> void:
	interaction.update_hover(px)


func click(px: Vector2, force := false) -> void:
	interaction.click(px, force)
