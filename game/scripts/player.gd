## Placeholder garrison man: a 1.8 m low-poly figure that walks a baked navmesh at 1.4 m/s.
extends Node3D

signal arrived

const SPEED := 1.4
const TURN_RATE := 10.0

var agent: NavigationAgent3D
var walking := false
var _phase := 0.0
var _legs: Array[Node3D] = []
var _arms: Array[Node3D] = []


func _ready() -> void:
	_build_body()
	agent = NavigationAgent3D.new()
	agent.radius = 0.3
	agent.height = 1.8
	agent.path_desired_distance = 0.12
	agent.target_desired_distance = 0.1
	agent.avoidance_enabled = false
	add_child(agent)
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


func walk_to(target: Vector3) -> void:
	agent.target_position = target
	walking = true


func stop() -> void:
	walking = false
	agent.target_position = global_position


func face(point: Vector3) -> void:
	var d := point - global_position
	d.y = 0.0
	if d.length() > 0.01:
		rotation.y = atan2(-d.x, -d.z)


func _physics_process(delta: float) -> void:
	if not walking:
		_animate(delta, false)
		return
	if agent.is_navigation_finished():
		walking = false
		_animate(delta, false)
		arrived.emit()
		return
	# the figure stays on the floor; navmesh polygons sit a cell above it (path_height_offset)
	var next := agent.get_next_path_position()
	var flat := Vector3(next.x - global_position.x, 0.0, next.z - global_position.z)
	if flat.length() > 0.001:
		var dir := flat.normalized()
		global_position += dir * min(SPEED * delta, flat.length())
		# the model faces -Z
		var yaw := atan2(-dir.x, -dir.z)
		rotation.y = lerp_angle(rotation.y, yaw, min(1.0, delta * TURN_RATE))
	_animate(delta, true)


func _animate(delta: float, moving: bool) -> void:
	if moving:
		_phase += delta * SPEED / 0.7 * PI  # one stride of 0.7 m per half cycle
	else:
		_phase = lerp(_phase, round(_phase / PI) * PI, min(1.0, delta * 8.0))
	var swing := sin(_phase) * 0.45
	for i in _legs.size():
		_legs[i].rotation.x = swing * (1.0 if i == 0 else -1.0)
	for i in _arms.size():
		_arms[i].rotation.x = -swing * 0.7 * (1.0 if i == 0 else -1.0)


func _mat(color: Color, rough := 0.85) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = rough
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
	var wool := _mat(Color(0.30, 0.27, 0.22))
	var jerkin := _mat(Color(0.22, 0.15, 0.10), 0.7)
	var hose := _mat(Color(0.16, 0.16, 0.17))
	var boots := _mat(Color(0.10, 0.08, 0.06), 0.6)
	var skin := _mat(Color(0.62, 0.45, 0.36), 0.6)
	var hood := _mat(Color(0.25, 0.27, 0.24))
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
