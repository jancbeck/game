## Check run for a location's play space: every hotspot's stand point (is it on the walk mesh, can
## the figure reach it), the figure standing at each one, the outline of all hotspots, one walk
## and one look at an object.
##   Godot --path game --audio-driver Dummy -- --start=<location> --no-intro --place-check
## Writes game/shots/place/*.png.
extends Node

var main: Node
var out_dir: String


func _ready() -> void:
	main = get_parent()
	out_dir = ProjectSettings.globalize_path("res://shots/place")
	DirAccess.make_dir_recursive_absolute(out_dir)
	_run.call_deferred()


## A screenshot; skipped when macOS has stopped drawing the window (another window covers it).
func _shot(name: String) -> void:
	for i in 3:
		await get_tree().process_frame
	var drawn := [false]
	RenderingServer.frame_post_draw.connect(func(): drawn[0] = true, CONNECT_ONE_SHOT)
	var t0 := Time.get_ticks_msec()
	while not drawn[0] and Time.get_ticks_msec() - t0 < 3000:
		await get_tree().process_frame
	if not drawn[0]:
		print("no shot of %s: the window is not drawn (covered by another window?)" % name)
		return
	get_viewport().get_texture().get_image().save_png(out_dir.path_join(name + ".png"))


func _run() -> void:
	await get_tree().create_timer(2.0).timeout
	var player = main.player
	var start: Vector3 = main.nav.nav_point(player.global_position)
	print("start %s, on the walk mesh at %s" % [player.global_position, start])
	main.interaction.set_tab(true)
	await _shot("outline")
	main.interaction.set_tab(false)
	var bad := 0
	for h in main.data.hotspots:
		var stand := Vector3(h.stand[0], h.stand[1], h.stand[2])
		var on_mesh: Vector3 = main.nav.nav_point(stand)
		var off := Vector2(on_mesh.x - stand.x, on_mesh.z - stand.z).length()
		var ok: bool = main.nav.reachable(start, on_mesh) and off < 0.6
		bad += 0 if ok else 1
		print("%-11s stand %.2f m from the walk mesh, %s" % [h.id, off, "reachable" if ok else "NOT REACHABLE"])
		player.global_position = on_mesh
		player.face(Vector3(h.position[0], h.position[1], h.position[2]))
		await _shot("stand_" + String(h.id))
	print("%d of %d stand points fail" % [bad, main.data.hotspots.size()])
	player.global_position = start
	var first: Dictionary = main.data.hotspots[0]
	var px: Vector2 = main.screen_of(Vector3(first.volume.center[0], first.volume.center[1], first.volume.center[2]))
	main.click(px, true)
	await get_tree().create_timer(2.0).timeout
	await _shot("walking")
	var t0 := Time.get_ticks_msec()
	while player.walking and Time.get_ticks_msec() - t0 < 40000:
		await get_tree().process_frame
	await get_tree().create_timer(2.5).timeout
	await _shot("look")
	get_tree().quit()
