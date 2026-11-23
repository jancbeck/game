## Scripted check run: measures the view transform against reference.png and the frame time, and
## saves check frames over time, on the stairs, on the gallows deck, at an exit, with a crow in
## flight and with the dialogue panel.
##
##   Godot --path game --resolution 2560x1440 -- --capture [--checks]
##
## --checks stops after the reference comparisons and the frame time.
##
## Writes game/shots/*.png and prints a report. Needs a window (headless has no renderer).
extends Node

const SceneData := preload("res://scripts/scene_data.gd")

var main: Node
var out_dir: String


func _ready() -> void:
	main = get_parent()
	out_dir = ProjectSettings.globalize_path("res://shots")
	DirAccess.make_dir_recursive_absolute(out_dir)
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw


func _grab() -> Image:
	await _frames(3)
	return get_viewport().get_texture().get_image()


func _shot(name: String) -> void:
	var img := await _grab()
	img.save_png(out_dir.path_join(name + ".png"))
	print("shot ", name, " ", img.get_size())


func _at_clock(t: float) -> void:
	main.paused_clock = true
	main.clock = t


func _run() -> void:
	await _frames(4)
	while not main.nav.ready_map():
		await get_tree().physics_frame
	await get_tree().physics_frame
	var win := get_window().size
	print("window %s, world viewport %s, frame %s" % [win, main.view.sv.size, main.view.frame])
	for h in main.data.hotspots:
		var s := SceneData.v3(h.stand)
		var snapped: Vector3 = main.nav.nav_point(s)
		print("stand %-12s offset %.2f m" % [h.id, Vector2(snapped.x - s.x, snapped.z - s.z).length()])
	var head: Vector2 = main.screen_of(Vector3(-2, 1.8, 2.2))
	var feet: Vector2 = main.screen_of(Vector3(-2, 0, 2.2))
	print("figure 1.8 m = %.1f frame px" % (feet.y - head.y))

	main.view.set_post(false)
	await _tonemap_check("reference", "tonemap")
	main.view.set_post(true)
	await _tonemap_check("reference_post", "post")
	await _frame_time()
	if "--checks" in OS.get_cmdline_user_args():
		get_tree().quit()
		return

	# motion over time: the same frame at five clock times
	main.player.global_position = Vector3(0.6, 0.0, 0.9)
	main.player.face(Vector3(1.0, 0.0, -0.55))
	for t in [20.0, 20.15, 20.3, 21.0, 23.5]:
		_at_clock(t)
		await _shot("t%05.2f" % t)
	main.paused_clock = false

	# walk up the wall stair to the NW tower landing, then onto the gallows deck
	Engine.time_scale = 4.0
	await _walk_and_shoot(Vector3(-9.8, 6.0, -2.1), "stair", 0.8)
	main.player.global_position = Vector3(3.0, 0.0, 2.5)
	await _walk_and_shoot(Vector3(5.6, 1.6, 1.2), "gallows", 0.6)
	Engine.time_scale = 1.0

	# overlay of walkable space
	main.overlay.visible = true
	await _shot("overlay")
	main.overlay.visible = false

	# crows: walk at a low crow, catch it in flight
	await _crow_flight()

	# exit: walk into the cookhouse door
	var cook = main.nav.exits.filter(func(e): return e.id == "cookhouse")
	if not cook.is_empty():
		main.player.global_position = main.nav.nav_point(cook[0].pos + Vector3(0, 0, 2.5))
		main.player.walk_to(main.nav.nav_point(cook[0].pos))
		var t := 0.0
		while not main.ui.busy and t < 10.0:
			await get_tree().process_frame
			t += get_process_delta_time()
		await get_tree().create_timer(1.2).timeout
		await _shot("exit_card")
		while main.ui.busy:
			await get_tree().process_frame
		await _shot("exit_back")
		print("exit taken: %s, figure back at %s" % [t < 10.0, main.player.global_position])

	# hover the bell and the gate exit, then click the well and walk there
	main.player.global_position = Vector3(-2.0, 0.0, 2.2)
	var bell = main.data.hotspots.filter(func(h): return h.id == "bell")[0]
	main.update_hover(main.screen_of(SceneData.v3(bell.position)))
	print("hover at bell: ", main.hovered.name if main.hovered else "nothing")
	await _shot("hover_bell")
	var gate_exit = main.nav.exits.filter(func(e): return e.id == "gate_out")
	if not gate_exit.is_empty():
		main.update_hover(main.screen_of(gate_exit[0].pos + Vector3(0, 1.0, 0)))
		print("hover at the gate exit: ", main.hovered.get("label") if main.hovered else "nothing")
	var well = main.data.hotspots.filter(func(h): return h.id == "well")[0]
	main.update_hover(Vector2(-100, -100))
	Engine.time_scale = 4.0
	main.click(main.screen_of(SceneData.v3(well.volume.center)))
	var tw := 0.0
	while not main.ui.is_open() and tw < 60.0:
		await get_tree().process_frame
		tw += get_process_delta_time()
	Engine.time_scale = 1.0
	print("dialogue open: ", main.ui.is_open())
	await _shot("dialogue_well")
	main.ui.close()
	get_tree().quit()


func _walk_and_shoot(goal: Vector3, name: String, mid_frac: float) -> void:
	var target: Vector3 = main.nav.nav_point(goal)
	var ok: bool = main.player.walk_to(target)
	var path: PackedVector3Array = main.player._path
	var top := -INF
	for p in path:
		top = maxf(top, p.y)
	print("%s: path %s, %d points, highest %.2f m, goal %.2f m" % [name, ok, path.size(), top, target.y])
	if not ok:
		return
	var length := 0.0
	for i in range(1, path.size()):
		length += Vector2(path[i].x - path[i - 1].x, path[i].z - path[i - 1].z).length()
	var t_mid: float = length * mid_frac / main.player.SPEED
	await get_tree().create_timer(t_mid, true, false, false).timeout
	print("%s: mid-walk at %s" % [name, main.player.global_position])
	await _shot(name + "_climbing")
	var t := 0.0
	while main.player.walking and t < 60.0:
		await get_tree().process_frame
		t += get_process_delta_time()
	print("%s: arrived at %s" % [name, main.player.global_position])
	await _shot(name + "_top")


func _crow_flight() -> void:
	var near = null
	for c in main.crows.crows:
		if not c.flying and c.perch.pos.y < 2.5:
			near = c
			break
	if near == null:
		near = main.crows.crows[0]
	var p: Vector3 = near.perch.pos
	main.player.global_position = main.nav.nav_point(p + Vector3(4.5, 0, 0))
	await _shot("crow_before")
	main.player.global_position = main.nav.nav_point(p + Vector3(1.5, 0, 0.5))
	await get_tree().create_timer(0.7).timeout
	print("crow %s flying: %s, at %s" % [near.name, near.flying, near.global_position])
	await _shot("crow_flight")
	await get_tree().create_timer(4.0).timeout
	print("crow %s landed on %s: %s" % [near.name, near.perch.id, not near.flying])
	await _shot("crow_landed")


## Every group at intensity 1, nothing live on top: the screen must match reference.png without
## the post and reference_post.png with it.
func _tonemap_check(key: String, tag: String) -> void:
	var ref_path = main.data.scene.layers.get(key)
	if ref_path == null:
		return
	main.compositor.frozen = true
	main.set_rain(false)
	main.flipbooks.visible = false
	main.crows.visible = false
	main.player.visible = false
	var img := await _grab()
	img.convert(Image.FORMAT_RGB8)
	var ref := SceneData.image(ref_path)
	ref.convert(Image.FORMAT_RGB8)
	if ref.get_size() != img.get_size():
		print("tonemap check: screen %s, reference %s (rescaled, adds resampling error)" % [img.get_size(), ref.get_size()])
		ref.resize(img.get_width(), img.get_height(), Image.INTERPOLATE_CUBIC)
	var hist := PackedInt32Array()
	hist.resize(256)
	var total := 0.0
	var n := 0
	var worst := 0
	var diff := Image.create(img.get_width() / 2, img.get_height() / 2, false, Image.FORMAT_RGB8)
	for y in range(0, img.get_height(), 2):
		for x in range(0, img.get_width(), 2):
			var a := img.get_pixel(x, y)
			var b := ref.get_pixel(x, y)
			var e := maxi(maxi(absi(a.r8 - b.r8), absi(a.g8 - b.g8)), absi(a.b8 - b.b8))
			total += (absi(a.r8 - b.r8) + absi(a.g8 - b.g8) + absi(a.b8 - b.b8)) / 3.0
			hist[e] += 1
			worst = maxi(worst, e)
			n += 1
			diff.set_pixel(x / 2, y / 2, Color8(mini(255, e * 32), mini(255, e * 32), mini(255, e * 32)))
	var p99 := 0
	var acc := 0
	for i in 256:
		acc += hist[i]
		if acc >= n * 0.99:
			p99 = i
			break
	var within1 := float(hist[0] + hist[1]) / n * 100.0
	print("%s check vs %s: mean |error| %.3f, p99 %d, max %d code values (8-bit); %.1f%% of pixels within 1" % [tag, ref_path.get_file(), total / n, p99, worst, within1])
	diff.save_png(out_dir.path_join(tag + "_diff_x32.png"))
	img.save_png(out_dir.path_join(tag + "_screen.png"))
	main.compositor.frozen = false
	main.set_rain(true)
	main.flipbooks.visible = true
	main.crows.visible = true
	main.player.visible = true


func _frame_time() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await _frames(30)
	var times := []
	var n := 240
	var last := Time.get_ticks_usec()
	for i in n:
		await RenderingServer.frame_post_draw
		var now := Time.get_ticks_usec()
		times.append((now - last) / 1000.0)
		last = now
	times.sort()
	var mean := 0.0
	for x in times:
		mean += x
	mean /= n
	print("frame time at %s over %d frames: median %.2f ms, best %.2f ms, mean %.2f ms, p95 %.2f ms" % [
		main.view.sv.size, n, times[n / 2], times[0], mean, times[int(n * 0.95)]])
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED)
