## The people of a location: figures that stand, figures with a short routine and figures that walk a
## lane. A location has a crowd when data/crowd.json sits beside its scene.json (main.gd creates this
## node for every location; without the file it stays idle and the player walks as before).
##
## data/crowd.json (positions are Godot metres [x, y, z]; y is ignored, the figures stand on the floor.
## radius_m is of a figure at scale 1 and grows with scene.json's figure_scale; speeds are shares of
## the player's walking speed):
##   radius_m, edge_m (how far a figure keeps from the edge of the walk mesh, 0.2), model, size_jitter,
##   tints [[r, g, b]]
##   carry     [kind, ...] what walkers carry when their lane names nothing (crowd_pose.gd CARRIES)
##   standers  [{id, at, face?, count?, ring_m?, turn_deg?, task?}]
##             one person at `at`, or `count` on a ring of ring_m round `at` (the first at turn_deg),
##             looking at `face` (the ring's middle when it has several). They never move. A person who
##             stands alone has a task (crowd_pose.gd TASKS) that fits the place; a group may stand idle.
##   routines  [{id, path [point, point, ...], speed [lo, hi], wait_s [lo, hi], face? [point, point], carry}]
##             one person who walks to the end of the path, waits, walks back and waits there. `face`
##             is what the person looks at while it waits at each end; `carry` a carry or a task.
##   lanes     [{id, path, speed [lo, hi], interval_s [lo, hi], two_way?, offset_m?, carry?}]
##             a line through the place. A walker enters at the first point, walks the whole line at a
##             steady pace and leaves at the last; a new one starts every interval_s seconds. The pool
##             of figures is as large as the slowest crossing needs. Both ends lie outside the picture.
##             A two-way lane is two lanes side by side, offset_m apart (1.0), one in each direction.
##             Each walker takes one of `carry` (or the file's) when it steps onto the lane.
##
## Nothing here is steered. Every figure moves on a line it was given, so figures cannot meet: the
## data keeps standers, routine paths and lanes apart (validate()), and a walker never closes up on
## the walker ahead of it on its lane. The player is not part of that, because it goes where the
## player points. Its path goes round the standers and the routines' lines (detour()), so it only
## meets people who move; player_step() makes it keep pace, wait, or plan again round somebody who
## stands in its way. A walker or a routine figure that would run into the player waits until the way
## is free. Nobody reacts to the player otherwise.
extends Node3D

const SceneData := preload("res://scripts/scene_data.gd")
const WalkGrid := preload("res://scripts/walk_grid.gd")
const CrowdFigure := preload("res://scripts/crowd_figure.gd")
const PlayerScript := preload("res://scripts/player.gd")

enum Kind { STANDER, ROUTINE, WALKER }
enum State { HOLD, WALK, AWAY }

const ACCEL := 6.0               # m/s^2: a walker sets off and slows down at this rate
const LANE_GAP_M := 1.5          # between two walkers of a lane, along it (a sharp bend still leaves a body between them)
const LOOK_AHEAD_M := 0.5        # a walker watches for the player this far in front of it
const YIELD_PAD_M := 0.05        # and stops this far short of the player's body
const STAND_CLEAR_M := 1.5       # a stander keeps this far from a hotspot's stand point
const KEEP_APART_M := 1.1        # the least between a stander and a path, and between two paths (bodies are 0.9)
const MAX_BEND_DEG := 100.0
const SHOW_MARGIN_PX := 260.0
const NEAR_M := 4.0              # the player minds the people this near
const PROBE_M := 0.4             # and looks this far beyond its step for people who move
const LOOK_AHEAD_S := 0.4        # and where they will be this much later
const PASS_MARGIN_M := 0.1       # it passes them with this much room between the bodies
const MOVING_MS := 0.05          # a figure slower than this stands
const REPLAN_AFTER_S := 0.6      # held up this long behind somebody who walks, the player plans round them
const REPLAN_EVERY_S := 0.5
const MAX_REPLANS := 8
const BLOCK_M := 1.1             # the player's own path keeps this far from the centre of a stander
const ASTAR_CELL_M := 0.2
const OPEN_SEARCH_M := 3.0       # a goal in a shut cell moves to an open cell at most this far away
const BLOCKED_ARRIVE_S := 1.0    # blocked this long within ARRIVE_M of the goal counts as arrived
const ARRIVE_M := 2.5
const BLOCKED_STOP_S := 8.0
const STALL_PROGRESS_M := 0.25   # the walk has to get this much shorter to count as progress
const TRACK_STEP_M := 0.25       # validation samples a path at this spacing

## A line through the place with its length at every point.
class Track:
	extends RefCounted
	var id := ""
	var pts := PackedVector3Array()
	var cum := PackedFloat32Array()
	var length := 0.0
	var speed := Vector2(0.5, 0.7)
	var interval := Vector2(3.0, 8.0)
	var timer := 0.0
	var pool: Array = []          # lanes: the Persons that can walk it
	var active: Array = []        # lanes: those on it now, the one furthest along first
	var carry: Array = []         # lanes: what a walker may carry

	func build(points: PackedVector3Array) -> void:
		pts = points
		cum = PackedFloat32Array([0.0])
		for i in range(1, pts.size()):
			cum.append(cum[i - 1] + Vector2(pts[i].x - pts[i - 1].x, pts[i].z - pts[i - 1].z).length())
		length = cum[cum.size() - 1]

	func _segment(s: float) -> int:
		var i := 1
		while i < pts.size() - 1 and cum[i] < s:
			i += 1
		return i

	## The point at `s` metres along the line, with its floor height.
	func at(s: float) -> Vector3:
		s = clampf(s, 0.0, length)
		var i := _segment(s)
		var seg := cum[i] - cum[i - 1]
		return pts[i - 1].lerp(pts[i], (s - cum[i - 1]) / seg if seg > 0.0001 else 0.0)

	## The direction of the line at `s` (x, z).
	func dir(s: float) -> Vector2:
		var i := _segment(clampf(s, 0.0, length))
		return Vector2(pts[i].x - pts[i - 1].x, pts[i].z - pts[i - 1].z).normalized()

	func xz(i: int) -> Vector2:
		return Vector2(pts[i].x, pts[i].z)

class Person:
	extends RefCounted
	var id := 0
	var kind := Kind.STANDER
	var state := State.HOLD
	var fig: CrowdFigure
	var px := Vector2.ZERO        # a stander's feet in the frame (px)
	var group := ""
	var p := Vector2.ZERO         # ground position x, z
	var y := 0.0
	var v := Vector2.ZERO         # velocity x, z
	var yaw := 0.0
	var face_yaw := NAN           # where a figure that stands looks
	var r := 0.45                 # body radius in metres
	var size := 1.0
	var speed := 2.0              # walking speed m/s
	var vel := 0.0                # speed along the track now
	var speed_seen := 0.0         # smoothed, for the animation
	var track: Track
	var s := 0.0                  # metres along the track
	var dir := 1                  # along (1) or back (-1)
	var timer := 0.0
	var faces: Array = []         # routine: the yaw at each end
	var routine: Dictionary = {}
	var arrivals := 0             # lanes ended, or ends of a routine reached

var main
var nav
var player
var cfg := {}
var grid: WalkGrid                    # the walk mesh as cells
var rng := RandomNumberGenerator.new()
var people: Array[Person] = []
var problems: Array[String] = []      # things in crowd.json that do not fit the place
var manual := false                   # a check steps the crowd itself
var radius := 0.45                    # body radius of a figure at the location's scale
var blocked_s := 0.0                  # how long the player has been held up
var enabled := true                   # off: nobody is drawn or simulated (frame-time comparison)
var process_us := 0.0                 # what _process cost in the last frame, in microseconds
var lanes: Array[Track] = []
var routes: Array[Track] = []         # one per routine figure

var _built := false
var _size := 1.0
var _astar: AStarGrid2D
var _stander_cells: Array[Vector2i] = []  # the A* cells that only the standers shut
var _route_cells: Array[Vector2i] = []    # the A* cells that only the routines' corridors shut
var _least_left := INF                # the least path length the player had left on this walk
var _walk_goal := Vector3.INF         # where that walk ends
var _replan_s := 0.0                  # time until the player may plan its walk again
var _replans := 0                     # new plans on this walk
var _near: Array[Person] = []         # the people near the player this physics frame
var _movers: Array[Person] = []       # those of them who walk
var _data_dir := ""


## `m` is main.gd, `d` the location's SceneData, `n` navigation.gd, `figure` the player.
func setup(m, d: SceneData, n, figure) -> void:
	main = m
	nav = n
	player = figure
	var data_dir: String = d.data_path.get_base_dir()
	_data_dir = data_dir
	var checking := "--crowd-check" in OS.get_cmdline_user_args() or "--crowd-shots" in OS.get_cmdline_user_args()
	if checking:
		add_child(preload("res://scripts/crowd_check.gd").new())
	var file := SceneData.res(data_dir.path_join("crowd.json"))
	if not FileAccess.file_exists(file):
		set_process(false)
		return
	cfg = JSON.parse_string(FileAccess.get_file_as_string(file))
	_size = float(d.scene.get("figure_scale", 1.0))
	radius = float(cfg.get("radius_m", 0.25)) * _size
	if checking:
		rng.seed = 7
	else:
		rng.randomize()
	player.crowd = self
	set_process(true)


## A lane and its walkers point at each other; the cycle is cut here so both are freed.
func _exit_tree() -> void:
	for tr in lanes:
		tr.pool.clear()
		tr.active.clear()
	for pr in people:
		pr.track = null


## The people are made once the navmesh has synced, which takes a physics frame.
func _process(delta: float) -> void:
	if not _built:
		if nav.ready_map():
			_build()
		return
	if not enabled:
		_hide_all()
		process_us = 0.0
		return
	var t0 := Time.get_ticks_usec()
	if not player.walking:
		blocked_s = 0.0
		_least_left = INF
	if not manual:
		step(minf(delta, 0.05))
	_show(delta)
	process_us = Time.get_ticks_usec() - t0


# ---------- building ----------

func _build() -> void:
	_built = true
	var t0 := Time.get_ticks_msec()
	grid = WalkGrid.new()
	grid.build(nav.region.navigation_mesh)
	var model: String = cfg.get("model", "player")
	var tints: Array = cfg.get("tints", [])
	var jitter := float(cfg.get("size_jitter", 0.0))
	for def in cfg.get("standers", []):
		_add_standers(def, model, tints, jitter)
	for def in cfg.get("routines", []):
		_add_routine(def, model, tints, jitter)
	for def in cfg.get("lanes", []):
		_add_lane(def, model, tints, jitter)
	for pr in people:
		if pr.fig != null:
			add_child(pr.fig)
	_place_standers()
	_build_astar()
	_warm_up()
	problems.append_array(validate())
	print("crowd: %d people (%d standing, %d with a routine, %d walkers for %d lanes, %d on the ground now), built in %d ms" % [
		people.size(), _count(Kind.STANDER), _count(Kind.ROUTINE), _count(Kind.WALKER), lanes.size(), present().size(), Time.get_ticks_msec() - t0])
	for s in problems:
		push_warning("crowd: " + s)


func _count(kind: int) -> int:
	var n := 0
	for pr in people:
		if pr.kind == kind:
			n += 1
	return n


func _person(kind: int, group: String, model: String, tints: Array, jitter: float) -> Person:
	var pr := Person.new()
	pr.id = people.size()
	pr.kind = kind
	pr.group = group
	pr.size = _size * (1.0 + jitter * rng.randf_range(-1.0, 1.0))
	pr.r = radius * pr.size / _size
	var tint := Color.WHITE
	if not tints.is_empty():
		var t: Array = tints[rng.randi() % tints.size()]
		tint = Color(t[0], t[1], t[2])
	pr.fig = CrowdFigure.new()
	if not pr.fig.setup(model, tint, pr.size):
		pr.fig.free()
		pr.fig = null
		problems.append("model %s has no walk and idle clips" % model)
	elif pr.fig.anim != null:
		pr.fig.randomise_idle(rng.randf())
	people.append(pr)
	return pr


func _floor_y(p: Vector2) -> float:
	var q: Vector3 = nav.nav_point(Vector3(p.x, 0.0, p.y))
	return q.y - nav.nav_height


func _yaw_to(from: Vector2, to: Vector2) -> float:
	var d := to - from
	return atan2(-d.x, -d.y)


func _walk_speed(share: Array, pr: Person) -> float:
	return rng.randf_range(share[0], share[1]) * PlayerScript.SPEED * pr.size


func _add_standers(def: Dictionary, model: String, tints: Array, jitter: float) -> void:
	var id: String = def.get("id", "stander")
	var at: Array = def.at
	var count := int(def.get("count", 1))
	var centre := Vector2(at[0], at[2])
	var ring := float(def.get("ring_m", 0.85))
	var turn := deg_to_rad(float(def.get("turn_deg", 0.0)))
	for k in count:
		var pr := _person(Kind.STANDER, id, model, tints, jitter)
		pr.p = centre + Vector2.from_angle(turn + TAU * k / count) * ring if count > 1 else centre
		pr.y = _floor_y(pr.p)
		pr.state = State.HOLD
		if def.has("face"):
			var f: Array = def.face
			pr.face_yaw = _yaw_to(pr.p, Vector2(f[0], f[2]))
		elif count > 1:
			pr.face_yaw = _yaw_to(pr.p, centre)
		else:
			pr.face_yaw = rng.randf() * TAU
		pr.yaw = pr.face_yaw
		_set_work(pr, def.get("task", ""))


## Gives the person's figure `kind` to carry or do.
func _set_work(pr: Person, kind: String) -> void:
	if pr.fig != null and not pr.fig.set_work(kind, rng.randf()):
		problems.append("%s: no such carry or task: %s" % [pr.group, kind])


## A Track through the points of `path`, standing on the floor.
func _track(id: String, path: Array) -> Track:
	var tr := Track.new()
	tr.id = id
	var pts := PackedVector3Array()
	for a in path:
		pts.append(Vector3(a[0], 0.0, a[2]))
	tr.build(_with_floor(pts))
	return tr


func _with_floor(pts: PackedVector3Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	for p in pts:
		out.append(Vector3(p.x, _floor_y(Vector2(p.x, p.z)), p.z))
	return out


func _add_routine(def: Dictionary, model: String, tints: Array, jitter: float) -> void:
	var id: String = def.get("id", "routine")
	var tr := _track(id, def.path)
	routes.append(tr)
	var pr := _person(Kind.ROUTINE, id, model, tints, jitter)
	pr.routine = def
	pr.track = tr
	pr.speed = _walk_speed(def.get("speed", [0.3, 0.4]), pr)
	var faces: Array = def.get("face", [])
	for k in 2:
		var end := tr.xz(0 if k == 0 else tr.pts.size() - 1)
		pr.faces.append(_yaw_to(end, Vector2(faces[k][0], faces[k][2])) if faces.size() > k and faces[k] is Array else NAN)
	pr.s = tr.length * float(rng.randi() % 2)
	pr.dir = -1 if pr.s > 0.0 else 1
	_hold(pr)
	pr.timer = rng.randf_range(0.0, float(pr.routine.get("wait_s", [3.0, 8.0])[1]))
	_put_on_track(pr)
	pr.yaw = pr.face_yaw if not is_nan(pr.face_yaw) else rng.randf() * TAU
	_set_work(pr, def.get("carry", ""))


## A routine figure stands at an end of its path and looks at what `faces` says for that end.
func _hold(pr: Person) -> void:
	pr.state = State.HOLD
	pr.vel = 0.0
	pr.v = Vector2.ZERO
	var wait: Array = pr.routine.get("wait_s", [3.0, 8.0])
	pr.timer = rng.randf_range(wait[0], wait[1])
	pr.face_yaw = pr.faces[0 if pr.dir > 0 else 1]


func _add_lane(def: Dictionary, model: String, tints: Array, jitter: float) -> void:
	var id: String = def.get("id", "lane")
	var path: Array = def.path
	var tracks: Array[Track] = [_track(id, path)]
	if def.get("two_way", false):
		var offset := float(def.get("offset_m", 1.0))
		var rev := PackedVector3Array()
		for i in range(path.size() - 1, -1, -1):
			rev.append(Vector3(path[i][0], 0.0, path[i][2]))
		var back := Track.new()
		back.id = id + "_back"
		back.build(_offset(_with_floor(rev), offset * 0.5))
		tracks[0].build(_offset(tracks[0].pts, offset * 0.5))
		tracks.append(back)
	var speed: Array = def.get("speed", [0.5, 0.7])
	var interval: Array = def.get("interval_s", [3.0, 8.0])
	var carry: Array = def.get("carry", cfg.get("carry", []))
	for tr in tracks:
		tr.carry = carry
		tr.speed = Vector2(float(speed[0]), float(speed[1]))
		tr.interval = Vector2(float(interval[0]), float(interval[1]))
		tr.timer = rng.randf_range(0.0, tr.interval.y)
		var slowest := tr.speed.x * PlayerScript.SPEED * _size * (1.0 - jitter)
		for k in ceili(tr.length / slowest / maxf(tr.interval.x, 0.5)) + 1:
			var pr := _person(Kind.WALKER, tr.id, model, tints, jitter)
			pr.track = tr
			pr.state = State.AWAY
			_hide(pr)
			tr.pool.append(pr)
		lanes.append(tr)


## The line moved `d` metres to the right of its direction of travel (seen from above, z down); corners are mitred.
static func _offset(pts: PackedVector3Array, d: float) -> PackedVector3Array:
	var out := PackedVector3Array()
	var last := pts.size() - 1
	for i in pts.size():
		var a := Vector2(pts[maxi(i - 1, 0)].x, pts[maxi(i - 1, 0)].z)
		var b := Vector2(pts[i].x, pts[i].z)
		var c := Vector2(pts[mini(i + 1, last)].x, pts[mini(i + 1, last)].z)
		var n0 := (b - a).normalized() if i > 0 else (c - b).normalized()
		var n1 := (c - b).normalized() if i < last else n0
		var r0 := Vector2(-n0.y, n0.x)
		var r1 := Vector2(-n1.y, n1.x)
		var m := (r0 + r1).normalized()
		var k := d / maxf(m.dot(r0), 0.5)
		out.append(Vector3(b.x + m.x * k, pts[i].y, b.y + m.y * k))
	return out


## The lanes run for as long as a walker needs to cross them, so the place is not empty when it opens.
func _warm_up() -> void:
	var longest := 0.0
	for tr in lanes:
		longest = maxf(longest, tr.length / maxf(PlayerScript.SPEED * _size * tr.speed.x, 0.5) + tr.interval.y)
	var t := 0.0
	while t < longest:
		for tr in lanes:
			_step_lane(tr, 0.1, Vector2(1e6, 1e6))
		t += 0.1


# ---------- the simulation ----------

func _player_xz() -> Vector2:
	return Vector2(player.global_position.x, player.global_position.z)


## One step of `dt` seconds. _process calls it; a check calls it with manual = true.
func step(dt: float) -> void:
	var me := _player_xz()
	for tr in lanes:
		_step_lane(tr, dt, me)
	for pr in people:
		if pr.kind == Kind.ROUTINE:
			_step_routine(pr, dt, me)
		if pr.state != State.AWAY:
			pr.speed_seen = lerpf(pr.speed_seen, pr.vel, minf(1.0, dt * 6.0))


func _step_lane(tr: Track, dt: float, me: Vector2) -> void:
	tr.timer -= dt
	if tr.timer <= 0.0:
		tr.timer = _spawn(tr, me)
	var i := 0
	while i < tr.active.size():
		var w: Person = tr.active[i]
		var cap := INF
		if i > 0:
			var lead: Person = tr.active[i - 1]
			cap = maxf(lead.s - w.s - LANE_GAP_M, 0.0) / dt
		var v := _give_way(w, minf(move_toward(w.vel, w.speed, ACCEL * dt), cap), dt, me)
		w.vel = v
		w.s += v * dt
		if w.s >= tr.length:
			tr.active.remove_at(i)
			w.arrivals += 1
			w.state = State.AWAY
			w.vel = 0.0
			w.v = Vector2.ZERO
			_hide(w)
			continue
		_put_on_track(w)
		i += 1


## A walker steps onto the start of the lane, when there is a figure to spare and room for it.
## Returns the time to the next one.
func _spawn(tr: Track, me: Vector2) -> float:
	var free: Person = null
	for pr in tr.pool:
		if pr.state == State.AWAY:
			free = pr
			break
	var room := true
	if not tr.active.is_empty():
		var last: Person = tr.active.back()
		room = last.s >= LANE_GAP_M + 0.1
	if free == null or not room or me.distance_to(tr.xz(0)) < radius * 2.0 + 0.3:
		return 0.5
	free.state = State.WALK
	if not tr.carry.is_empty():
		_set_work(free, tr.carry[rng.randi() % tr.carry.size()])
	free.s = 0.0
	free.dir = 1
	free.speed = rng.randf_range(tr.speed.x, tr.speed.y) * PlayerScript.SPEED * free.size
	free.vel = free.speed
	tr.active.append(free)
	_put_on_track(free)
	free.yaw = atan2(-free.v.x, -free.v.y)
	return rng.randf_range(tr.interval.x, tr.interval.y)


func _step_routine(pr: Person, dt: float, me: Vector2) -> void:
	var tr := pr.track
	if pr.state == State.HOLD:
		pr.timer -= dt
		if pr.timer > 0.0:
			return
		pr.state = State.WALK
	var v := _give_way(pr, move_toward(pr.vel, pr.speed, ACCEL * dt), dt, me)
	pr.vel = v
	pr.s += pr.dir * v * dt
	if pr.s >= tr.length or pr.s <= 0.0:
		pr.s = clampf(pr.s, 0.0, tr.length)
		pr.dir = -pr.dir
		pr.arrivals += 1
		_hold(pr)
	_put_on_track(pr)


## The speed `v` of a figure on its track, cut to nothing when the next step would bring it up against
## the player.
func _give_way(pr: Person, v: float, dt: float, me: Vector2) -> float:
	if v <= 0.0:
		return v
	var tr := pr.track
	var reach := radius + pr.r + YIELD_PAD_M
	var here := minf(_near_player(tr, pr.s, me), _near_player(tr, pr.s + pr.dir * LOOK_AHEAD_M, me))
	var after := minf(_near_player(tr, pr.s + pr.dir * v * dt, me), _near_player(tr, pr.s + pr.dir * (v * dt + LOOK_AHEAD_M), me))
	if after < reach and after < here:
		return 0.0
	return v


func _near_player(tr: Track, s: float, me: Vector2) -> float:
	var q := tr.at(s)
	return Vector2(q.x, q.z).distance_to(me)


func _put_on_track(pr: Person) -> void:
	var q := pr.track.at(pr.s)
	pr.p = Vector2(q.x, q.z)
	pr.y = q.y
	pr.v = pr.track.dir(pr.s) * float(pr.dir) * pr.vel


# ---------- what is drawn ----------

func _hide(pr: Person) -> void:
	if pr.fig != null:
		pr.fig.set_shown(false)


func _hide_all() -> void:
	for pr in people:
		_hide(pr)


## Where the figures go this frame, and which of them are in the picture's view at all. Standers were
## placed once by _place_standers().
func _show(dt: float) -> void:
	var rig = main.rig
	var view: Rect2 = rig.view_rect().grow(SHOW_MARGIN_PX)
	for pr in people:
		var fig := pr.fig
		if fig == null:
			continue
		if pr.state == State.AWAY:
			fig.set_shown(false)
			continue
		if pr.kind == Kind.STANDER:
			fig.set_shown(view.has_point(pr.px))
			continue
		var feet := Vector3(pr.p.x, pr.y, pr.p.y)
		fig.set_shown(view.has_point(rig.frame_px_of(feet)))
		if not fig.shown:
			continue
		var moving := pr.state == State.WALK and pr.vel > 0.1
		var target := pr.yaw
		if moving and pr.v.length() > 0.05:
			target = atan2(-pr.v.x, -pr.v.y)
		elif not is_nan(pr.face_yaw):
			target = pr.face_yaw
		pr.yaw = lerp_angle(pr.yaw, target, minf(1.0, dt * 8.0))
		fig.position = feet
		fig.rotation.y = pr.yaw
		fig.still = not moving and absf(angle_difference(pr.yaw, target)) < 0.01
		fig.set_motion(moving, pr.speed_seen / (PlayerScript.SPEED * pr.size))


## Standers never move: their figures are placed once, and where they are in the frame is kept.
func _place_standers() -> void:
	for pr in people:
		if pr.kind != Kind.STANDER or pr.fig == null:
			continue
		var feet := Vector3(pr.p.x, pr.y, pr.p.y)
		pr.px = main.rig.frame_px_of(feet)
		pr.fig.position = feet
		pr.fig.rotation.y = pr.yaw
		pr.fig.still = true


## True when a figure standing at `feet` shows in the picture (feet or head inside its edges).
func on_screen(feet: Vector3, margin_px := 40.0) -> bool:
	var frame: Vector2 = main.rig.frame
	var a: Vector2 = main.rig.frame_px_of(feet)
	var head: Vector2 = main.rig.frame_px_of(feet + Vector3(0.0, 1.9 * _size, 0.0))
	var box := Rect2(Vector2(a.x, minf(a.y, head.y)), Vector2.ZERO).grow(margin_px).expand(Vector2(a.x, maxf(a.y, head.y)))
	return Rect2(Vector2.ZERO, frame).intersects(box)


# ---------- the player ----------

## The player's path `path` (from navigation.gd) with a way round the standers and the routines' lines
## where it runs into one. They are discs and corridors of BLOCK_M in an A* grid of the walk mesh; the
## path is the grid's, pulled straight again wherever the line is clear. A goal inside a disc (a click
## on a group) moves to the nearest open cell, so the walk ends next to the group. When the routines'
## lines shut every way, the way round the standers alone is taken (the routine's figure then waits for
## the player, or the player for it). The path itself when it is clear or nothing is found.
func detour(path: PackedVector3Array) -> PackedVector3Array:
	if _astar == null or path.size() < 2:
		return path
	var way := _detour(path)
	if way.is_empty():
		_shut_routes(false)
		way = _detour(path)
		_shut_routes(true)
	return way if not way.is_empty() else path


## Closes (or opens) the A* cells of the routines' corridors.
func _shut_routes(shut: bool) -> void:
	for c in _route_cells:
		_astar.set_point_solid(c, shut)


## Closes (or opens) the A* cells of the standers and of the routines' corridors.
func _shut_people(shut: bool) -> void:
	_shut_routes(shut)
	for c in _stander_cells:
		_astar.set_point_solid(c, shut)


## The way for `detour`, empty when the grid has none.
func _detour(path: PackedVector3Array) -> PackedVector3Array:
	var clear := true
	for i in range(1, path.size()):
		clear = clear and _line_clear(Vector2(path[i - 1].x, path[i - 1].z), Vector2(path[i].x, path[i].z))
	if clear:
		return path
	var from := Vector2(path[0].x, path[0].z)
	var to := Vector2(path[path.size() - 1].x, path[path.size() - 1].z)
	var a := _open_cell(_cell_of(from))
	var b := _open_cell(_cell_of(to))
	if a.x < 0 or b.x < 0:
		return PackedVector3Array()
	var ids: Array[Vector2i] = _astar.get_id_path(a, b)
	if ids.is_empty():
		return PackedVector3Array()
	var goal_open := b == _cell_of(to)
	# the grid path's corners: the cells where its direction changes
	var pts: Array[Vector2] = [from]
	for i in ids.size():
		if i == 0 or i == ids.size() - 1 or ids[i] - ids[i - 1] != ids[i + 1] - ids[i]:
			pts.append(_cell_centre(ids[i]))
	if goal_open:
		pts.append(to)
	var out := PackedVector3Array([path[0]])
	var k := 0
	while k < pts.size() - 1:
		var j := pts.size() - 1
		while j > k + 1 and not _line_clear(pts[k], pts[j]):
			j -= 1
		var last := j == pts.size() - 1 and goal_open
		out.append(Vector3(pts[j].x, path[path.size() - 1].y if last else _floor_y(pts[j]), pts[j].y))
		k = j
	return out


## True when the straight line a -> b crosses no shut cell of the A* grid (the walk mesh's edge, the
## standers' discs and, unless they are open, the routines' corridors).
func _line_clear(a: Vector2, b: Vector2) -> bool:
	var n := maxi(1, ceili(a.distance_to(b) / (ASTAR_CELL_M * 0.5)))
	for k in n + 1:
		var q := a.lerp(b, float(k) / n)
		var c := _cell_of(q)
		if not _astar.region.has_point(c) or _astar.is_point_solid(c) or not grid.is_free(q.x, q.y):
			return false
	return true


func _cell_of(p: Vector2) -> Vector2i:
	return Vector2i(floori((p.x - grid.origin.x) / ASTAR_CELL_M), floori((p.y - grid.origin.y) / ASTAR_CELL_M))


func _cell_centre(c: Vector2i) -> Vector2:
	return grid.origin + (Vector2(c) + Vector2(0.5, 0.5)) * ASTAR_CELL_M


## `c` itself when it is open, else the nearest open cell within OPEN_SEARCH_M; x is -1 when there is none.
func _open_cell(c: Vector2i) -> Vector2i:
	var r := _astar.region
	for ring in ceili(OPEN_SEARCH_M / ASTAR_CELL_M) + 1:
		for dj in range(-ring, ring + 1):
			for di in range(-ring, ring + 1):
				if maxi(absi(di), absi(dj)) != ring:
					continue
				var q := Vector2i(c.x + di, c.y + dj)
				if r.has_point(q) and not _astar.is_point_solid(q):
					return q
	return Vector2i(-1, -1)


## Shuts the open A* cells within BLOCK_M of `p` and adds them to `cells`.
func _shut_disc(p: Vector2, cells: Array[Vector2i]) -> void:
	var lo := _cell_of(p - Vector2(BLOCK_M, BLOCK_M))
	var hi := _cell_of(p + Vector2(BLOCK_M, BLOCK_M))
	for j in range(lo.y, hi.y + 1):
		for i in range(lo.x, hi.x + 1):
			var q := Vector2i(i, j)
			if _astar.region.has_point(q) and not _astar.is_point_solid(q) and _cell_centre(q).distance_to(p) < BLOCK_M:
				_astar.set_point_solid(q, true)
				cells.append(q)


func _build_astar() -> void:
	_astar = AStarGrid2D.new()
	var nx := ceili(grid.width * WalkGrid.CELL / ASTAR_CELL_M)
	var ny := ceili(grid.height * WalkGrid.CELL / ASTAR_CELL_M)
	_astar.region = Rect2i(0, 0, nx, ny)
	_astar.cell_size = Vector2(ASTAR_CELL_M, ASTAR_CELL_M)
	_astar.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	_astar.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	_astar.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	_astar.update()
	for j in ny:
		for i in nx:
			var c := _cell_centre(Vector2i(i, j))
			if not grid.is_free(c.x, c.y):
				_astar.set_point_solid(Vector2i(i, j), true)
	for pr in people:
		if pr.kind == Kind.STANDER:
			_shut_disc(pr.p, _stander_cells)
	for tr in routes:
		for k in range(1, tr.pts.size()):
			var a := tr.xz(k - 1)
			var b := tr.xz(k)
			var lo := _cell_of(Vector2(minf(a.x, b.x), minf(a.y, b.y)) - Vector2(BLOCK_M, BLOCK_M))
			var hi := _cell_of(Vector2(maxf(a.x, b.x), maxf(a.y, b.y)) + Vector2(BLOCK_M, BLOCK_M))
			for j in range(lo.y, hi.y + 1):
				for i in range(lo.x, hi.x + 1):
					var q := Vector2i(i, j)
					if _astar.region.has_point(q) and not _astar.is_point_solid(q) and _segment_distance(a, b, _cell_centre(q)) < BLOCK_M:
						_astar.set_point_solid(q, true)
						_route_cells.append(q)


## The player's move for one physics frame, from `from` to `to` (a step along its path). The path
## already keeps BLOCK_M from the standers and the routines' lines, so only people who move can be in
## the way. Behind somebody who walks the same way the player keeps their pace; for somebody who
## crosses it waits. Somebody who stands in the way (a walker waiting for the player, a routine figure
## at the end of its line) makes it plan the walk again, round them. When the way stays shut the walk
## ends: as an arrival within ARRIVE_M of the goal after BLOCKED_ARRIVE_S, else as a stop after
## BLOCKED_STOP_S or MAX_REPLANS new plans.
func player_step(from: Vector3, to: Vector3, dt: float) -> Vector3:
	if not _built:
		return to
	var a := Vector2(from.x, from.z)
	var wished := Vector2(to.x - from.x, to.z - from.z)
	var length := wished.length()
	var out := a + wished
	_near.clear()
	_movers.clear()
	for pr in people:
		if pr.state != State.AWAY and pr.p.distance_squared_to(a) < NEAR_M * NEAR_M:
			_near.append(pr)
			if pr.kind != Kind.STANDER:
				_movers.append(pr)
	var goal: Vector3 = player.goal()
	if not goal.is_equal_approx(_walk_goal):
		_walk_goal = goal
		_least_left = INF
		blocked_s = 0.0
		_replans = 0
	_replan_s -= dt
	if length > 0.0001:
		var dir := wished / length
		var other := _in_the_way(a, dir, length)
		if other != null:
			var moving := other.vel > MOVING_MS
			out = a + dir * minf(length, maxf(other.v.dot(dir), 0.0) * dt if moving else 0.0)
			if (not moving or blocked_s > REPLAN_AFTER_S) and _replan_s <= 0.0:
				_replan_s = REPLAN_EVERY_S
				_replans += 1
				_least_left = INF
				if _replans > MAX_REPLANS or not _walk_round_movers(goal):
					player.stop()
				_walk_goal = player.goal()    # the new plan may end beside the old goal
				return from
	var pushed := _push_out(out)
	if not pushed.is_equal_approx(out):
		out = _push_out(grid.clamp_to_free(pushed, 1.0))
	var left: float = player.path_left(Vector3(out.x, to.y, out.y))
	if left < _least_left - STALL_PROGRESS_M:
		_least_left = left
		blocked_s = 0.0
	else:
		blocked_s += dt
	if blocked_s > BLOCKED_ARRIVE_S and Vector2(goal.x - out.x, goal.z - out.y).length() < ARRIVE_M:
		blocked_s = 0.0
		player.stop()
		player.arrived.emit()
	elif blocked_s > BLOCKED_STOP_S:
		blocked_s = 0.0
		player.stop()
	return Vector3(out.x, to.y, out.y)


## The first of the people who move that a step of `length` along `dir` (and PROBE_M beyond) would
## bring nearer than their reach, now or where they will be in LOOK_AHEAD_S; null when the way is free.
## Somebody already within reach is passed as long as the step does not close in on them.
func _in_the_way(a: Vector2, dir: Vector2, length: float) -> Person:
	var b := a + dir * (length + PROBE_M)
	for pr in _movers:
		var reach := radius + pr.r + PASS_MARGIN_M
		var now := pr.p.distance_to(a)
		if _closes_in(a, b, pr.p, now, reach) or _closes_in(a, b, pr.p + pr.v * LOOK_AHEAD_S, now, reach):
			return pr
	return null


static func _closes_in(a: Vector2, b: Vector2, p: Vector2, now: float, reach: float) -> bool:
	var d := _segment_distance(a, b, p)
	return d < reach and d < now - 0.01


## Plans the player's walk to `goal` again with the people who move near it shut in the A* grid as
## discs of BLOCK_M. Returns false when there is no way.
func _walk_round_movers(goal: Vector3) -> bool:
	var shut: Array[Vector2i] = []
	for pr in _movers:
		_shut_disc(pr.p, shut)
	var ok: bool = player.walk_to(goal)
	for c in shut:
		_astar.set_point_solid(c, false)
	return ok


static func _segment_distance(a: Vector2, b: Vector2, p: Vector2) -> float:
	var ab := b - a
	var t := clampf((p - a).dot(ab) / maxf(ab.length_squared(), 0.0001), 0.0, 1.0)
	return p.distance_to(a + ab * t)


## `p` moved out of every body near the player that it overlaps.
func _push_out(p: Vector2) -> Vector2:
	for pass_i in 3:
		for pr in _near:
			var d := p - pr.p
			var reach := radius + pr.r
			var dist := d.length()
			if dist < reach:
				p = pr.p + (d / dist if dist > 0.001 else Vector2.RIGHT) * reach
	return p


# ---------- data and checks ----------

## True when the location has a crowd.json.
func has_crowd() -> bool:
	return not cfg.is_empty()


func is_built() -> bool:
	return _built


## The people on the ground now.
func present() -> Array[Person]:
	var out: Array[Person] = []
	for pr in people:
		if pr.state != State.AWAY:
			out.append(pr)
	return out


## What in crowd.json does not fit the walk mesh or the rest of the data: a spot too near the mesh's
## edge, a path through a stander, two paths too near each other, a lane that starts in the picture.
func validate() -> Array[String]:
	var out: Array[String] = []
	var edge := float(cfg.get("edge_m", 0.2))
	var standers: Array[Person] = []
	for pr in people:
		if pr.kind == Kind.STANDER:
			standers.append(pr)
	for pr in standers:
		if not _on_mesh(pr.p, edge):
			out.append("%s at (%.1f, %.1f) is off the walk mesh" % [pr.group, pr.p.x, pr.p.y])
	for i in standers.size():
		for j in range(i + 1, standers.size()):
			var gap := standers[i].p.distance_to(standers[j].p)
			if gap < standers[i].r + standers[j].r + 0.05:
				out.append("standers %s and %s are %.2f m apart" % [standers[i].group, standers[j].group, gap])
	for h in main.data.hotspots:
		var stand := Vector2(h.stand[0], h.stand[2])
		for pr in standers:
			if pr.p.distance_to(stand) < STAND_CLEAR_M:
				out.append("%s stands %.1f m from the stand point of %s" % [pr.group, pr.p.distance_to(stand), h.id])
	var start := _player_xz()
	for pr in standers:
		if pr.p.distance_to(start) < BLOCK_M:
			out.append("%s stands %.1f m from where the player starts" % [pr.group, pr.p.distance_to(start)])
	var paths: Array[Track] = []
	paths.append_array(routes)
	paths.append_array(lanes)
	for tr in paths:
		var off := _off_mesh_along(tr, edge)
		if off != "":
			out.append("%s leaves the walk mesh at %s" % [tr.id, off])
		for pr in standers:
			var d := _distance_to_track(tr, pr.p)
			if d < KEEP_APART_M:
				out.append("%s passes %s at %.2f m" % [tr.id, pr.group, d])
	for i in paths.size():
		for j in range(i + 1, paths.size()):
			var d := _track_distance(paths[i], paths[j])
			if d < KEEP_APART_M - 0.15:
				out.append("%s and %s come within %.2f m of each other" % [paths[i].id, paths[j].id, d])
	out.append_array(_cut_off())
	out.append_array(_idle_singles())
	for tr in lanes:
		if tr.length < 5.0:
			out.append("lane %s is only %.1f m long" % [tr.id, tr.length])
		for end in [tr.pts[0], tr.pts[tr.pts.size() - 1]]:
			if on_screen(end):
				out.append("lane %s has an end in the picture at (%.1f, %.1f)" % [tr.id, end.x, end.z])
		for i in range(1, tr.pts.size() - 1):
			var d0 := Vector2(tr.pts[i].x - tr.pts[i - 1].x, tr.pts[i].z - tr.pts[i - 1].z)
			var d1 := Vector2(tr.pts[i + 1].x - tr.pts[i].x, tr.pts[i + 1].z - tr.pts[i].z)
			var bend := rad_to_deg(absf(d0.angle_to(d1)))
			if bend > MAX_BEND_DEG:
				out.append("lane %s bends by %.0f degrees at (%.1f, %.1f)" % [tr.id, bend, tr.pts[i].x, tr.pts[i].z])
	return out


## People alone with nothing to do: a stander alone without a task, a routine figure or a lane's walker
## that carries nothing.
func _idle_singles() -> Array[String]:
	var out: Array[String] = []
	var alone := {}
	for pr in people:
		if pr.kind == Kind.STANDER:
			alone[pr.group] = alone.get(pr.group, 0) + 1
	for pr in people:
		if pr.fig == null:
			continue
		if pr.kind == Kind.STANDER and alone[pr.group] == 1 and pr.fig.work() == "":
			out.append("%s stands alone with nothing to do" % pr.group)
		elif pr.kind == Kind.ROUTINE and pr.fig.work() == "":
			out.append("routine %s carries nothing" % pr.group)
	for tr in lanes:
		if tr.carry.is_empty():
			out.append("lane %s: its walkers carry nothing" % tr.id)
	return out


## The hotspots' stand points that the standers and the routines' corridors cut off from the first one
## although the walk mesh alone joins them.
func _cut_off() -> Array[String]:
	var out: Array[String] = []
	var stands: Array = main.data.hotspots
	if _astar == null or stands.size() < 2:
		return out
	var cells: Array[Vector2i] = []
	for h in stands:
		cells.append(_open_cell(_cell_of(Vector2(h.stand[0], h.stand[2]))))
	_shut_people(false)
	var joined: Array[bool] = []
	for c in cells:
		joined.append(c.x >= 0 and cells[0].x >= 0 and not _astar.get_id_path(cells[0], c).is_empty())
	_shut_people(true)
	for i in range(1, cells.size()):
		if joined[i] and _astar.get_id_path(cells[0], cells[i]).is_empty():
			out.append("the people and the routines shut the way to the stand point of %s" % stands[i].id)
	return out


## True when a disc of `margin` metres round `p` lies on the walk mesh.
func _on_mesh(p: Vector2, margin: float) -> bool:
	if not grid.is_free(p.x, p.y):
		return false
	for k in 8:
		var q := p + Vector2.from_angle(TAU * k / 8.0) * margin
		if not grid.is_free(q.x, q.y):
			return false
	return true


## The first point of the track that is not on the mesh as "x, z", or "".
func _off_mesh_along(tr: Track, margin: float) -> String:
	var s := 0.0
	while s <= tr.length:
		var q := tr.at(s)
		if not _on_mesh(Vector2(q.x, q.z), margin):
			return "%.1f, %.1f" % [q.x, q.z]
		s += TRACK_STEP_M
	return ""


func _distance_to_track(tr: Track, p: Vector2) -> float:
	var best := INF
	for i in range(1, tr.pts.size()):
		best = minf(best, _segment_distance(tr.xz(i - 1), tr.xz(i), p))
	return best


## The least distance between two tracks.
func _track_distance(a: Track, b: Track) -> float:
	var best := INF
	var s := 0.0
	while s <= a.length:
		var q := a.at(s)
		best = minf(best, _distance_to_track(b, Vector2(q.x, q.z)))
		s += TRACK_STEP_M
	s = 0.0
	while s <= b.length:
		var q := b.at(s)
		best = minf(best, _distance_to_track(a, Vector2(q.x, q.z)))
		s += TRACK_STEP_M
	return best
