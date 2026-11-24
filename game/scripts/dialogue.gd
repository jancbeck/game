## Plays the story for the player: a conversation with a person (knot talk_<id>) or the text of
## an object the player examines (knot look_<hotspot id>), in the dialogue column of ui.gd.
##
## The story is run ahead to its next choice (or its end), and what it said is played back as a
## timeline: each line is logged when the one before has been spoken, a voiced line plays its clip
## through the speaker's figure (npc.gd, which also drives the talking portrait), and the responses
## appear after the last line. Confirm skips the line being spoken.
##
## Tags: `# speaker:<npc id>` says who speaks (default: the person talked to; narration at an
## object; `narrator` forces narration), `# line:<clip id>` voices the line with
## assets/npcs/<speaker>/<clip id>.wav.
##
## The story calls the game through the EXTERNALs bound in setup(): give_item, take_item, has_item,
## set_flag, get_flag, play_line.
extends Node

const BEAT_S := 0.25         # pause after a line without a voice

var main
var story
var active := false
var _speaker := ""           # the person talked to; "" at an object
var _narrator := ""          # name above narration: the object's, or none in a conversation
var _timeline: Array = []
var _choices: Array = []
var _hold := 0.0
var _voice = null            # npc.gd whose clip is playing


func setup(m, s) -> void:
	main = m
	story = s
	main.ui.closed.connect(_on_closed)
	if story.ok():
		story.bind("give_item", self, "ext_give_item")
		story.bind("take_item", self, "ext_take_item")
		story.bind("has_item", self, "ext_has_item", true)
		story.bind("set_flag", self, "ext_set_flag")
		story.bind("get_flag", self, "ext_get_flag", true)
		story.bind("play_line", self, "ext_play_line")


func has_look(hotspot_id: String) -> bool:
	return story.has_knot("look_" + hotspot_id)


func has_talk(npc) -> bool:
	return story.has_knot(_talk_knot(npc))


func _talk_knot(npc) -> String:
	return npc.def.get("knot", "talk_" + npc.def.id)


func begin_look(hotspot: Dictionary) -> void:
	_begin("look_" + hotspot.id, "", hotspot.name)


func begin_talk(npc) -> void:
	_begin(_talk_knot(npc), npc.def.id, "")


func _begin(knot: String, speaker: String, narrator: String) -> void:
	active = true
	_speaker = speaker
	_narrator = narrator
	_timeline.clear()
	_hold = 0.0
	main.ui.set_options_visible(false)
	story.goto(knot)
	_pump()


## Runs the story to its next choice or its end, queueing everything it says.
func _pump() -> void:
	while story.can_continue():
		var line: Dictionary = story.next_line()
		if line.text != "":
			_timeline.append({kind = "line", text = line.text, tags = line.tags})
	_choices = story.choices()
	_timeline.append({kind = "options"})


func _process(delta: float) -> void:
	if not active or _timeline.is_empty():
		return
	var next_is_options: bool = _timeline[0].kind == "options"
	if not next_is_options:
		if _hold > 0.0:
			_hold -= delta
			return
		if _voice != null and _voice.is_speaking():
			return
	_play(_timeline.pop_front())


func _play(e: Dictionary) -> void:
	match e.kind:
		"line":
			var who: String = e.tags.get("speaker", _speaker)
			var narration: bool = who == "" or who == "narrator"
			main.ui.say(_narrator if narration else main.npc_name(who), e.text)
			_voice = null
			if not narration and e.tags.has("line"):
				_start_voice(who, e.tags.line)
			if _voice == null:
				_hold = BEAT_S
		"voice":
			_start_voice(e.speaker, e.clip)
		"toast":
			main.inventory_ui.toast(e.text)
		"options":
			main.ui.set_options(_choices, _choose)
			main.ui.set_options_visible(true)


func _start_voice(who: String, clip: String) -> void:
	var npc = main.npc_by_id(who)
	_voice = npc if npc != null and npc.speak(clip) else null


## True while lines are still to come, before the responses; confirm skips to the next one.
func waiting() -> bool:
	return active and _timeline.any(func(e): return e.kind != "options")


func skip() -> void:
	if _voice != null:
		_voice.stop_speaking()
	_hold = 0.0


func _choose(i: int) -> void:
	skip()    # an answer cuts off the line still being spoken
	var label: String = _choices[i]
	if not label.begins_with("["):    # spoken choices go into the log; [Leave.] and the like do not
		main.ui.say("You", label)
	main.ui.set_options_visible(false)
	story.choose(i)
	_pump()


func _on_closed() -> void:
	active = false
	_timeline.clear()
	_voice = null
	_hold = 0.0


# ---------- what the story can call ----------

func _note(text: String) -> void:
	if active:
		_timeline.append({kind = "toast", text = text})
	else:
		main.inventory_ui.toast(text)


func ext_give_item(id: String) -> void:
	if main.inventory.add(id):
		_note("Taken: %s" % main.inventory.item_name(id))


func ext_take_item(id: String) -> void:
	var name: String = main.inventory.item_name(id)
	if main.inventory.remove(id):
		_note("Gone from your satchel: %s" % name)


func ext_has_item(id: String) -> bool:
	return main.inventory.has(id)


func ext_set_flag(name: String, value) -> void:
	main.quest.set_flag(name, value)


func ext_get_flag(name: String):
	return main.quest.get_flag(name)


func ext_play_line(who: String, clip: String) -> void:
	if active:
		_timeline.append({kind = "voice", speaker = who, clip = clip})
	else:
		_start_voice(who, clip)
