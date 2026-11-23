## Real-time lights for the figure and the crows, from scene.json -> lights. Each light belongs to
## the light group whose anchor is nearest (within 3 m, or the light's own "group" key) and follows
## that group's intensity, so the figure flickers with the fire it stands by. Open fires also move
## their light a few cm, as anim.py does.
extends Node3D

const SceneData := preload("res://scripts/scene_data.gd")
const Curves := preload("res://scripts/curves.gd")
const LIGHT_GAIN := 0.012      # Godot energy per Blender watt (inverse-square falloff on both sides)

var lights: Array = []         # [{node, energy, pos, group, seed, curve}]
var compositor


func setup(data: SceneData, comp) -> void:
	compositor = comp
	var linked := 0
	for i in data.scene.get("lights", []).size():
		var l: Dictionary = data.scene.lights[i]
		var o := OmniLight3D.new()
		o.name = l.name
		o.position = SceneData.v3(l.position)
		o.light_color = Color(l.color[0], l.color[1], l.color[2])
		o.light_energy = l.watts * LIGHT_GAIN
		o.omni_range = l.reach_m
		o.omni_attenuation = 2.0
		o.light_size = l.radius_m
		o.shadow_enabled = l.watts >= 100.0 and not l.get("inside_wall", false)
		o.light_specular = 0.3
		add_child(o)
		var g = null
		if l.get("group"):
			for cand in comp.groups:
				if cand.id == l.group:
					g = cand
		else:
			g = comp.nearest_group(o.position, 3.0)
		if g:
			linked += 1
		lights.append({node = o, energy = o.light_energy, pos = o.position, group = g.id if g else null,
			curve = g.curve if g else "", seed = (g.seed if g else 0) + 31 * i})
	print("lights: %d, %d following a light group" % [lights.size(), linked])


func update(t: float) -> void:
	for l in lights:
		if l.group == null:
			continue
		l.node.light_energy = l.energy * compositor.intensity(l.group)
		if l.curve == "fire":
			var lv: float = compositor.level(l.group)
			var s: int = l.seed
			var jig := 0.035
			l.node.position = l.pos + Vector3(jig * Curves.fbm(t * 2.0, s + 1, 2),
				jig * (0.5 * Curves.fbm(t * 2.5, s + 3, 2) + 1.2 * (lv - 1.0)),
				-jig * Curves.fbm(t * 2.0, s + 2, 2))
