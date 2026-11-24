## The headless check of the player-facing systems, run by smoke.gd after the game has started:
## the story advances on a choice, a hotspot runs its look knot, passive and active skill checks
## and the journal behave (on the fixture story tests/checks.ink), a save round-trips position,
## satchel, flags, skills, rolls and journal, the pad walks and selects, a change of location
## keeps the state and puts the figure at the matching door, and a missing location fails without
## leaving the world.
##
## Returns the problems found. It never touches the player's own save: Session.save_path points at
## a scratch file.
extends RefCounted

const Session := preload("res://scripts/session.gd")
const Locations := preload("res://scripts/locations.gd")
const Cursor := preload("res://scripts/cursor.gd")
const Story := preload("res://scripts/story.gd")
const Skills := preload("res://scripts/skills.gd")
const Dialogue := preload("res://scripts/dialogue.gd")

var tree: SceneTree
var problems: Array[String] = []
var scratch := "user://save_check.json"


func run(t: SceneTree) -> Array[String]:
	tree = t
	Session.save_path = scratch
	Session.fade_s = 0.0
	await _frames(2)
	await _story_and_dialogue()
	_quest()
	await _skills_and_checks()
	await _panels()
	await _pad()
	await _save_round_trip()
	await _locations()
	DirAccess.remove_absolute(ProjectSettings.globalize_path(scratch))
	Locations.overrides.clear()
	return problems


func main_node() -> Node:
	for c in tree.root.get_children():
		if c.get("session") != null and c.get("data") != null:
			return c
	return null


func expect(ok: bool, what: String) -> void:
	if not ok:
		problems.append("systems: " + what)


func _frames(n: int) -> void:
	for i in n:
		await tree.process_frame


func _until(cond: Callable, max_frames := 240) -> bool:
	for i in max_frames:
		if cond.call():
			return true
		await tree.process_frame
	return cond.call()


## Waits up to `seconds` of real time (the dialogue plays its lines on a timer).
func _within(cond: Callable, seconds := 6.0) -> bool:
	var t0 := Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < seconds * 1000.0:
		if cond.call():
			return true
		await tree.process_frame
	return cond.call()


# ---------- the quest, played through on the story alone ----------

## Runs `knot`, taking at each choice the first option containing the next of `picks`; returns
## the text it printed. Stops when the story ends or no option matches.
func _play(m: Node, knot: String, picks: Array) -> String:
	m.story.goto(knot)
	var out := ""
	var i := 0
	while true:
		while m.story.can_continue():
			out += m.story.next_line().text + "\n"
		var opts: Array = m.story.choices()
		if opts.is_empty() or i >= picks.size():
			break
		var k := opts.find_custom(func(o): return picks[i] in o)
		if k < 0:
			problems.append("systems: quest: no option '%s' in %s" % [picks[i], opts])
			break
		m.story.choose(k)
		i += 1
	return out


## "The rider nobody rang for" from Marl's offer to the letter, then restores the state.
func _quest() -> void:
	var m := main_node()
	if m == null or not m.story.ok():
		return
	var saved: String = m.story.state_json()
	var had: Array = ["broken_seal", "greasy_rag", "letter"].filter(func(i): return m.inventory.has(i))
	_play(m, "talk_marl", ["anything I can do", "Leave"])
	expect(m.story.get_var("rider") == 1, "quest: Marl's offer did not start it")
	_play(m, "look_stable", ["Pick it up"])
	expect(m.inventory.has("broken_seal"), "quest: the seal is not in the satchel")
	_play(m, "look_bell", ["Untie it"])
	expect(m.inventory.has("greasy_rag") and m.story.get_var("rider") == 3, "quest: the linen was not found")
	var h := _play(m, "talk_hedda", ["Hold up the greasy linen", "Why tie", "Leave"])
	expect("Tam" in h and m.story.get_var("rider") == 4, "quest: Hedda did not confess")
	_play(m, "talk_tam", ["Wake him", "Give me the letter"])
	expect(m.inventory.has("letter") and m.story.get_var("rider") == 5, "quest: the letter was not taken")
	expect(m.story.get_var("tam_wants_commander"), "quest: Tam did not ask for the commander")
	var f := _play(m, "talk_marl", ["Give him the letter"])
	expect("Recalled" in f and not m.inventory.has("letter") and m.story.get_var("rider") == 6, "quest: Marl's ending did not run")
	m.story.restore(saved)
	for id in ["broken_seal", "greasy_rag", "letter"]:
		if m.inventory.has(id) and not id in had:
			m.inventory.remove(id)


# ---------- skills, checks and the journal, on the fixture story ----------

## A second dialogue on tests/checks.ink, using the game's column, skills and journal.
static func fixture_dialogue(m: Node) -> Node:
	var s := Story.new()
	if not s.load_file("tests/checks.json"):
		return null
	var d := Dialogue.new()
	m.add_child(d)
	d.setup(m, s)
	return d


## Runs a knot of the fixture to its options; returns the log (BBCode source).
func _run(m: Node, d: Node, knot: String) -> String:
	m.ui.begin_conversation(null)
	d._begin(knot, "", "Test")
	await _within(func(): return m.ui.option.visible)
	return m.ui.log_text.text


func _picked(m: Node, i: int) -> void:
	m.ui._pick(i)
	await _frames(2)
	await _within(func(): return m.ui.option.visible)


func _skills_and_checks() -> void:
	var m := main_node()
	var sk = m.skills
	var d := fixture_dialogue(m)
	expect(d != null, "tests/checks.json did not load (run scripts/ink.py)")
	if d == null:
		return
	var saved := {skills = sk.to_dict(), journal = m.journal.to_dict()}
	expect(sk.defs.size() == 6 and sk.defs.all(func(s): return int(s.value) >= 1 and int(s.value) <= 5), "data/skills.json: six skills starting at 1 to 5")
	expect(sk.parse_dc("Challenging") == 12 and sk.difficulty_name(18) == "Impossible", "difficulty names do not match the table")
	# two sixes always succeed, two ones always fail
	expect(is_equal_approx(Skills.chance(0, 99), 1.0 / 36.0) and is_equal_approx(Skills.chance(9, 2), 35.0 / 36.0), "double six / double one do not decide a check")

	# passive: the line is there when skill + 6 reaches the number, else not
	sk.set_value("perception", 3)
	sk.set_value("stonework", 3)
	var low := await _run(m, d, "passives")
	expect("Everyone hears" in low and not "boot print" in low and not "hard winter" in low, "passive lines showed below their number")
	m.ui.close()
	sk.set_value("perception", 4)
	sk.set_value("stonework", 6)
	var high := await _run(m, d, "passives")
	expect("boot print" in high and "Medium: Success" in high and "hard winter" in high, "passive lines did not show at their number")
	m.ui.close()

	# active: two checks that fail on their first throw, found by seed
	var white := Dialogue.check_key("checks", "authority", 18, "white")
	var red := Dialogue.check_key("checks", "authority", 18, "red")
	sk.set_value("authority", 2)
	for seed in 500:
		sk.dice_seed = seed
		sk.rolls.clear()
		if not sk.roll(white, "authority", 18, "white").success and not sk.roll(red, "authority", 18, "red").success:
			break
	sk.rolls.clear()
	await _run(m, d, "checks")
	var opt: Dictionary = m.ui.choices[0] if m.ui.choices[0] is Dictionary else {}
	expect("Impossible 18" in opt.get("tag", "") and "3%" in opt.get("tag", "") and not opt.get("locked", true), "a check option does not show its difficulty and chance")
	expect(m.ui.choices[1].tag_color != opt.tag_color, "a red check is drawn like a white one")
	await _picked(m, 0)
	expect("Failure" in m.ui.log_text.text and "He does not" in m.ui.log_text.text, "a failed roll is not in the log")
	expect(m.ui.is_locked(0) and not m.ui.is_locked(1), "a failed white check is not locked until it may be retried")
	m.ui._pick(0)
	await _frames(3)
	expect(sk.rolls[white].attempts == 1, "a locked option was rolled again")
	await _picked(m, 1)
	expect(m.ui.is_locked(1), "a failed red check is not locked")
	m.ui.move_option(1)
	expect(m.ui._hot == 2, "the pad highlight does not skip locked options")
	var kept: Dictionary = sk.rolls[red].duplicate()
	sk.set_value("authority", 5)
	expect(sk.state_of(red, "authority", 18).locked and sk.roll(red, "authority", 18, "red").total == kept.total, "a red check was made again")
	# white: locked until the skill rises or the flag the check names is set
	sk.set_value("authority", 2)
	expect(sk.state_of(white, "authority", 18).locked and not sk.state_of(white, "authority", 18, true).locked, "the flag of a white check does not unlock it")
	sk.set_value("authority", 3)
	m.ui.close()
	await _run(m, d, "checks")
	expect(not m.ui.is_locked(0) and m.ui.is_locked(1), "a white check is still locked after the skill rose")
	await _picked(m, 0)
	expect(sk.rolls[white].attempts == 2, "a white check was not made again after the skill rose")
	# a result survives the save file
	var again := Skills.new()
	again.load_defs("data/skills.json")
	again.from_dict(JSON.parse_string(JSON.stringify(sk.to_dict())))
	expect(not again.roll(red, "authority", 18, "red").fresh and again.roll(red, "authority", 18, "red").total == kept.total, "a roll was lost in the save")
	m.ui.close()

	# the journal follows the story's tags, also on a line without text
	await _run(m, d, "journal_demo")
	expect(m.journal.has("test_task") and "Find the rider" in m.journal.entries.test_task.text, "journal: the task was not opened")
	await _picked(m, 0)
	expect("sleeps in the tower" in m.journal.entries.test_task.text and not m.journal.is_done("test_task"), "journal: the text was not replaced")
	await _picked(m, 0)
	expect(m.journal.is_done("test_task"), "journal: the task was not closed")
	m.ui.close()

	# skill_value and skill_add are what the story sees
	sk.set_value("logic", 3)
	var v := await _run(m, d, "values")
	expect("Dull" in v and sk.value("logic") == 4, "skill_value / skill_add did not reach the skills")
	m.ui.close()

	d.queue_free()
	sk.from_dict(saved.skills)
	m.journal.from_dict(saved.journal)


## The sheet and the journal open from their keys, show the state, and keep the column quiet.
func _panels() -> void:
	var m := main_node()
	m.journal.update("panel_task", "Count the spears.")
	_key(KEY_C)
	await _frames(2)
	expect(m.sheet_ui.is_open() and m.sheet_ui.mode == "sheet" and m.ui.suspended, "C did not open the character sheet")
	expect(m.sheet_ui._rows[0].value.text == str(m.skills.value(m.skills.defs[0].id)), "the sheet does not show the skill value")
	_key(KEY_J)
	await _frames(2)
	expect(m.sheet_ui.mode == "journal" and "Count the spears" in m.sheet_ui.journal_text.text, "J did not switch to the journal")
	_key(KEY_ESCAPE)
	await _frames(2)
	expect(not m.sheet_ui.is_open() and not m.ui.suspended, "Escape did not close the journal")
	m.journal.entries.erase("panel_task")


func _key(code: int) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.keycode = code
		e.pressed = down
		Input.parse_input_event(e)


# ---------- story, dialogue, hotspots ----------

func _story_and_dialogue() -> void:
	var m = main_node()
	expect(m.story.ok(), "the Ink story did not load (run Godot --headless --path game --import once)")
	if not m.story.ok():
		return
	for ext in ["give_item", "take_item", "has_item", "set_flag", "get_flag", "play_line", "roll", "skill_value", "skill_add"]:
		expect(m.story.ink._externals.has(ext), "external %s is not bound" % ext)
	# a conversation: the greeting is voiced by its clip, a choice advances to the next knot
	var marl = m.npc_by_id("marl")
	expect(marl != null, "Marl is not in the courtyard")
	if marl == null:
		return
	marl.talk()
	# skip the voiced lines as a player can (headless frames run faster than the clips)
	expect(await _until(func(): m.dialogue.skip(); return m.ui.option.visible and m.ui.choices.size() == 5), "Marl's greeting did not offer 5 responses")
	expect(m.quest.flag("met_marl"), "the story variable met_marl did not reach main.quest")
	m.ui._pick(0)
	expect(await _until(func(): m.dialogue.skip(); return "Thirty-one winters" in m.ui.log_text.text), "choosing 'Who are you?' did not advance")
	expect("Sergeant Marl" in m.ui.log_text.text, "Marl's second line is not in the log")
	m.ui.close()
	# a hotspot with a look knot runs it; one without shows its static text
	var bell: Dictionary = m.data.hotspots.filter(func(h): return h.id == "bell")[0]
	expect(m.dialogue.has_look("bell"), "the story has no look_bell knot")
	m.interaction.pending = bell
	m.interaction._on_arrived()
	expect(await _until(func(): return m.quest.flag("bell_looked")), "look_bell did not set bell_looked")
	expect(await _until(func(): return m.ui.option.visible), "look_bell did not end in its [Leave.]")
	m.ui.close()
	var gate: Dictionary = m.data.hotspots.filter(func(h): return not m.dialogue.has_look(h.id))[0]
	m.interaction.pending = gate
	m.interaction._on_arrived()
	expect(gate.text.left(20) in m.ui.log_text.text, "a hotspot without a look knot lost its static text")
	m.ui.close()
	# the pointer
	var a := Cursor.make(false)
	var b := Cursor.make(true)
	var inked := 0
	for p in Rect2i(2, 33, 8, 8).get_area():
		inked += 1 if a.get_pixel(2 + p % 8, 33 + p / 8).a > 0.5 else 0
	expect(inked > 8 and a.get_pixel(41, 41).a < 0.1, "the cursor is not drawn around its nib")
	expect(a.get_data() != b.get_data(), "the hover cursor equals the plain one")


# ---------- pad ----------

func _joy_axis(axis: int, value: float) -> void:
	var e := InputEventJoypadMotion.new()
	e.axis = axis
	e.axis_value = value
	Input.parse_input_event(e)


func _joy_button(button: int, pressed: bool) -> void:
	var e := InputEventJoypadButton.new()
	e.button_index = button
	e.pressed = pressed
	Input.parse_input_event(e)


func _pad() -> void:
	var m = main_node()
	m.player.global_position = m.nav.nav_point(Vector3(-2.0, 0.0, 2.2))
	var before: Vector3 = m.player.global_position
	_joy_axis(JOY_AXIS_LEFT_Y, -1.0)
	await tree.create_timer(0.8).timeout
	expect(m.pad.driving and m.pad.active, "the left stick does not walk the figure")
	var moved: Vector3 = m.player.global_position - before
	expect(moved.length() > 0.5 and moved.z < -0.3, "stick up did not walk up the screen (moved %s)" % moved)
	_joy_axis(JOY_AXIS_LEFT_Y, 0.0)
	await tree.create_timer(0.15).timeout
	expect(not m.pad.driving and not m.player.walking, "the figure keeps walking after the stick is released")
	_joy_button(JOY_BUTTON_DPAD_RIGHT, true)
	_joy_button(JOY_BUTTON_DPAD_RIGHT, false)
	await _frames(3)
	var first = m.interaction.selected
	expect(first != null and m.interaction.hovered == first, "the D-pad did not select the nearest thing")
	_joy_button(JOY_BUTTON_DPAD_RIGHT, true)
	_joy_button(JOY_BUTTON_DPAD_RIGHT, false)
	await _frames(3)
	expect(m.interaction.selected != null and not m.pad._same(m.interaction.selected, first), "the D-pad did not move on to another thing")
	_joy_button(JOY_BUTTON_A, true)
	_joy_button(JOY_BUTTON_A, false)
	await _frames(3)
	expect(m.interaction.pending != null or m.ui.is_open(), "A did not interact with the selection")
	m.player.stop()
	m.interaction.pending = null
	m.ui.close()
	m.pad.use_pad(false)
	m.interaction.set_selected(null)
	await _frames(2)


# ---------- save and load ----------

func _save_round_trip() -> void:
	var m = main_node()
	var at: Vector3 = m.nav.nav_point(Vector3(3.0, 0.0, 3.0))
	m.player.global_position = at
	m.inventory.add("tally_stick")
	m.quest.set_flag("check_flag", 7)
	m.quest.set_flag("bell_looked", true)
	m.skills.set_value("logic", 5)
	var key := Dialogue.check_key("save", "logic", 9, "red")
	var rolled: Dictionary = m.skills.roll(key, "logic", 9, "red")
	m.journal.update("open_task", "Look in the hay.")
	m.journal.update("closed_task", "Ask the cook.")
	m.journal.finish("closed_task")
	expect(m.session.save(), "the save could not be written")
	m.player.global_position = m.nav.nav_point(Vector3(-5.0, 0.0, 4.0))
	m.inventory.remove("tally_stick")
	m.quest.set_flag("check_flag", 0)
	m.quest.set_flag("bell_looked", false)
	m.skills.set_value("logic", 1)
	m.skills.rolls.clear()
	m.journal.entries.clear()
	expect(m.session.load_save(), "the save could not be read back")
	var n = await _next_main(m)
	expect(n != null, "loading did not rebuild the world")
	if n == null:
		return
	expect(n.player.global_position.distance_to(at) < 0.2, "the position did not come back (%s, saved %s)" % [n.player.global_position, at])
	expect(n.inventory.has("tally_stick"), "the satchel did not come back")
	expect(n.quest.get_flag("check_flag") == 7, "the quest flag did not come back")
	expect(n.quest.flag("bell_looked"), "the story variable did not come back")
	expect(not n.rig.in_intro(), "a loaded world replays the intro")
	expect(n.skills.value("logic") == 5, "the skill values did not come back")
	var back: Dictionary = n.skills.roll(key, "logic", 9, "red")
	expect(not back.fresh and back.total == rolled.total and back.dice == rolled.dice, "a loaded game rolled a made check again")
	expect(n.journal.entries.get("open_task", {}).get("text") == "Look in the hay." and not n.journal.is_done("open_task") and n.journal.is_done("closed_task"), "the journal did not come back")


# ---------- locations ----------

func _locations() -> void:
	var m = main_node()
	expect(not m.session.travel("nowhere"), "travel to a location without an export did not fail")
	expect(not m.session.traveling, "a failed travel left the session travelling")
	# people stand where their data says, or at their fallback while the location has no export
	var fallback := {location = "courtyard", position = [1, 0, 1]}
	var unbuilt := {id = "t", name = "T", location = "unbuilt_home", position = [0, 0, 0], fallback = fallback}
	expect(m._placed(unbuilt).get("position") == [1, 0, 1], "a person with an unbuilt home did not take the fallback place")
	expect(m._placed({id = "t", location = "unbuilt_home"}).is_empty(), "a person of another location stands in the courtyard")
	# a location that has an export, with the courtyard's data standing in for it
	Locations.overrides["annex"] = "data/scene.json"
	expect(m._placed({id = "t", location = "annex", fallback = fallback}).is_empty(), "a person whose home is built still takes the fallback place")
	Locations.overrides["cookhouse"] = "data/scene.json"
	m.inventory.add("tally_stick")
	m.quest.set_flag("check_flag", 7)
	expect(m.session.travel("cookhouse", "cookhouse"), "travel to a location with an export failed")
	var n = await _next_main(m)
	expect(n != null and n.session.location == "cookhouse", "the new location was not built")
	if n == null:
		return
	expect(n.npc_by_id("marl") == null and n.npc_by_id("hedda") != null, "the cookhouse does not hold Hedda alone")
	expect(n.inventory.has("tally_stick") and n.quest.get_flag("check_flag") == 7, "the state did not travel")
	expect(n.session.visited.has("courtyard") and n.session.visited.has("cookhouse"), "visited places were not kept")
	expect(FileAccess.file_exists(scratch), "no autosave after a change of location")
	await _frames(60)
	# back out: the courtyard's cookhouse door leads here, so the figure stands at it
	expect(n.session.travel("courtyard", "door"), "travel back to the courtyard failed")
	var back = await _next_main(n)
	expect(back != null and back.session.location == "courtyard", "the courtyard was not rebuilt")
	if back == null:
		return
	var door: Vector3 = back.nav.exits.filter(func(e): return e.target == "cookhouse")[0].pos
	expect(back.player.global_position.distance_to(door) < 2.5, "the figure did not arrive at the cookhouse door (%s, door %s)" % [back.player.global_position, door])
	expect(back.npc_by_id("marl") != null, "Marl is not back in the courtyard")


## The main node that replaces `old` after a load or a change of location.
func _next_main(old: Node) -> Node:
	var id := old.get_instance_id()
	await _until(func(): return not is_instance_id_valid(id) and main_node() != null and main_node().session.placed, 600)
	return main_node()
