## Sound: the rain bed and the fire basket's loop, footsteps by surface, click sounds, each
## hotspot's own sound when the figure interacts with it, and doors at portals.
##
## Data: the sounds.json named in config.json -> sounds (contract: game/data/sounds.json) with
## footsteps {surface: [wav]}, click {walk, interact}, hotspots {id: [wav]},
## portals {sound: {open, close}}, levels_db {rain_bed, fire, footsteps, click, hotspots, doors}.
## config.json -> audio {rain, fire, fire_group, crows} keeps the round-19 loops.
##
## Two buses: "Ambience" (rain bed, fire loop) and "Sfx" (everything else). The zoom moves the
## ear: the rain and ambience are distant and diffuse in the wide view (quieter, darker, more
## reverb) and close at zoom 2 (louder, brighter, drier); positional sounds are heard from a point
## that backs away from the figure as the view widens.
extends Node

const SceneData := preload("res://scripts/scene_data.gd")

var sounds := {}
var levels := {}
var ear: AudioListener3D
var world: Node3D
var nav
var compositor
var rig
var _streams := {}              # path -> AudioStreamWAV
var _pool: Array[AudioStreamPlayer3D] = []
var _pool_i := 0
var _ui: AudioStreamPlayer
var _last := {}                 # key -> last variant index
var rng := RandomNumberGenerator.new()
var _amb_bus := -1
var _lp: AudioEffectLowPassFilter
var _verb: AudioEffectReverb
var _bed: AudioStreamPlayer
var last_step := ""             # surface of the last footstep (for checks)


func setup(data: SceneData, world3d: Node3D, navigation, comp, camera_rig) -> void:
	world = world3d
	nav = navigation
	compositor = comp
	rig = camera_rig
	rng.seed = 11
	var path: String = data.config.get("sounds", "data/sounds.json")
	if FileAccess.file_exists(SceneData.res(path)):
		sounds = SceneData._json(path)
		print("sounds: %s%s" % [path, " (STAND-IN)" if path.begins_with("assets_stub") else ""])
	else:
		push_warning("no %s: footsteps, clicks, hotspot and door sounds are silent" % path)
	levels = sounds.get("levels_db", {})
	_setup_buses()
	var a: Dictionary = data.config.get("audio", {})
	var bed := _wav(a.get("rain", ""), true)
	if bed:
		_bed = AudioStreamPlayer.new()
		_bed.stream = bed
		_bed.volume_db = float(levels.get("rain_bed", -20.0))
		_bed.bus = "Ambience"
		add_child(_bed)
		_bed.play()
	var fire := _wav(a.get("fire", ""), true)
	var g = null
	for cand in compositor.groups:
		if cand.id == a.get("fire_group", ""):
			g = cand
	if fire and g:
		var p3 := AudioStreamPlayer3D.new()
		p3.stream = fire
		p3.position = g.anchor
		p3.unit_size = 2.0
		p3.volume_db = float(levels.get("fire", -6.0))
		p3.bus = "Ambience"
		world.add_child(p3)
		p3.play()
	for i in 10:
		var p := AudioStreamPlayer3D.new()
		p.bus = "Sfx"
		p.unit_size = 4.0
		p.max_polyphony = 1
		world.add_child(p)
		_pool.append(p)
	_ui = AudioStreamPlayer.new()
	_ui.bus = "Sfx"
	add_child(_ui)
	# heard from the figure (or behind it in wider views), oriented like the camera
	ear = AudioListener3D.new()
	world.add_child(ear)
	ear.make_current()


func _setup_buses() -> void:
	for name in ["Ambience", "Sfx"]:
		if AudioServer.get_bus_index(name) == -1:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, name)
			AudioServer.set_bus_send(AudioServer.bus_count - 1, "Master")
	_amb_bus = AudioServer.get_bus_index("Ambience")
	_lp = AudioEffectLowPassFilter.new()
	_lp.cutoff_hz = 12000.0
	_verb = AudioEffectReverb.new()
	_verb.room_size = 0.7
	_verb.damping = 0.6
	_verb.dry = 1.0
	_verb.wet = 0.12
	AudioServer.add_bus_effect(_amb_bus, _lp)
	AudioServer.add_bus_effect(_amb_bus, _verb)
	var sfx_verb := AudioEffectReverb.new()
	sfx_verb.room_size = 0.45
	sfx_verb.damping = 0.7
	sfx_verb.wet = 0.08
	AudioServer.add_bus_effect(AudioServer.get_bus_index("Sfx"), sfx_verb)


func _wav(path: String, loop := false) -> AudioStreamWAV:
	if path == "" or not FileAccess.file_exists(SceneData.res(path)):
		return null
	if _streams.has(path) and not loop:
		return _streams[path]
	var s := AudioStreamWAV.load_from_file(SceneData.abs_path(path))
	if s and loop:
		s.loop_mode = AudioStreamWAV.LOOP_FORWARD
		s.loop_begin = 0
		s.loop_end = int(s.get_length() * s.mix_rate)
	elif s:
		_streams[path] = s
	return s


## A random variant of a list, never the same twice in a row.
func _pick(key: String, list: Array) -> String:
	if list.is_empty():
		return ""
	var i := rng.randi_range(0, list.size() - 1)
	if list.size() > 1 and i == _last.get(key, -1):
		i = (i + 1) % list.size()
	_last[key] = i
	return list[i]


func _play_at(path: String, pos: Vector3, db: float, pitch := 1.0) -> void:
	var s := _wav(path)
	if s == null:
		return
	var p := _pool[_pool_i]
	_pool_i = (_pool_i + 1) % _pool.size()
	p.stream = s
	p.global_position = pos
	p.volume_db = db
	p.pitch_scale = pitch
	p.play()


# ---------- events ----------

func footstep(foot: Vector3) -> void:
	var steps: Dictionary = sounds.get("footsteps", {})
	if steps.is_empty():
		return
	var surf: String = nav.surface_at(foot)
	if surf == "":
		surf = "cobble"
	if surf in ["cobble", "mud", "straw"] and steps.has("puddle"):
		if compositor.mask_at("puddle", rig.frame_px_of(foot)) > 0.45:
			surf = "puddle"
	if not steps.has(surf):
		surf = "cobble" if steps.has("cobble") else steps.keys()[0]
	last_step = surf
	_play_at(_pick("step_" + surf, steps[surf]), foot, float(levels.get("footsteps", -8.0)) + rng.randf_range(-1.5, 1.5),
		rng.randf_range(0.95, 1.05))


func click(kind: String) -> void:
	var c: Dictionary = sounds.get("click", {})
	var s := _wav(c.get(kind, ""))
	if s:
		_ui.stream = s
		_ui.volume_db = float(levels.get("click", -10.0))
		_ui.play()


func hotspot(id: String, pos: Vector3) -> void:
	var list: Array = sounds.get("hotspots", {}).get(id, [])
	_play_at(_pick("hs_" + id, list), pos, float(levels.get("hotspots", -8.0)))


func door(sound: String, action: String, pos: Vector3) -> void:
	var d: Dictionary = sounds.get("portals", {}).get(sound, {})
	_play_at(d.get(action, ""), pos + Vector3(0, 1.0, 0), float(levels.get("doors", -6.0)), rng.randf_range(0.97, 1.03))


# ---------- per frame ----------

func update(player_pos: Vector3, cam_basis: Basis) -> void:
	var z: float = rig.zoom
	# 0 at zoom 0.5, 0.5 at zoom 1, 1 at zoom 2 (log scale)
	var u := clampf((log(z) / log(2.0) + 1.0) * 0.5, 0.0, 1.0)
	var near := u * 2.0 - 1.0          # -1 wide, 0 main, +1 close
	var bed_db := 6.0 * near if near < 0.0 else 2.5 * near
	AudioServer.set_bus_volume_db(_amb_bus, bed_db)
	_lp.cutoff_hz = exp(lerpf(log(2600.0), log(12000.0), clampf(near + 1.0, 0.0, 1.0))) if near < 0.0 else lerpf(12000.0, 20000.0, near)
	_verb.wet = lerpf(0.12, 0.35, -near) if near < 0.0 else lerpf(0.12, 0.04, near)
	# the ear backs away from the figure along the camera axis as the view widens
	var back := lerpf(16.0, 5.0, clampf(near + 1.0, 0.0, 1.0)) if near < 0.0 else lerpf(5.0, 0.5, near)
	ear.global_transform = Transform3D(cam_basis, player_pos + Vector3(0, 1.6, 0) - rig.fwd * back)
