## Scripted check run: places the figure at test spots, hovers and clicks hotspots, saves frames.
##
##   Godot --path game -- --capture
##
## Writes game/shots/*.png and prints a short report (navmesh, stand points, figure height in px).
extends Node

var main: Node3D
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


func _shot(name: String) -> void:
	await _frames(3)
	var img := get_viewport().get_texture().get_image()
	img.save_png(out_dir.path_join(name + ".png"))
	print("shot ", name, " ", img.get_size())


func _place(blender_xy: Vector2, facing_deg := 0.0) -> void:
	# plan coordinates (x east, y north) -> Godot (x, 0, -y)
	main.player.stop()
	main.player.global_position = Vector3(blender_xy.x, 0.0, -blender_xy.y)
	main.player.rotation.y = deg_to_rad(facing_deg)


func _screen(p: Vector3) -> Vector2:
	return main.cam.unproject_position(p)


func _run() -> void:
	await _frames(4)
	var map: RID = main.get_world_3d().navigation_map
	while NavigationServer3D.map_get_iteration_id(map) == 0 or main.nav_point(Vector3(-2, 0, 2.2)) == Vector3.ZERO:
		await get_tree().physics_frame
	print("nav map cells: ", NavigationServer3D.map_get_cell_size(map))
	for h in main.hotspots:
		var s: Vector3 = main._v3(h.stand)
		var snapped: Vector3 = main.nav_point(s)
		print("stand %-12s offset %.2f m, nearest walkable plan xy (%.2f, %.2f)" % [h.id, Vector2(snapped.x - s.x, snapped.z - s.z).length(), snapped.x, -snapped.z])
	var head := _screen(Vector3(-2, 1.8, 2.2))
	var feet := _screen(Vector3(-2, 0, 2.2))
	print("figure 1.8 m = %.1f px on screen" % (feet.y - head.y))

	main.rain.visible = false
	main.overlay.visible = true
	_place(Vector2(-2.0, -2.2), 200)
	await _shot("01_overlay")
	main.overlay.visible = false

	# behind the cart, seen across it
	_place(Vector2(-0.35, -2.75), 160)
	await _shot("02_behind_cart")
	# inside the watch shelter, behind its front posts and under the eave
	_place(Vector2(1.9, 2.25), 190)
	await _shot("03_in_watch_shelter")
	# behind the well's west post and roof, and behind the gallows deck
	_place(Vector2(-5.3, -5.9), 180)
	await _shot("04_behind_well")
	_place(Vector2(5.0, 0.35), 160)
	await _shot("05_behind_gallows")
	# east of the forge, half behind the south-east curtain
	_place(Vector2(6.3, -8.3), 200)
	await _shot("05b_behind_se_wall")
	# lit by the fire basket
	_place(Vector2(0.2, -0.1), 210)
	await _shot("06_by_fire")
	# scale against the 3 m gate and the guardroom door
	_place(Vector2(-0.2, 2.4), 180)
	await _shot("07_at_gate")

	# hover the bell, then click the well and walk there
	main.rain.visible = true
	_place(Vector2(-2.0, -2.2), 0)
	var bell = main.hotspots.filter(func(h): return h.id == "bell")[0]
	var bell_px := _screen(main._v3(bell.position))
	main.update_hover(bell_px)
	print("hover at bell: ", main.hovered.name if main.hovered else "nothing")
	await _shot("08_hover_bell")
	var cart = main.hotspots.filter(func(h): return h.id == "cart")[0]
	main.update_hover(_screen(main._v3(cart.volume.center)))
	print("hover at cart: ", main.hovered.name if main.hovered else "nothing")
	await _shot("09_hover_cart")

	var well = main.hotspots.filter(func(h): return h.id == "well")[0]
	main.update_hover(Vector2(-100, -100))
	Engine.time_scale = 4.0
	main.click(_screen(main._v3(well.volume.center)))
	await get_tree().create_timer(0.6 * 4.0).timeout
	await _shot("10_walking")
	var t := 0.0
	while not main.ui.is_open() and t < 60.0:
		await get_tree().process_frame
		t += get_process_delta_time()
	Engine.time_scale = 1.0
	print("dialogue open: ", main.ui.is_open(), " player at ", main.player.global_position)
	await _shot("11_dialogue_well")
	main.ui.close()
	await _hotspot_map()
	get_tree().quit()


## Which hotspot answers the cursor at every 4th pixel, tinted over the still: checks the click
## volumes against what the still shows, including occlusion by nearer things.
func _hotspot_map() -> void:
	main.rain.visible = false
	main.player.visible = false
	await _frames(2)
	var img := get_viewport().get_texture().get_image()
	img.convert(Image.FORMAT_RGB8)
	# the still alone, to compare with assets/background.png: the pass-through must be exact
	img.save_png(out_dir.path_join("00_passthrough.png"))
	var colors := {}
	var counts := {}
	var i := 0
	for h in main.hotspots:
		colors[h.id] = Color.from_hsv(float(i) / main.hotspots.size(), 0.85, 1.0)
		counts[h.id] = 0
		i += 1
	for y in range(0, img.get_height(), 4):
		for x in range(0, img.get_width(), 4):
			var h = main.hotspot_at(Vector2(x + 2, y + 2))
			if h == null:
				continue
			counts[h.id] += 1
			for dy in 4:
				for dx in 4:
					var c := img.get_pixel(x + dx, y + dy)
					img.set_pixel(x + dx, y + dy, c.lerp(colors[h.id], 0.55))
	img.save_png(out_dir.path_join("12_hotspot_map.png"))
	for id in counts:
		print("hotspot %-12s clickable area %6d px" % [id, counts[id] * 16])
