## A person in the courtyard you can talk to: a figure on the walk, and a conversation from a
## data file (data/npcs/<id>.json) with a talking portrait for every line.
##
## Each line has a voice take (assets/npcs/<id>/<line>.wav) and a talking-head clip from
## InfiniteTalk, stored as a frame sequence (assets/npcs/<id>/<line>/0001.jpg ...), because
## Godot plays only Theora video. Between lines, while the player reads the responses, the
## portrait plays a listening loop (assets/npcs/<id>/idle/): InfiniteTalk on a silent track.
extends Node3D

const SceneData := preload("res://scripts/scene_data.gd")
const HIT_HALF_WIDTH_M := 0.35

var main
var def: Dictionary
var figure: Node3D
var voice: AudioStreamPlayer
var node_id := ""
var _frames: Array[Texture2D] = []
var _clip_t := -1.0
var _idle: Texture2D
var _idle_frames: Array[Texture2D] = []
var _idle_t := 0.0
var _t := 0.0


func setup(m, path: String) -> void:
	main = m
	def = JSON.parse_string(FileAccess.get_file_as_string(path))
	name = def.id
	figure = preload("res://scripts/player.gd").new()
	for k in def.get("palette", {}):
		figure.palette[k] = Color(def.palette[k][0], def.palette[k][1], def.palette[k][2])
	figure.nav = main.nav
	add_child(figure)
	figure.global_position = SceneData.v3(def.position)
	figure.face(SceneData.v3(def.face))
	voice = AudioStreamPlayer.new()
	voice.bus = "Master"
	add_child(voice)
	_idle = _texture(def.portrait)
	main.ui.closed.connect(func():
		voice.stop()
		_clip_t = -1.0)


func display_name() -> String:
	return def.name


func stand_point() -> Vector3:
	return SceneData.v3(def.stand)


func head() -> Vector3:
	return figure.global_position + Vector3(0, 1.7, 0)


## True when screen px falls on the figure (a box from the feet to the top of the head).
func hit(px: Vector2) -> bool:
	var feet: Vector2 = main.screen_of(figure.global_position)
	var top: Vector2 = main.screen_of(figure.global_position + Vector3(0, 1.85, 0))
	var half: float = (main.screen_of(figure.global_position + main.cam.global_basis.x * HIT_HALF_WIDTH_M) - feet).length()
	return px.x > feet.x - half and px.x < feet.x + half and px.y > top.y and px.y < feet.y + 4.0


func talk() -> void:
	if _idle_frames.is_empty():
		_idle_frames = _sequence("%s/idle" % def.assets)
	figure.face(main.player.global_position)
	main.player.face(figure.global_position)
	main.ui.begin_conversation(_idle)
	_go(def.start)


func _go(id) -> void:
	if id == null or not def.nodes.has(id):
		end()
		return
	node_id = id
	var n: Dictionary = def.nodes[id]
	main.ui.say(def.name, n.text)
	var labels: Array = []
	for o in n.options:
		labels.append(o[0])
	main.ui.set_options(labels, _choose)
	_play(n.line)


func _choose(i: int) -> void:
	var n: Dictionary = def.nodes[node_id]
	var o: Array = n.options[i]
	if not o[0].begins_with("["):    # spoken choices go into the log; [Leave.] and the like do not
		main.ui.say("You", o[0])
	_go(o[1] if o.size() > 1 else null)


func end() -> void:
	voice.stop()
	_frames.clear()
	_clip_t = -1.0
	main.ui.close()


func _play(line: String) -> void:
	var dir := "%s/%s" % [def.assets, line]
	voice.stream = AudioStreamWAV.load_from_file(SceneData.abs_path(dir + ".wav"))
	_frames = _sequence(dir)
	voice.play()
	_clip_t = 0.0


func _process(delta: float) -> void:
	_t += delta
	if figure and not figure.walking:
		# breathing: a slow rise of the shoulders
		figure.scale = Vector3(1.0, 1.0 + 0.006 * sin(_t * 1.6), 1.0)
	if not main.ui.is_open() or not main.interaction.talking_npc == self:
		return
	if _clip_t >= 0.0:
		_clip_t += delta
		var k := int(_clip_t * float(def.fps))
		if k < _frames.size():
			main.ui.set_portrait(_frames[k])
			return
		_clip_t = -1.0
		_idle_t = 0.0
	# listening between lines
	if _idle_frames.is_empty():
		main.ui.set_portrait(_idle)
		return
	_idle_t += delta
	main.ui.set_portrait(_idle_frames[int(_idle_t * float(def.fps)) % _idle_frames.size()])


func _sequence(dir: String) -> Array[Texture2D]:
	var out: Array[Texture2D] = []
	var i := 1
	while FileAccess.file_exists(SceneData.res("%s/%04d.jpg" % [dir, i])):
		out.append(_texture("%s/%04d.jpg" % [dir, i]))
		i += 1
	return out


func _texture(path: String) -> Texture2D:
	var img := Image.load_from_file(SceneData.abs_path(path))
	return ImageTexture.create_from_image(img) if img else null
