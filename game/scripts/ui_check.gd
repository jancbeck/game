## Check run for the interface, with a window: the satchel with an item and its notice and the F1
## quest panel, the pad's selection label on a hotspot, and a conversation with the first response
## highlighted for the pad. Saves screenshots to game/shots/.
##   Godot --path game --audio-driver Dummy -- --no-intro --ui-check
extends Node


func _ready() -> void:
	var m := get_parent()
	await get_tree().create_timer(2.0).timeout
	m.inventory.add("tally_stick")
	m.inventory_ui.toast("Taken: Tally stick")
	m.inventory_ui.open()
	m.quest_panel.show()
	await _shot("ui_satchel")
	m.inventory_ui.close()
	m.quest_panel.hide()
	m.pad.use_pad(true)
	m.player.global_position = m.nav.nav_point(Vector3(0.5, 0.0, 3.0))
	m.pad.select_step(Vector2.RIGHT)
	await get_tree().create_timer(0.5).timeout
	await _shot("ui_pad_select")
	m.pad.select_step(Vector2.RIGHT)
	await get_tree().create_timer(0.5).timeout
	await _shot("ui_pad_select2")
	m.interaction.set_selected(null)
	m.npcs[0].talk()
	await get_tree().create_timer(1.5).timeout
	await _shot("ui_dialogue_pad")
	get_tree().quit()


func _shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://shots"))
	get_viewport().get_texture().get_image().save_png(ProjectSettings.globalize_path("res://shots/%s.png" % name))
	print("shot ", name)
