## Check run for a location's crowd (crowd.gd). The crowd adds it itself when the command line has
## --crowd-check:
##   Godot --headless --path game --audio-driver Dummy -- --start=harbour --no-intro --raw --crowd-check
## scripts/game.py check runs it for every location with a crowd.json. It steps the crowd and the
## player by hand at 60 Hz, prints numbers and fails (exit 1) when
##   - crowd.json has a spot, routine path or lane that is off the walk mesh, too near something or in the picture
##   - any two bodies, the player's among them, overlap by more than OVERLAP_TOL
##   - a figure that moves or the player leaves the walk mesh
##   - a lane stays empty, or a lane or routine does not get anywhere
##   - the player does not reach a stand point through the crowd, or a click on a group does not end
## In a window it then measures frame times with and without the crowd.
##
## --crowd-shots (in a window, instead of --crowd-check) films everybody who works or carries something
## at noon: a strip of SHOT_FRAMES crops per person at zoom 1 and 2 in game/shots/crowd/.
extends Node

const Crowd := preload("res://scripts/crowd.gd")

const STEP := 1.0 / 60.0
const SIM_S := 180.0
const OVERLAP_TOL := 0.03          # m of body overlap that does not count
const ARRIVED_M := 3.0
const BLOCK_S := 20.0
const GROUP_END_M := 2.5           # a click on a group ends this near the group's middle
const OFF_MESH_TOL_M := 0.15
const PERF_S := 3.0
const PERF_ROUNDS := 3
const SHOT_FRAMES := 6
const SHOT_GAP_S := 0.35

var crowd: Crowd
var main
var failures: Array[String] = []
var _frames := PackedFloat32Array()
var _crowd_us := PackedFloat32Array()
var _measuring := false

var _overlaps := 0             # steps with two bodies in each other
var _worst_overlap := 0.0
var _min_gap := 9.0
var _phase := ""               # what the check does now, for the failure messages
var _off_mesh := 0             # steps with a figure that moves off the walk mesh


func _ready() -> void:
	crowd = get_parent()
	main = crowd.main
	_run.call_deferred()


func _fail(msg: String) -> void:
	if failures.size() < 40:
		print("  FAIL ", msg)
	failures.append(msg)


func _expect(ok: bool, msg: String) -> void:
	if not ok:
		_fail(msg)


func _process(delta: float) -> void:
	if _measuring:
		_frames.append(delta * 1000.0)
		_crowd_us.append(crowd.process_us)


func _run() -> void:
	if not crowd.has_crowd():
		_fail("this location has no crowd.json")
		_finish()
		return
	var t0 := Time.get_ticks_msec()
	while not crowd.is_built() and Time.get_ticks_msec() - t0 < 15000:
		await get_tree().process_frame
	_expect(crowd.is_built(), "the crowd was not built within 15 s")
	if crowd.is_built() and "--crowd-shots" in OS.get_cmdline_user_args():
		await _shots()
		_finish()
		return
	if crowd.is_built():
		crowd.manual = true
		main.player.set_physics_process(false)
		_static_checks()
		_simulate()
		_blocked_lane()
		_trips()
		_group_clicks()
		if DisplayServer.get_name() != "headless":
			await _frame_times()
		else:
			print("frame times: skipped (headless; run in a window through scripts/gpu.py)")
	_finish()


func _finish() -> void:
	print("CROWD-CHECK %s" % ("ok" if failures.is_empty() else "FAILED, %d problems" % failures.size()))
	get_tree().quit(0 if failures.is_empty() else 1)


func _count(kind: int) -> int:
	return crowd.people.filter(func(pr): return pr.kind == kind).size()


# ---------- the data ----------

func _static_checks() -> void:
	var present: int = crowd.present().size()
	print("crowd-check: %d people made (%d standing, %d with a routine, %d walkers for %d lanes), %d on the ground at the start, figure scale %.1f, body radius %.2f m" % [
		crowd.people.size(), _count(Crowd.Kind.STANDER), _count(Crowd.Kind.ROUTINE), _count(Crowd.Kind.WALKER), crowd.lanes.size(), present,
		main.player.size, crowd.radius])
	for s in crowd.problems:
		_fail(s)
	var standing: int = crowd.present().filter(func(pr): return pr.kind == Crowd.Kind.STANDER).size()
	_expect(standing >= 0.7 * present, "only %d of %d people on the ground stand still" % [standing, present])
	# the least room between a stander and the nearest line somebody walks on
	var tight := INF
	var tight_names := ""
	var paths: Array = crowd.routes + crowd.lanes
	for pr in crowd.people:
		if pr.kind != Crowd.Kind.STANDER:
			continue
		for tr in paths:
			var d: float = crowd._distance_to_track(tr, pr.p)
			if d < tight:
				tight = d
				tight_names = "%s and %s" % [pr.group, tr.id]
	print("crowd-check: closest stander to a path: %s, %.2f m between centres (bodies need %.2f m)" % [tight_names, tight, crowd.radius * 2.0])
	# everybody who is alone has something to do
	var busy := 0
	var alone := 0
	var groups := {}
	for pr in crowd.people:
		groups[pr.group] = groups.get(pr.group, 0) + 1
	for pr in crowd.people:
		if pr.fig != null and (pr.kind != Crowd.Kind.STANDER or groups[pr.group] == 1):
			alone += 1
			busy += 1 if pr.fig.work() != "" or (pr.kind == Crowd.Kind.WALKER and not pr.track.carry.is_empty()) else 0
	print("crowd-check: %d of %d people outside a group carry something or work" % [busy, alone])
	for tr in crowd.lanes:
		_expect(not tr.active.is_empty(), "lane %s is empty at the start" % tr.id)


# ---------- bodies ----------

## Every pair of bodies on the ground with at least one that moves, the player's included, and
## whether everybody who moves is on the walk mesh.
func _check_bodies() -> void:
	var list: Array = crowd.present()
	var me := Vector2(main.player.global_position.x, main.player.global_position.z)
	for i in list.size():
		var a = list[i]
		if a.kind != Crowd.Kind.STANDER and not _on_mesh(a.p):
			_off_mesh += 1
		for j in range(i + 1, list.size()):
			var b = list[j]
			if a.kind == Crowd.Kind.STANDER and b.kind == Crowd.Kind.STANDER:
				continue
			_pair(a.p.distance_to(b.p) - a.r - b.r, a, b.group)
		_pair(a.p.distance_to(me) - a.r - crowd.radius, a, "the player")
	if not _on_mesh(me):
		_off_mesh += 1


func _on_mesh(p: Vector2) -> bool:
	return crowd.grid.is_free(p.x, p.y) or crowd.grid.clamp_to_free(p, OFF_MESH_TOL_M).distance_to(p) < OFF_MESH_TOL_M


func _pair(gap: float, a, b: String) -> void:
	_min_gap = minf(_min_gap, gap)
	if gap >= -OVERLAP_TOL:
		return
	_overlaps += 1
	if -gap > _worst_overlap:
		_worst_overlap = -gap
		_fail("%s: %s and %s overlap by %.2f m at (%.1f, %.1f)" % [_phase, a.group, b, -gap, a.p.x, a.p.y])


func _step() -> void:
	crowd.step(STEP)
	_check_bodies()


# ---------- the crowd alone ----------

func _ended(tr) -> int:
	var n := 0
	for pr in tr.pool:
		n += pr.arrivals
	return n


func _simulate() -> void:
	var t0 := Time.get_ticks_msec()
	var steps := int(SIM_S / STEP)
	var present_sum := 0
	var present_min := 999
	var ended_before := {}
	var peak := {}
	var empty_now := {}
	var empty_most := {}
	for tr in crowd.lanes:
		ended_before[tr.id] = _ended(tr)
		empty_now[tr.id] = 0.0
		empty_most[tr.id] = 0.0
	_phase = "the crowd alone"
	for k in steps:
		_step()
		var c: int = crowd.present().size()
		present_sum += c
		present_min = mini(present_min, c)
		for tr in crowd.lanes:
			peak[tr.id] = maxi(peak.get(tr.id, 0), tr.active.size())
			empty_now[tr.id] = empty_now[tr.id] + STEP if tr.active.is_empty() else 0.0
			empty_most[tr.id] = maxf(empty_most[tr.id], empty_now[tr.id])
	var line := ""
	for tr in crowd.lanes:
		var done: int = _ended(tr) - ended_before[tr.id]
		line += " %s %d (pool %d, up to %d on it, empty at most %.1f s);" % [tr.id, done, tr.pool.size(), peak.get(tr.id, 0), empty_most[tr.id]]
		_expect(done >= 3, "lane %s: only %d walkers got through in %.0f s" % [tr.id, done, SIM_S])
		_expect(empty_most[tr.id] <= tr.interval.y + 2.0, "lane %s stood empty for %.1f s" % [tr.id, empty_most[tr.id]])
	for pr in crowd.people:
		if pr.kind == Crowd.Kind.ROUTINE:
			_expect(pr.arrivals >= 4, "routine %s reached the end of its path %d times in %.0f s" % [pr.group, pr.arrivals, SIM_S])
	_expect(_off_mesh == 0, "figures were off the walk mesh in %d steps" % _off_mesh)
	print("crowd-check: %.0f s simulated in %.1f s; %.0f people on the ground on average (at least %d)" % [SIM_S, (Time.get_ticks_msec() - t0) / 1000.0, present_sum / float(steps), present_min])
	print("crowd-check: walkers through each lane:%s" % line)
	print("crowd-check: closest bodies %.2f m apart (gap), worst overlap %.3f m in %d steps, %d steps off the walk mesh" % [_min_gap, _worst_overlap, _overlaps, _off_mesh])


# ---------- the player on a lane ----------

## The player stands in the middle of each lane for a while. Walkers wait in front of it, nobody
## overlaps it, and the lane runs again when the player has gone.
func _blocked_lane() -> void:
	var player = main.player
	var start: Vector3 = player.global_position
	for tr in crowd.lanes:
		_phase = "the player on lane %s" % tr.id
		var spot := tr.at(tr.length * 0.5)
		while _nearest_walker(spot) < 3.0:      # the player steps onto the lane, not into a walker
			_step()
		player.global_position = spot
		var before := _ended(tr)
		for k in int(BLOCK_S / STEP):
			_step()
		var through := _ended(tr) - before
		player.global_position = start
		var after := _ended(tr)
		for k in int(BLOCK_S / STEP):
			_step()
		print("crowd-check: the player stood on lane %-8s for %.0f s: %d walkers got past it, %d in the %.0f s after it left" % [tr.id, BLOCK_S, through, _ended(tr) - after, BLOCK_S])
		_expect(_ended(tr) - after >= 1, "lane %s did not run again after the player left it" % tr.id)


func _nearest_walker(p: Vector3) -> float:
	var best := INF
	for pr in crowd.present():
		if pr.kind != Crowd.Kind.STANDER:
			best = minf(best, pr.p.distance_to(Vector2(p.x, p.z)))
	return best


# ---------- the player through the people ----------

## The player walks to `goal` as after a click and is stepped until the walk ends or `limit` seconds
## pass. Returns [seconds, metres walked, seconds held up (moving under a fifth of its speed), whether
## the walk ended].
func _walk(goal: Vector3, limit: float) -> Array:
	var player = main.player
	var t0 := Time.get_ticks_usec()
	player.walk_to(goal)
	var plan_ms := (Time.get_ticks_usec() - t0) / 1000.0
	var t := 0.0
	var walked := 0.0
	var held := 0.0
	var slow: float = player.SPEED * player.size * STEP * 0.2
	while player.walking and t < limit:
		var before: Vector3 = player.global_position
		crowd.step(STEP)
		player._physics_process(STEP)
		var d := before.distance_to(player.global_position)
		walked += d
		held += STEP if d < slow else 0.0
		_check_bodies()
		t += STEP
	return [t, walked, held, not player.walking, plan_ms]


## The player walks to every hotspot's stand point in turn, through the crowd.
func _trips() -> void:
	var player = main.player
	var done := 0
	var asked := 0
	var worst_ratio := 0.0
	var worst_held := 0.0
	var worst_plan := 0.0
	for h in main.data.hotspots:
		var goal: Vector3 = main.nav.nav_point(Vector3(h.stand[0], h.stand[1], h.stand[2]))
		var plain: PackedVector3Array = main.nav.path(player.global_position, goal)
		if plain.size() < 2 or plain[plain.size() - 1].distance_to(goal) > 0.5:
			print("  trip to %-10s skipped: the walk mesh alone does not reach it" % h.id)
			continue
		asked += 1
		_phase = "the walk to %s" % h.id
		var length := 0.0
		for i in range(1, plain.size()):
			length += plain[i].distance_to(plain[i - 1])
		var ideal: float = length / (player.SPEED * player.size)
		var r := _walk(goal, ideal * 3.0 + 25.0)
		var off := Vector2(player.global_position.x - goal.x, player.global_position.z - goal.z).length()
		var ok: bool = r[3] and off < ARRIVED_M
		done += 1 if ok else 0
		worst_ratio = maxf(worst_ratio, r[0] / maxf(ideal, 0.1))
		worst_held = maxf(worst_held, r[2])
		worst_plan = maxf(worst_plan, r[4])
		print("  trip to %-10s %5.1f m: %5.1f s (%.1fx the free walk), walked %.1f m, held up %.1f s, planned in %.1f ms, ends %.1f m from the stand point%s" % [
			h.id, length, r[0], r[0] / maxf(ideal, 0.1), r[1], r[2], r[4], off, "" if ok else "  FAILED"])
		if not ok:
			_fail("the player could not walk to %s through the crowd (%.1f m short after %.0f s)" % [h.id, off, r[0]])
	_expect(_off_mesh == 0, "the player or a figure was off the walk mesh in %d steps" % _off_mesh)
	print("crowd-check: the player reached %d of %d stand points, slowest %.1fx the free walk, held up at most %.1f s, planning at most %.1f ms; closest to anyone %.2f m (gap), worst overlap %.3f m" % [
		done, asked, worst_ratio, worst_held, worst_plan, _min_gap, _worst_overlap])


## A click in the middle of every group of standers: the walk ends next to the group, without pushing
## into it and without being held up for long.
func _group_clicks() -> void:
	var player = main.player
	var groups := {}
	for pr in crowd.people:
		if pr.kind == Crowd.Kind.STANDER:
			groups[pr.group] = groups.get(pr.group, []) + [pr.p]
	var ended := 0
	var asked := 0
	var worst_held := 0.0
	for id in groups:
		var spots: Array = groups[id]
		if spots.size() < 2:
			continue
		asked += 1
		_phase = "a click on %s" % id
		var mid := Vector2.ZERO
		for p in spots:
			mid += p
		mid /= spots.size()
		var goal: Vector3 = main.nav.nav_point(Vector3(mid.x, 0.0, mid.y))
		var r := _walk(goal, 60.0)
		var off := Vector2(player.global_position.x - mid.x, player.global_position.z - mid.y).length()
		worst_held = maxf(worst_held, r[2])
		if r[3] and off < GROUP_END_M + crowd.radius:
			ended += 1
		else:
			_fail("a click on the group %s: the walk %s %.1f m from its middle after %.0f s" % [id, "ended" if r[3] else "still runs", off, r[0]])
	print("crowd-check: clicks on %d groups: %d walks ended next to the group, held up at most %.1f s" % [asked, ended, worst_held])


# ---------- frame times ----------

## The view (a frame point to centre on) that holds the most people.
func _busiest_view() -> Vector2:
	var rig = main.rig
	var best := -1
	var best_c: Vector2 = rig.frame * 0.5
	var people: Array = crowd.present()
	for y in range(0, int(maxf(rig.frame.y - rig.screen.y, 0.0)) + 1, 40):
		for x in range(0, int(maxf(rig.frame.x - rig.screen.x, 0.0)) + 1, 40):
			var view := Rect2(Vector2(x, y), rig.screen)
			var count := 0
			for pr in people:
				if view.has_point(rig.frame_px_of(Vector3(pr.p.x, pr.y, pr.p.y))):
					count += 1
			if count > best:
				best = count
				best_c = view.get_center()
	return best_c


static func _mean(a: PackedFloat32Array) -> float:
	var total := 0.0
	for v in a:
		total += v
	return total / maxf(a.size(), 1.0)


## [mean frame ms, p99 frame ms, lights.gd figure update ms, mean crowd.gd us, figures shown, draw calls,
## primitives] over `seconds`.
func _measure(seconds: float) -> Array:
	for i in 30:                      # settle after a change
		await get_tree().process_frame
	_frames = PackedFloat32Array()
	_crowd_us = PackedFloat32Array()
	var t0 := Time.get_ticks_msec()
	_measuring = true
	while Time.get_ticks_msec() - t0 < seconds * 1000.0:
		await get_tree().process_frame
	_measuring = false
	var sorted := _frames.duplicate()
	sorted.sort()
	var shown := 0
	for pr in crowd.people:
		if pr.fig != null and pr.fig.shown:
			shown += 1
	# lights.gd's work for every figure on screen (floor shadow lamps, bounce), timed on its own
	var t1 := Time.get_ticks_usec()
	for i in 20:
		main.lights._update_shadows()
	var lights_ms := (Time.get_ticks_usec() - t1) / 20000.0
	return [_mean(_frames), sorted[mini(sorted.size() - 1, int(sorted.size() * 0.99))], lights_ms, _mean(_crowd_us), shown,
		Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)]


## The crowd off and on in turns, PERF_ROUNDS times each, on the view that holds the most people.
func _frame_times() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	crowd.manual = false
	main.player.set_physics_process(true)
	var view := _busiest_view()
	main.rig.set_view(view, 1.001)         # a zoom above 1 keeps the view off the player
	main.rig.focus(view, 1.001)
	print("frame times: window %s, view centred on frame %s, %d people on the ground, vsync off" % [DisplayServer.window_get_size(), view.round(), crowd.present().size()])
	var sums := {false: [0.0, 0.0, 0.0, 0.0, 0, 0, 0], true: [0.0, 0.0, 0.0, 0.0, 0, 0, 0]}
	for round_i in PERF_ROUNDS:
		for on in [false, true]:
			crowd.enabled = on
			var r: Array = await _measure(PERF_S)
			for i in r.size():
				sums[on][i] += r[i]
	_report(sums)
	# what the crowd looks like there, at zoom 1 and close up on the person nearest the middle
	crowd.enabled = true
	if not main.compositor.daylight.is_empty():
		main.compositor.set_hour(12.0, false)       # noon, so the figures and their shadows show
	await _shoot("crowd.png")
	var near_px := view
	var best := INF
	for pr in crowd.present():
		var px: Vector2 = main.rig.frame_px_of(Vector3(pr.p.x, pr.y, pr.p.y))
		if px.distance_to(view) < best:
			best = px.distance_to(view)
			near_px = px
	main.rig.set_view(near_px, 2.0)
	main.rig.focus(near_px, 2.0)
	await _shoot("crowd_close.png")


func _shoot(file: String) -> void:
	for i in 60:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	var path := ProjectSettings.globalize_path("res://shots/" + file)
	get_tree().root.get_texture().get_image().save_png(path)
	print("frame times: screenshot ", path)


func _report(sums: Dictionary) -> void:
	for on in [false, true]:
		var s: Array = sums[on]
		print("frame times, %-9s %3d figures shown: frame mean %.2f ms, p99 %.2f ms; lights.gd for the figures %.3f ms, crowd.gd %.3f ms; %d draw calls, %d k primitives" % [
			"crowd on" if on else "crowd off", s[4] / PERF_ROUNDS, s[0] / PERF_ROUNDS, s[1] / PERF_ROUNDS, s[2] / PERF_ROUNDS, s[3] / PERF_ROUNDS / 1000.0,
			s[5] / PERF_ROUNDS, s[6] / PERF_ROUNDS / 1000])


# ---------- pictures of the people at work ----------

## Every person who stands alone, every routine figure and the first walkers that appear, each filmed
## at zoom 1 and 2: SHOT_FRAMES crops SHOT_GAP_S apart side by side in one PNG per person and zoom.
func _shots() -> void:
	crowd.manual = false
	main.player.set_physics_process(true)
	var dir := ProjectSettings.globalize_path("res://shots/crowd")
	DirAccess.make_dir_recursive_absolute(dir)
	var groups := {}
	for pr in crowd.people:
		groups[pr.group] = groups.get(pr.group, 0) + 1
	var who: Array = []
	for pr in crowd.people:
		if (pr.kind == Crowd.Kind.STANDER and groups[pr.group] == 1) or pr.kind == Crowd.Kind.ROUTINE:
			who.append(pr)
	var walkers := 0
	var t0 := Time.get_ticks_msec()
	while walkers < 8 and Time.get_ticks_msec() - t0 < 60000:
		for pr in crowd.present():
			if pr.kind == Crowd.Kind.WALKER and not who.has(pr) and crowd.on_screen(Vector3(pr.p.x, pr.y, pr.p.y), 0.0):
				who.append(pr)
				walkers += 1
				break
		await get_tree().create_timer(1.5).timeout
	for pr in who:
		for z in [1.001, 2.0]:
			await _film(pr, z, dir)
	print("crowd-shots: %d people filmed into %s" % [who.size(), dir])


func _film(pr, z: float, dir: String) -> void:
	var rig = main.rig
	var crops: Array[Image] = []
	for k in SHOT_FRAMES + 1:
		var feet := Vector3(pr.p.x, pr.y, pr.p.y)
		var px: Vector2 = rig.frame_px_of(feet)
		rig.set_view(px, z)
		rig.focus(px, z)
		if k == 0:
			for i in 20:
				await get_tree().process_frame
		else:
			await get_tree().create_timer(SHOT_GAP_S).timeout
		await RenderingServer.frame_post_draw
		var img := get_tree().root.get_texture().get_image()     # the window, after the view transform
		var s: Vector2 = Vector2(img.get_size()) / rig.screen
		var at: Vector2 = rig.frame_to_screen(rig.frame_px_of(Vector3(pr.p.x, pr.y, pr.p.y))) * s
		var w := int(150.0 * z * s.x)
		var h := int(190.0 * z * s.y)
		var rect := Rect2i(int(at.x) - w / 2, int(at.y) - h * 3 / 4, w, h).intersection(Rect2i(Vector2i.ZERO, img.get_size()))
		if k > 0 and rect.size.x > 0 and rect.size.y > 0:
			var crop := img.get_region(rect)
			if crop.get_size() != Vector2i(w, h):
				crop.resize(w, h)
			crops.append(crop)
	if crops.is_empty():
		return
	var cw := crops[0].get_width()
	var sheet := Image.create(cw * crops.size(), crops[0].get_height(), false, crops[0].get_format())
	for i in crops.size():
		sheet.blit_rect(crops[i], Rect2i(Vector2i.ZERO, crops[i].get_size()), Vector2i(i * cw, 0))
	var file := "%s_%s%s_z%d.png" % [pr.group, pr.fig.work() if pr.fig != null else "", "" if pr.kind != Crowd.Kind.WALKER else "_%d" % pr.id, int(z)]
	sheet.save_png(dir.path_join(file))
