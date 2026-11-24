## Check run for people: talks to the first NPC (or `--npc-check=<id>`) and saves screenshots of
## the figure, a line in progress, a response picked, and the listening loop.
##   Godot --path game --audio-driver Dummy -- --no-intro --npc-check[=<id>]
extends Node


func _ready() -> void:
	var m := get_parent()
	await get_tree().create_timer(2.0).timeout
	var n = m.npcs[0]
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--npc-check="):
			n = m.npc_by_id(arg.substr(12))
	await _shot("npc_figure")
	m.player.global_position = m.nav.nav_point(n.stand_point())
	m.interaction.pending = {npc = n}
	m.interaction._on_arrived()
	await get_tree().create_timer(2.5).timeout
	await _shot("npc_talking")
	m.ui._pick(1)
	await get_tree().create_timer(3.0).timeout
	await _shot("npc_answer")
	await get_tree().create_timer(9.0).timeout
	await _shot("npc_listening")
	get_tree().quit()


func _shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://shots"))
	get_viewport().get_texture().get_image().save_png(ProjectSettings.globalize_path("res://shots/%s.png" % name))
	print("shot ", name)
