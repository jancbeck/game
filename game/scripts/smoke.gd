## Headless smoke test of the game: loads main.tscn, runs it for FRAMES frames, checks that the
## data loaded and the main parts exist, prints one SMOKE line and quits with 0 or 1.
##
##   Godot --headless --path game --script res://scripts/smoke.gd
##
## scripts/game.py check runs it and also fails on any SCRIPT ERROR in the output.
extends SceneTree

const FRAMES := 90

var main: Node
var frames := 0


func _initialize() -> void:
	var packed: PackedScene = load("res://main.tscn")
	if packed == null:
		printerr("SMOKE cannot load res://main.tscn")
		quit(1)
		return
	main = packed.instantiate()
	root.add_child(main)


func _process(_delta: float) -> bool:
	frames += 1
	if main == null or frames < FRAMES:
		return false
	var problems: Array[String] = []
	var data = main.get("data")
	if data == null or data.scene.is_empty():
		problems.append("scene.json did not load")
	elif data.hotspots.is_empty():
		problems.append("hotspots.json did not load")
	for part in ["view", "compositor", "nav", "player", "ui", "interaction", "audio"]:
		if main.get(part) == null:
			problems.append("main.%s is missing" % part)
	var hotspots: int = data.hotspots.size() if data != null else 0
	print("SMOKE %d frames, %d hotspots, %d nodes, %s" % [frames, hotspots, _count(root),
		"ok" if problems.is_empty() else "; ".join(problems)])
	quit(0 if problems.is_empty() else 1)
	return true


func _count(n: Node) -> int:
	var c := 1
	for k in n.get_children():
		c += _count(k)
	return c
