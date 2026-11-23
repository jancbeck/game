## Placeholder garrison man: a 1.8 m low-poly figure that walks the navmesh at 1.75 m/s, on any level.
## The gait is matched to the speed: a step of STEP_M at SPEED (2.2 steps a second), and `step`
## fires as each foot comes down, with the foot's position, for the footstep sounds.
extends Node3D

signal arrived
signal step(foot: Vector3)

const SPEED := 1.75         # m/s along the ground
const STEP_M := 0.78        # step length at SPEED (a brisk walk for a 1.8 m man)
const CLIMB := 0.6          # m/s on a ladder (a link with little horizontal run)
const TURN_RATE := 10.0

var nav                     # navigation.gd
var palette := {}           # colour overrides for other figures: wool, jerkin, hose, skin, hood
var walking := false
var _path := PackedVector3Array()
var _next := 0
var _phase := 0.0
var _legs: Array[Node3D] = []
var _arms: Array[Node3D] = []


func _ready() -> void:
	_build_body()
	var blob := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(0.9, 0.9)
	quad.orientation = PlaneMesh.FACE_Y
	blob.mesh = quad
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/blob_shadow.gdshader")
	blob.material_override = mat
	blob.position.y = 0.02
	blob.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(blob)


## Walk the navmesh path to target; returns false when there is no path.
func walk_to(target: Vector3) -> bool:
	_path = nav.path(global_position, target)
	_next = 1
	walking = _path.size() >= 2
	return walking


func stop() -> void:
	walking = false
	_path = PackedVector3Array()


func face(point: Vector3) -> void:
	var d := point - global_position
	d.y = 0.0
	if d.length() > 0.01:
		rotation.y = atan2(-d.x, -d.z)


## Follows the path polyline in 3D, so the feet go up stairs and ramps with the path's heights.
func _physics_process(delta: float) -> void:
	if not walking:
		_animate(delta, false)
		return
	var budget := SPEED * delta
	var moved := false
	while budget > 0.0 and _next < _path.size():
		var target := _path[_next]
		var d := target - global_position
		var run := Vector2(d.x, d.z).length()
		if run > 0.001:
			var dir := Vector3(d.x, 0.0, d.z) / run
			rotation.y = lerp_angle(rotation.y, atan2(-dir.x, -dir.z), minf(1.0, delta * TURN_RATE))
		# horizontal speed on the ground; a near-vertical step (ladder) climbs at CLIMB
		var cost := run if run > absf(d.y) * 0.3 else absf(d.y) * SPEED / CLIMB
		if cost <= budget:
			global_position = target
			budget -= cost
			_next += 1
		else:
			global_position += d * (budget / cost)
			budget = 0.0
		moved = true
	_animate(delta, moved)
	if _next >= _path.size():
		walking = false
		arrived.emit()


func _animate(delta: float, moving: bool) -> void:
	if moving:
		var before := floori(_phase / PI)
		_phase += delta * SPEED / STEP_M * PI  # one step per half cycle
		if floori(_phase / PI) != before:
			# the leading leg is the one that swung forward; its foot lands ahead of the hips
			var side := 0.1 if (floori(_phase / PI) % 2 == 0) else -0.1
			step.emit(global_position + global_basis * Vector3(side, 0.0, -0.25))
	else:
		_phase = lerp(_phase, round(_phase / PI) * PI, min(1.0, delta * 8.0))
	var swing := sin(_phase) * 0.45
	for i in _legs.size():
		_legs[i].rotation.x = swing * (1.0 if i == 0 else -1.0)
	for i in _arms.size():
		_arms[i].rotation.x = -swing * 0.7 * (1.0 if i == 0 else -1.0)


## Cloth and leather with a rim from lights behind the figure, so the fire it faces outlines it.
func _mat(color: Color, rough := 0.85) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = rough
	m.rim_enabled = true
	m.rim = 0.3
	m.rim_tint = 0.3
	return m


func _part(mesh: Mesh, mat: Material, pos: Vector3, parent: Node3D = self) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = pos
	parent.add_child(mi)
	return mi


func _capsule(r: float, h: float) -> CapsuleMesh:
	var c := CapsuleMesh.new()
	c.radius = r
	c.height = h
	c.radial_segments = 10
	c.rings = 3
	return c


## Head top at 1.80 m. Wool tunic, leather jerkin, hood, dark hose and boots.
func _build_body() -> void:
	var wool := _mat(palette.get("wool", Color(0.30, 0.27, 0.22)))
	var jerkin := _mat(palette.get("jerkin", Color(0.22, 0.15, 0.10)), 0.7)
	var hose := _mat(palette.get("hose", Color(0.16, 0.16, 0.17)))
	var boots := _mat(Color(0.10, 0.08, 0.06), 0.6)
	var skin := _mat(palette.get("skin", Color(0.62, 0.45, 0.36)), 0.6)
	var hood := _mat(palette.get("hood", Color(0.25, 0.27, 0.24)))
	for side in [-1.0, 1.0]:
		var hip := Node3D.new()
		hip.position = Vector3(0.1 * side, 0.9, 0.0)
		add_child(hip)
		_part(_capsule(0.075, 0.85), hose, Vector3(0, -0.43, 0), hip)
		var boot := BoxMesh.new()
		boot.size = Vector3(0.11, 0.1, 0.26)
		_part(boot, boots, Vector3(0, -0.85, -0.05), hip)
		_legs.append(hip)
	var torso := _capsule(0.2, 0.72)
	_part(torso, wool, Vector3(0, 1.22, 0))
	var vest := BoxMesh.new()
	vest.size = Vector3(0.36, 0.42, 0.26)
	_part(vest, jerkin, Vector3(0, 1.3, 0))
	var belt := CylinderMesh.new()
	belt.top_radius = 0.205
	belt.bottom_radius = 0.205
	belt.height = 0.05
	_part(belt, boots, Vector3(0, 1.05, 0))
	for side in [-1.0, 1.0]:
		var shoulder := Node3D.new()
		shoulder.position = Vector3(0.25 * side, 1.47, 0.0)
		add_child(shoulder)
		_part(_capsule(0.055, 0.62), wool, Vector3(0, -0.29, 0), shoulder)
		var hand := SphereMesh.new()
		hand.radius = 0.045
		hand.height = 0.09
		_part(hand, skin, Vector3(0, -0.62, 0), shoulder)
		_arms.append(shoulder)
	var head := SphereMesh.new()
	head.radius = 0.11
	head.height = 0.24
	_part(head, skin, Vector3(0, 1.66, -0.01))
	# hood over the back and top of the head, the face open toward -Z
	var cowl := SphereMesh.new()
	cowl.radius = 0.135
	cowl.height = 0.27
	_part(cowl, hood, Vector3(0, 1.67, 0.03))
	var cape := BoxMesh.new()
	cape.size = Vector3(0.44, 0.1, 0.3)
	_part(cape, hood, Vector3(0, 1.5, 0.02))
