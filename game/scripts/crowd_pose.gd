## The work of one person in a crowd, laid over the idle or walk clip: what it carries or does with its
## arms, how far it bends, and where its props are. crowd_figure.gd puts it under the figure's Skeleton3D.
##
## `kind` is a carry (sack, basket_head, crate, amphora, yoke, bundle, bucket, basket_hip, fish) or a task
## (sweep, haul, goods, wash, mend, chop, kneel, load, inspect). A carry holds its pose while walking and
## standing; a task loops a short piece of work with pauses and per-person timing.
##
## Everything is in the skeleton's space: y up, the model faces +Z, its left hand is +X, metres of the
## model at scale 1. Hand targets are either "body" points, given in the rest pose and carried along
## with the chest (spine_03), or floor points that stay where they are. The arms reach them with a
## two-bone solver; a crouch lowers the pelvis and bends the knees with the same solver so the feet stay
## where the clip put them.
extends SkeletonModifier3D

const CrowdProps := preload("res://scripts/crowd_props.gd")

const CARRIES := ["sack", "basket_head", "crate", "amphora", "yoke", "bundle", "bucket", "basket_hip", "fish"]
const TASKS := ["sweep", "haul", "goods", "wash", "mend", "chop", "kneel", "load", "inspect"]

var kind := ""
var walking := false
var walk_phase := 0.0           # 0..1 through the walk cycle, for things that swing
var person_seed := 0.0          # 0..1, gives each person its own timing

var _t := 0.0
var _props := {}
var _b := {}                    # bone name -> index
var _rest := {}                 # bone index -> global rest Transform3D
var _ok := false
var _walk_w := 0.0              # eased walking weight

# what the work asks for this frame
var _bow := 0.0                 # forward bend of the spine (rad)
var _twist := 0.0               # turn of the shoulders to the left (rad)
var _crouch := 0.0              # pelvis lowered (m)
var _head := 0.0                # head bowed (rad)
var _r := Vector3.ZERO          # right hand target
var _rp := Vector3.ZERO         # right elbow pole
var _rw := 0.0                  # right hand weight (0 leaves the clip's arm)
var _r_body := true             # the target is a body point
var _l := Vector3.ZERO
var _lp := Vector3.ZERO
var _lw := 0.0
var _l_body := true


## Builds the props of `k` with material `mat`. Returns false when `k` is not a known kind.
func setup(k: String, mat: Material, seed_in: float) -> bool:
	kind = k
	person_seed = seed_in
	_t = seed_in * 100.0
	for c in _props.values():
		c.queue_free()
	_props = {}
	if k == "":
		return true
	if not (k in CARRIES or k in TASKS):
		return false
	_props = CrowdProps.make(k, self, mat)
	return true


func _ready() -> void:
	var sk := get_skeleton()
	if sk == null:
		return
	for i in sk.get_bone_count():
		# a GLTFState that makes a scene again gives its bones a "_2" more each time
		var n := sk.get_bone_name(i)
		while n.ends_with("_2"):
			n = n.left(-2)
		_b[n] = i
		_rest[i] = sk.get_bone_global_rest(i)
	_ok = _b.has("spine_03") and _b.has("hand_r") and _b.has("hand_l") and _b.has("foot_l")


func _process_modification_with_delta(delta: float) -> void:
	if not _ok or kind == "":
		return
	_t += delta
	_walk_w = move_toward(_walk_w, 1.0 if walking else 0.0, delta * 4.0)
	_bow = 0.0
	_twist = 0.0
	_crouch = 0.0
	_head = 0.0
	_rw = 0.0
	_lw = 0.0
	_r_body = true
	_l_body = true
	call("_k_" + kind)
	var sk := get_skeleton()
	_apply_crouch(sk)
	_apply_spine(sk)
	var body := _frame(sk, "spine_03")
	if _rw > 0.0:
		_arm(sk, "upperarm_r", "lowerarm_r", "hand_r", body * _r if _r_body else _r, body * _rp, _rw)
	if _lw > 0.0:
		_arm(sk, "upperarm_l", "lowerarm_l", "hand_l", body * _l if _l_body else _l, body * _lp, _lw)
	call("_p_" + kind, sk, body)


# ---------- the body ----------

## The bone's current global pose against its rest: maps rest-pose points to where they are now.
func _frame(sk: Skeleton3D, bone: String) -> Transform3D:
	var i: int = _b[bone]
	return sk.get_bone_global_pose(i) * (_rest[i] as Transform3D).affine_inverse()


func _gp(sk: Skeleton3D, bone: String) -> Transform3D:
	return sk.get_bone_global_pose(_b[bone])


## Turns `bone` (about its own head) so that its child's head moves onto the line towards `target`.
func _aim(sk: Skeleton3D, bone: int, child: int, target: Vector3) -> void:
	var g := sk.get_bone_global_pose(bone)
	var c := sk.get_bone_global_pose(child).origin
	var from := c - g.origin
	var to := target - g.origin
	if from.length_squared() < 1e-8 or to.length_squared() < 1e-8:
		return
	g.basis = Basis(Quaternion(from.normalized(), to.normalized())) * g.basis
	sk.set_bone_global_pose(bone, g)


## Rotates `bone` by `rot` (in skeleton space) about its head.
func _turn(sk: Skeleton3D, bone: String, rot: Basis) -> void:
	var i: int = _b[bone]
	var g := sk.get_bone_global_pose(i)
	g.basis = rot * g.basis
	sk.set_bone_global_pose(i, g)


## Two bones a -> b -> c reach for `target` with the bend towards `pole`; `w` blends from the clip.
func _two_bone(sk: Skeleton3D, a: int, b: int, c: int, target: Vector3, pole: Vector3, w: float) -> void:
	var pa := sk.get_bone_global_pose(a).origin
	var pb := sk.get_bone_global_pose(b).origin
	var pc := sk.get_bone_global_pose(c).origin
	target = pc.lerp(target, w)
	var l1 := pa.distance_to(pb)
	var l2 := pb.distance_to(pc)
	var to := target - pa
	var d := clampf(to.length(), absf(l1 - l2) + 0.01, (l1 + l2) * 0.999)
	var dir := to.normalized()
	var bend := pole - pa
	bend = bend - dir * bend.dot(dir)
	if bend.length_squared() < 1e-8:
		bend = (pb - pa) - dir * (pb - pa).dot(dir)
	bend = bend.normalized()
	var cos_a := clampf((l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d), -1.0, 1.0)
	var elbow := pa + dir * l1 * cos_a + bend * l1 * sqrt(1.0 - cos_a * cos_a)
	_aim(sk, a, b, elbow)
	_aim(sk, b, c, pa + dir * d)


func _arm(sk: Skeleton3D, upper: String, lower: String, hand: String, target: Vector3, pole: Vector3, w: float) -> void:
	_two_bone(sk, _b[upper], _b[lower], _b[hand], target, pole, w)


## The pelvis goes down by _crouch and the legs bend so the feet stay put.
func _apply_crouch(sk: Skeleton3D) -> void:
	if _crouch <= 0.001:
		return
	var feet := {}
	for side: String in ["l", "r"]:
		feet[side] = sk.get_bone_global_pose(_b["foot_" + side])
	var p := sk.get_bone_global_pose(_b["pelvis"])
	p.origin += Vector3(0.0, -_crouch, -_crouch * 0.35)
	sk.set_bone_global_pose(_b["pelvis"], p)
	for side: String in ["l", "r"]:
		var f: Transform3D = feet[side]
		var thigh: int = _b["thigh_" + side]
		var knee := sk.get_bone_global_pose(thigh).origin + Vector3(0.12 if side == "l" else -0.12, -0.2, 0.6)
		_two_bone(sk, thigh, _b["calf_" + side], _b["foot_" + side], f.origin, knee, 1.0)
		var now := sk.get_bone_global_pose(_b["foot_" + side])
		now.basis = f.basis
		sk.set_bone_global_pose(_b["foot_" + side], now)


func _apply_spine(sk: Skeleton3D) -> void:
	var bow := Basis(Vector3.RIGHT, _bow / 3.0)
	var twist := Basis(Vector3.UP, _twist / 3.0)
	for bone in ["spine_01", "spine_02", "spine_03"]:
		_turn(sk, bone, twist * bow)
	if absf(_head) > 0.001:
		_turn(sk, "neck_01", Basis(Vector3.RIGHT, _head * 0.4))
		_turn(sk, "head", Basis(Vector3.RIGHT, _head * 0.6))


# ---------- helpers for the work ----------

func _set_r(t: Vector3, pole: Vector3, body := true, w := 1.0) -> void:
	_r = t
	_rp = pole
	_r_body = body
	_rw = w


func _set_l(t: Vector3, pole: Vector3, body := true, w := 1.0) -> void:
	_l = t
	_lp = pole
	_l_body = body
	_lw = w


## A smooth wobble in -1..1 with a period of about `period` seconds, its own for each `channel`.
func _wobble(period: float, channel: float) -> float:
	var t := _t / period + channel * 7.31
	return 0.6 * sin(TAU * t) + 0.4 * sin(TAU * t * 2.37 + person_seed * 11.0 + channel)


## 0..1, the place in a cycle of `period` seconds; each person runs a little faster or slower.
func _phase(period: float, offset := 0.0) -> float:
	return fposmod(_t / (period * (0.9 + 0.2 * person_seed)) + offset, 1.0)


## A random number in 0..1 for the n-th step of a person's work.
func _pick(n: int, channel: int) -> float:
	return fposmod(sin(float(n) * 12.9898 + float(channel) * 78.233 + person_seed * 37.719) * 43758.5453, 1.0)


static func _ease(x: float) -> float:
	x = clampf(x, 0.0, 1.0)
	return x * x * (3.0 - 2.0 * x)


func _place(part: String, xf: Transform3D) -> void:
	if _props.has(part):
		_props[part].transform = xf


## A transform whose +Y runs from `a` to `b`, scaled along it by `stretch`.
static func _along(a: Vector3, b: Vector3, stretch := 1.0) -> Transform3D:
	var y := (b - a).normalized()
	var x := y.cross(Vector3.FORWARD if absf(y.dot(Vector3.FORWARD)) < 0.9 else Vector3.RIGHT).normalized()
	var z := x.cross(y)
	return Transform3D(Basis(x, y * stretch, z), a)


func _grip(sk: Skeleton3D, hand: String) -> Vector3:
	var h := _gp(sk, hand)
	return h.origin + h.basis.y.normalized() * 0.07


# ---------- carries ----------

func _k_sack() -> void:
	_bow = 0.06
	_set_r(Vector3(-0.13, 1.66, 0.16), Vector3(-0.6, 1.2, 0.15))


func _p_sack(_sk: Skeleton3D, body: Transform3D) -> void:
	_place("sack", body * Transform3D(Basis(Vector3.RIGHT, PI * 0.5 + 0.25), Vector3(-0.17, 1.6, -0.03)))


func _k_basket_head() -> void:
	_set_r(Vector3(-0.19, 1.86, 0.03), Vector3(-0.7, 1.55, -0.05))


func _p_basket_head(sk: Skeleton3D, _body: Transform3D) -> void:
	var head := _frame(sk, "head")
	_place("basket_head", head * Transform3D(Basis(), Vector3(0.0, 1.83, 0.04)))


func _k_crate() -> void:
	_bow = -0.04
	var bob := 0.01 * sin(TAU * walk_phase * 2.0) * _walk_w
	_set_r(Vector3(-0.2, 1.08 + bob, 0.33), Vector3(-0.6, 1.0, -0.2))
	_set_l(Vector3(0.2, 1.08 + bob, 0.33), Vector3(0.6, 1.0, -0.2))


func _p_crate(sk: Skeleton3D, body: Transform3D) -> void:
	var mid := (_grip(sk, "hand_r") + _grip(sk, "hand_l")) * 0.5
	_place("crate", Transform3D(body.basis.orthonormalized(), mid + body.basis.y.normalized() * 0.02))


func _k_amphora() -> void:
	_set_l(Vector3(0.14, 1.74, 0.12), Vector3(0.6, 1.25, 0.15))


func _p_amphora(_sk: Skeleton3D, body: Transform3D) -> void:
	var tilt := Basis(Vector3.RIGHT, -0.55) * Basis(Vector3.BACK, -0.25)
	_place("amphora", body * Transform3D(tilt, Vector3(0.19, 1.62, -0.07)))


func _k_yoke() -> void:
	_bow = 0.05
	_set_r(Vector3(-0.36, 1.3, -0.02), Vector3(-0.7, 1.35, -0.35))
	_set_l(Vector3(0.36, 1.3, -0.02), Vector3(0.7, 1.35, -0.35))


func _p_yoke(_sk: Skeleton3D, body: Transform3D) -> void:
	var b := body.basis.orthonormalized()
	var mid := body * Vector3(0.0, 1.5, -0.08)
	_place("yoke", Transform3D(b * Basis(Vector3.BACK, PI * 0.5), mid))
	var sway := 0.03 * sin(TAU * walk_phase) * _walk_w
	for side: float in [-1.0, 1.0]:
		var end := mid + b.x * 0.42 * side
		var bucket := end + Vector3(0.0, -0.5, sway)
		var s := "_r" if side < 0.0 else "_l"
		_place("rope" + s, _along(bucket, end, end.distance_to(bucket)))
		_place("bucket" + s, Transform3D(Basis(), bucket))


func _k_bundle() -> void:
	_bow = 0.12
	_set_r(Vector3(-0.1, 1.4, 0.17), Vector3(-0.6, 1.1, 0.1))
	_set_l(Vector3(0.1, 1.4, 0.17), Vector3(0.6, 1.1, 0.1))


func _p_bundle(_sk: Skeleton3D, body: Transform3D) -> void:
	_place("bundle", body * Transform3D(Basis(Vector3.BACK, PI * 0.5) * Basis(Vector3.UP, 0.1), Vector3(0.0, 1.34, -0.22)))


func _k_bucket() -> void:
	var swing := 0.06 * sin(TAU * walk_phase) * _walk_w
	_set_r(Vector3(-0.3, 0.9, 0.04 + swing), Vector3(-0.5, 1.2, -0.4))
	_bow = -0.03
	_twist = 0.04


func _p_bucket(sk: Skeleton3D, _body: Transform3D) -> void:
	_place("bucket", Transform3D(Basis(), _grip(sk, "hand_r") + Vector3(0.0, -0.06, 0.0)))


func _k_basket_hip() -> void:
	_twist = -0.05
	_set_l(Vector3(0.23, 1.1, 0.24), Vector3(0.6, 1.25, -0.25))


func _p_basket_hip(_sk: Skeleton3D, body: Transform3D) -> void:
	_place("basket_hip", body * Transform3D(Basis(Vector3.BACK, 0.25), Vector3(0.29, 1.02, 0.08)))


func _k_fish() -> void:
	_set_r(Vector3(-0.15, 1.6, 0.2), Vector3(-0.6, 1.15, 0.1))


func _p_fish(_sk: Skeleton3D, body: Transform3D) -> void:
	_place("fish", body * Transform3D(Basis(Vector3.RIGHT, PI * 0.5 + 0.35), Vector3(-0.17, 1.6, -0.05)))


# ---------- tasks ----------

## A broom pushed across the floor in strokes from left to right, lifted back.
var _broom_head := Vector3.ZERO
var _broom_top := Vector3.ZERO

func _k_sweep() -> void:
	var ph := _phase(1.8)
	var s := _ease(ph / 0.6) if ph < 0.6 else 1.0 - _ease((ph - 0.6) / 0.4)
	var lift := 0.0 if ph < 0.6 else 0.06 * sin(PI * (ph - 0.6) / 0.4)
	var reach := 0.5 + 0.04 * _wobble(5.0, 1.0)
	_broom_head = Vector3(lerpf(0.24, -0.3, s), lift, reach)
	_broom_top = Vector3(-0.08 + 0.12 * (s - 0.5), 1.3, 0.02)
	_bow = 0.32 * (1.0 - 0.4 * _walk_w)
	_twist = 0.2 * (s - 0.5)
	_head = 0.15
	# the hands hold the handle where an arm can reach it: low hand near the hip, high hand at the chest
	_set_r(_broom_head.lerp(_broom_top, 0.66), Vector3(-0.6, 0.9, 0.2), false)
	_set_l(_broom_head.lerp(_broom_top, 0.9), Vector3(0.5, 1.2, 0.3), false)


func _p_sweep(_sk: Skeleton3D, _body: Transform3D) -> void:
	# the brush is at the handle's far end (y = 1.3)
	var dir := (_broom_top - _broom_head).normalized()
	var xf := _along(_broom_head + dir * 1.3, _broom_head)
	_place("broom", xf)


## Hand over hand on a rope that hangs in front.
const ROPE_AT := Vector3(-0.02, 0.0, 0.36)

func _k_haul() -> void:
	var ys: Array[float] = []
	var outs: Array[float] = []
	for i in 2:
		var ph := _phase(2.4, 0.5 * i)
		if ph < 0.6:
			ys.append(lerpf(1.92, 1.22, _ease(ph / 0.6)))
			outs.append(0.0)
		else:
			var k := (ph - 0.6) / 0.4
			ys.append(lerpf(1.22, 1.92, _ease(k)))
			outs.append(sin(PI * k))
	var pull := 0.5 + 0.5 * sin(TAU * _phase(1.2))
	_bow = -0.1 - 0.05 * pull
	_crouch = 0.02 + 0.03 * pull
	_head = -0.12
	_set_r(ROPE_AT + Vector3(-0.03 - 0.08 * outs[0], ys[0], -0.04 * outs[0]), Vector3(-0.6, 1.2, 0.0), false)
	_set_l(ROPE_AT + Vector3(0.03 + 0.08 * outs[1], ys[1], -0.04 * outs[1]), Vector3(0.6, 1.2, 0.0), false)


func _p_haul(_sk: Skeleton3D, _body: Transform3D) -> void:
	_place("rope", Transform3D(Basis().scaled(Vector3(1.0, 2.5, 1.0)), ROPE_AT + Vector3(0.0, -0.1, 0.0)))


## Picks things off a table in front and lays them down elsewhere, a few seconds a move.
func _k_goods() -> void:
	_bow = 0.3
	_head = 0.3
	for i in 2:
		var dur := 2.6 + 1.8 * _pick(i, 9)
		var t := _t + i * 1.3
		var n := int(floorf(t / dur))
		var k := _ease((t - n * dur) / 0.7)
		var a := _goods_spot(n - 1, i)
		var b := _goods_spot(n, i)
		var p := a.lerp(b, k) + Vector3(0.0, 0.05 * sin(PI * k), 0.0)
		p += Vector3(0.01 * _wobble(0.9, i + 3.0), 0.008 * _wobble(1.3, i + 5.0), 0.0)
		if i == 0:
			_set_r(p, Vector3(-0.6, 1.1, -0.2), false)
		else:
			_set_l(p, Vector3(0.6, 1.1, -0.2), false)
	_twist = 0.12 * ((_r.x + _l.x) * 0.5)


func _goods_spot(n: int, hand: int) -> Vector3:
	var side := -1.0 if hand == 0 else 1.0
	return Vector3(side * lerpf(0.05, 0.3, _pick(n, hand)), lerpf(0.9, 0.98, _pick(n, hand + 4)), lerpf(0.36, 0.52, _pick(n, hand + 7)))


func _p_goods(sk: Skeleton3D, _body: Transform3D) -> void:
	var h := _gp(sk, "hand_r")
	_place("item", Transform3D(h.basis.orthonormalized() * Basis(Vector3.BACK, PI * 0.5), _grip(sk, "hand_r")))


## Scrubs something in a trough in front: hands down in the water, back and forth.
func _k_wash() -> void:
	_bow = 0.6
	_crouch = 0.08
	_head = 0.25
	var amp := 0.06 + 0.02 * _wobble(4.0, 2.0)
	var t := TAU * _t / (0.9 + 0.2 * person_seed)
	_set_r(Vector3(-0.1, 0.66 + 0.02 * cos(t), 0.52 + amp * sin(t)), Vector3(-0.6, 1.0, -0.1), false)
	_set_l(Vector3(0.1, 0.66 + 0.02 * cos(t + PI), 0.52 + amp * sin(t + PI)), Vector3(0.6, 1.0, -0.1), false)


func _p_wash(sk: Skeleton3D, _body: Transform3D) -> void:
	_place("cloth", _along(_grip(sk, "hand_r"), _grip(sk, "hand_l"), 1.0))


## Mends a net held up in front: the hands work close together, knot after knot.
func _k_mend() -> void:
	_bow = 0.1
	_head = 0.35
	var knot := _phase(1.1)
	var pull := sin(PI * knot)
	var drift := Vector3(0.05 * _wobble(6.0, 1.0), 0.04 * _wobble(7.0, 2.0), 0.0)
	_set_r(Vector3(-0.07 - 0.06 * pull, 1.34, 0.34) + drift, Vector3(-0.6, 1.0, -0.1))
	_set_l(Vector3(0.07 + 0.02 * pull, 1.36 + 0.03 * pull, 0.35) + drift, Vector3(0.6, 1.0, -0.1))


func _p_mend(sk: Skeleton3D, _body: Transform3D) -> void:
	var h := _gp(sk, "hand_r")
	_place("shuttle", Transform3D(h.basis.orthonormalized(), _grip(sk, "hand_r")))


## Splits logs on a block in front: the axe goes up over the right shoulder and comes down hard.
var _axe_end := Vector3.ZERO
var _axe_dir := Vector3.UP
const BLOCK_AT := Vector3(0.0, 0.0, 0.92)

func _k_chop() -> void:
	var ph := _phase(2.3)
	var up := 0.0                       # 0 the axe in the log, 1 raised
	if ph < 0.45:
		up = _ease(ph / 0.45)
	elif ph < 0.58:
		var k := (ph - 0.45) / 0.13
		up = 1.0 - k * k
	var end_down := Vector3(-0.02, 0.86, 0.38)
	var dir_down := Vector3(0.0, -0.5, 0.87).normalized()
	var end_up := Vector3(-0.12, 1.5, 0.08)
	var dir_up := Vector3(-0.1, 0.8, -0.55).normalized()
	_axe_end = end_down.lerp(end_up, up)
	_axe_dir = dir_down.slerp(dir_up, up)
	_bow = lerpf(0.42, -0.05, up)
	_crouch = lerpf(0.07, 0.0, up)
	_head = lerpf(0.3, 0.0, up)
	_set_l(_axe_end, Vector3(0.6, 1.0, -0.3), false)
	_set_r(_axe_end + _axe_dir * 0.2, Vector3(-0.6, 1.0, -0.3), false)


func _p_chop(_sk: Skeleton3D, _body: Transform3D) -> void:
	_place("axe", _along(_axe_end, _axe_end + _axe_dir))
	_place("block", Transform3D(Basis(), BLOCK_AT))
	_place("log", Transform3D(Basis(), BLOCK_AT + Vector3(0.0, 0.3, 0.0)))


## Down on its heels at a crate on the floor, sorting what is in it.
const CRATE_AT := Vector3(0.0, 0.0, 0.62)

func _k_kneel() -> void:
	_crouch = 0.36
	_bow = 0.55
	_head = 0.25
	for i in 2:
		var dur := 1.8 + 1.4 * _pick(i, 3)
		var t := _t + i * 0.9
		var n := int(floorf(t / dur))
		var k := _ease((t - n * dur) / 0.6)
		var side := -1.0 if i == 0 else 1.0
		var a := Vector3(side * lerpf(0.04, 0.2, _pick(n - 1, i)), lerpf(0.42, 0.52, _pick(n - 1, i + 2)), lerpf(0.5, 0.62, _pick(n - 1, i + 5)))
		var b := Vector3(side * lerpf(0.04, 0.2, _pick(n, i)), lerpf(0.42, 0.52, _pick(n, i + 2)), lerpf(0.5, 0.62, _pick(n, i + 5)))
		var p := a.lerp(b, k) + Vector3(0.0, 0.06 * sin(PI * k), 0.0)
		if i == 0:
			_set_r(p, Vector3(-0.6, 0.6, -0.2), false)
		else:
			_set_l(p, Vector3(0.6, 0.6, -0.2), false)


func _p_kneel(_sk: Skeleton3D, _body: Transform3D) -> void:
	_place("crate_ground", Transform3D(Basis(), CRATE_AT))


## Heaves a sack up onto something at chest height in front, settles it, takes it back to shift it.
func _k_load() -> void:
	var ph := _phase(3.6)
	var up := 0.0
	if ph < 0.25:
		up = 0.0
	elif ph < 0.5:
		up = _ease((ph - 0.25) / 0.25)
	elif ph < 0.75:
		up = 1.0
	else:
		up = 1.0 - _ease((ph - 0.75) / 0.25)
	var shove := 0.03 * sin(TAU * ph * 4.0) if ph >= 0.5 and ph < 0.75 else 0.0
	var y := lerpf(1.12, 1.36, up)
	var z := lerpf(0.3, 0.52, up) + shove
	_bow = lerpf(0.0, 0.28, up)
	_crouch = 0.05 * sin(PI * clampf((ph - 0.2) / 0.3, 0.0, 1.0))
	_set_r(Vector3(-0.18, y, z), Vector3(-0.6, 1.0, -0.2), false)
	_set_l(Vector3(0.18, y, z), Vector3(0.6, 1.0, -0.2), false)


func _p_load(sk: Skeleton3D, body: Transform3D) -> void:
	var mid := (_grip(sk, "hand_r") + _grip(sk, "hand_l")) * 0.5
	_place("sack", Transform3D(body.basis.orthonormalized() * Basis(Vector3.BACK, PI * 0.5), mid + Vector3(0.0, 0.04, 0.05)))


## Turns a jug in its hands, now and then lifts it to look closer.
func _k_inspect() -> void:
	var dur := 7.0 + 3.0 * person_seed
	var ph := fposmod(_t, dur) / dur
	var lift := _ease((ph - 0.55) / 0.1) * (1.0 - _ease((ph - 0.85) / 0.1))
	var turn := 0.03 * _wobble(2.5, 4.0)
	var c := Vector3(turn, lerpf(1.12, 1.34, lift), lerpf(0.3, 0.34, lift))
	_head = lerpf(0.35, 0.1, lift)
	_bow = 0.08
	_set_r(c + Vector3(-0.08, 0.0, 0.0), Vector3(-0.6, 1.0, -0.2))
	_set_l(c + Vector3(0.08, -0.02, 0.0), Vector3(0.6, 1.0, -0.2))


func _p_inspect(sk: Skeleton3D, _body: Transform3D) -> void:
	var mid := (_grip(sk, "hand_r") + _grip(sk, "hand_l")) * 0.5
	_place("jug", Transform3D(Basis(Vector3.UP, _t * 0.6), mid + Vector3(0.0, 0.03, 0.0)))
