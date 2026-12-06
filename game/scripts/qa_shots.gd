## Frames for the QA pass of a painted location (scripts/painted_qa.py): the figure on every probe.
##   Godot --path game --audio-driver Dummy -- --start=<location> --no-intro --raw --qa-shots=<probes.json>
## probes.json is a list of {id, pos [x, y, z], hour}, sorted by hour. For each one the hour is set, the
## figure is put on the point without walking, the view jumps to it at zoom 2, and the frame is saved to
## game/shots/qa/<id>.jpg; at.json holds where the figure is in each frame. The crowd is hidden: it would stand in front of what the frame is for. The window stays on top of all
## others for the run, because macOS does not draw a covered window.
extends Node

const ZOOM := 2.0
const HOUR_SETTLE_S := 3.0      # a plate loads on a thread and lamps fade in over 1.6 s

var main: Node
var out_dir: String


func _ready() -> void:
	main = get_parent()
	out_dir = ProjectSettings.globalize_path("res://shots/qa")
	DirAccess.make_dir_recursive_absolute(out_dir)
	_run.call_deferred()


func _run() -> void:
	var file := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-shots="):
			file = arg.substr(11)
	var probes = JSON.parse_string(FileAccess.get_file_as_string(file))
	if not probes is Array:
		push_error("qa-shots: %s is not a list of probes" % file)
		get_tree().quit(1)
		return
	get_window().always_on_top = true      # macOS stops drawing a window that another one covers
	await get_tree().create_timer(2.0).timeout
	if main.crowd != null:
		main.crowd.visible = false
	var hour := -1.0
	var saved := 0
	var where := {}
	for p in probes:
		if float(p.hour) != hour:
			hour = float(p.hour)
			main.compositor.set_hour(hour)
			await get_tree().create_timer(HOUR_SETTLE_S).timeout
		var pos := Vector3(p.pos[0], p.pos[1], p.pos[2])
		main.player.stop()
		main.player.global_position = pos
		var mid: Vector3 = pos + Vector3(0.0, 0.9 * main.player.size, 0.0)
		for i in 12:                      # the view and the figure's light follow over a few frames
			main.rig.set_view(main.rig.frame_px_of(mid), ZOOM)
			await get_tree().process_frame
		var drawn := [false]
		RenderingServer.frame_post_draw.connect(func(): drawn[0] = true, CONNECT_ONE_SHOT)
		var t0 := Time.get_ticks_msec()
		while not drawn[0] and Time.get_ticks_msec() - t0 < 10000:
			if Time.get_ticks_msec() - t0 > 2000:
				DisplayServer.window_move_to_foreground()
			await get_tree().process_frame
		if not drawn[0]:
			print("qa-shots: no frame of %s: the window is not drawn (covered by another window?)" % p.id)
			continue
		get_viewport().get_texture().get_image().save_jpg(out_dir.path_join(String(p.id) + ".jpg"), 0.93)
		var at: Vector2 = main.screen_of(mid) / get_viewport().get_visible_rect().size
		where[String(p.id)] = [at.x, at.y]
		saved += 1
	FileAccess.open(out_dir.path_join("at.json"), FileAccess.WRITE).store_string(JSON.stringify(where))
	print("qa-shots: %d of %d frames" % [saved, probes.size()])
	get_tree().quit(0 if saved == probes.size() else 1)
