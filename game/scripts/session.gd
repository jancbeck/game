## The player's progress and how it moves between worlds: the location, the satchel, the quest
## flags, the skills and the rolls made against them, the journal and the visited places; the save
## file; and the change of location.
##
## The world of a location (view, compositor, navmesh, people) is built once by main.gd, so a change
## of location fades out, puts everything that must survive into a dictionary, and builds main.gd
## again from it. A save is that dictionary in user://save.json, so F9 and a door are one path.
##
## Save file: {version, location, player {pos, yaw}, inventory {id: n}, vars {flag: value},
## visited {location: true}, ink "<Ink state json>", skills {seed, values, rolls}, journal {entries}}. A location change drops `player` and adds
## spawn {from, via}: the player arrives at the door of the new location that leads back to `from`.
extends Node

const SceneData := preload("res://scripts/scene_data.gd")
const Locations := preload("res://scripts/locations.gd")
const Inventory := preload("res://scripts/inventory.gd")
const Quest := preload("res://scripts/quest.gd")
const Skills := preload("res://scripts/skills.gd")
const Journal := preload("res://scripts/journal.gd")

const VERSION := 1
const PENDING_KEY := "game_pending_state"

## Where F5 and the autosave write; checks point it elsewhere so they never touch the real save.
static var save_path := "user://save.json"
static var fade_s := 0.45

var main
var location := ""
var inventory
var quest
var skills
var journal
var visited := {}
var skip_intro := false       # a world built from a save or a door starts at zoom 1
var traveling := false
var placed := false           # the figure stands where it enters (it waits for the navmesh)
var _spawn := {}
var _ink := ""
var _fade_in := false
var _autosave := false


## The state a change of location or a load left for the world that is built next ({} on a fresh start).
static func take_pending() -> Dictionary:
	if not Engine.has_meta(PENDING_KEY):
		return {}
	var d: Dictionary = Engine.get_meta(PENDING_KEY)
	Engine.remove_meta(PENDING_KEY)
	return d


func setup(m, data: SceneData, pending: Dictionary) -> void:
	main = m
	location = data.location
	inventory = Inventory.new()
	inventory.load_defs(data.config.get("items", "data/items.json"))
	quest = Quest.new()
	skills = Skills.new()
	skills.load_defs(data.config.get("skills", "data/skills.json"))
	skills.from_dict(pending.get("skills", {}))
	journal = Journal.new()
	journal.load_titles(data.config.get("journal", "data/journal.json"))
	journal.from_dict(pending.get("journal", {}))
	inventory.from_dict(pending.get("inventory", {}))
	quest.extra = _ints(pending.get("vars", {}))
	visited = pending.get("visited", {})
	visited[location] = true
	_ink = pending.get("ink", "")
	_spawn = {player = pending.player} if pending.has("player") else pending.get("spawn", {})
	skip_intro = not pending.is_empty()
	_fade_in = pending.get("fade_in", false)
	_autosave = pending.get("autosave", false)


## JSON has one number type; whole numbers go back to ints.
static func _ints(d: Dictionary) -> Dictionary:
	var out := {}
	for k in d:
		var v = d[k]
		out[k] = int(v) if v is float and v == floorf(v) else v
	return out


func attach_story(story) -> void:
	quest.story = story
	story.restore(_ink)


# ---------- arriving ----------

## Puts the figure where it enters: at the saved spot, at the door that leads back to the location
## it came from, or at the start of the world; then fades in and autosaves after a change of location.
func arrive() -> void:
	if _fade_in:
		main.ui.fade.modulate.a = 1.0
	if _spawn.is_empty() and not _fade_in:
		placed = true
		return
	# the navmesh answers only after its first physics frame
	while not main.nav.ready_map():
		await get_tree().physics_frame
	var player: Node3D = main.player
	var nav = main.nav
	var at := Vector3.ZERO
	var look := Vector3.ZERO
	if _spawn.has("player"):
		var s: Dictionary = _spawn.player
		at = nav.nav_point(SceneData.v3(s.pos))
		look = at + Vector3(-sin(float(s.yaw)), 0.0, -cos(float(s.yaw)))
	elif _spawn.has("from"):
		var door := _door_to(_spawn.from)
		if door.is_empty():
			at = nav.nav_point(SceneData.v3(main.data.scene.get("walk", {}).get("start", [main.START.x, main.START.y, main.START.z])))
			look = at + Vector3(0, 0, -1)
		else:
			var out: Vector3 = nav.nav_point(door.pos)
			at = main.portals.step_out(out)
			look = at + (at - out)
			main.interaction.hold_exit(door.get("exit"))
	else:
		at = player.global_position
	player.global_position = at
	if look != Vector3.ZERO:
		player.face(look)
	placed = true
	if _autosave:
		save()
	if _fade_in:
		await get_tree().create_timer(0.3).timeout
		await main.ui.fade_to(0.0, 0.8)


## The door of this location that leads to `from`: {pos, exit?}.
func _door_to(from: String) -> Dictionary:
	for e in main.nav.exits:
		if e.target == from:
			return {pos = e.pos, exit = e}
	for pt in main.nav.portals:
		if pt.to == from:
			return {pos = pt.a}
	return {}


# ---------- the dictionary ----------

func capture() -> Dictionary:
	var d := {
		version = VERSION,
		location = location,
		inventory = inventory.to_dict(),
		vars = quest.extra.duplicate(),
		visited = visited.duplicate(),
		ink = main.story.state_json(),
		skills = skills.to_dict(),
		journal = journal.to_dict(),
	}
	var p: Vector3 = main.player.global_position
	d.player = {pos = [p.x, p.y, p.z], yaw = main.player.rotation.y}
	return d


# ---------- save and load ----------

func save(path := "") -> bool:
	path = path if path != "" else save_path
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		push_error("cannot write %s (error %d)" % [path, FileAccess.get_open_error()])
		return false
	f.store_string(JSON.stringify(capture(), "\t"))
	return true


## Reads a save and rebuilds the world from it (after a fade). False when there is nothing usable.
func load_save(path := "") -> bool:
	path = path if path != "" else save_path
	if traveling or not FileAccess.file_exists(path):
		return false
	var d = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not d is Dictionary or int(d.get("version", 0)) != VERSION or not Locations.exists(main.data.config, str(d.get("location", ""))):
		push_warning("%s is not a usable save" % path)
		return false
	d.fade_in = true
	_go(d)
	return true


# ---------- locations ----------

func can_travel(target: String) -> bool:
	return Locations.exists(main.data.config, target)


## Fades out and enters `target` (a location name) by its door back to this one; `via` names the
## door used. False when `target` has no export, and nothing happens.
func travel(target: String, via := "") -> bool:
	if traveling or not can_travel(target):
		return false
	var d := capture()
	d.erase("player")
	d.location = target
	d.spawn = {from = location, via = via}
	d.fade_in = true
	d.autosave = true
	_go(d)
	return true


func _go(d: Dictionary) -> void:
	traveling = true
	main.ui.busy = true
	main.player.stop()
	await main.ui.fade_to(1.0, fade_s)
	Engine.set_meta(PENDING_KEY, d)
	Swap.run.call_deferred(main.get_parent(), main)


## Replaces the old main with a new one; static so the old one is gone before the call returns.
class Swap:
	static func run(parent: Node, old: Node) -> void:
		var tree := parent.get_tree()
		var was_current := tree.current_scene == old
		parent.remove_child(old)
		old.free()
		var next: Node = load(ProjectSettings.get_setting("application/run/main_scene")).instantiate()
		parent.add_child(next)
		if was_current:
			tree.current_scene = next
