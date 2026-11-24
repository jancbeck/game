## Check run for the interface, with a window: the satchel with an item and its notice and the F1
## quest panel, the pad's selection label on a hotspot, a conversation with the first response
## highlighted for the pad, the character sheet and the journal, and a conversation of skill voices
## and check options (fresh, failed and locked, passed). Saves screenshots to game/shots/.
##   Godot --path game --audio-driver Dummy -- --no-intro --ui-check
extends Node

const SystemsCheck := preload("res://scripts/systems_check.gd")
const Dialogue := preload("res://scripts/dialogue.gd")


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
	m.ui.close()
	m.pad.use_pad(false)
	await _skills(m)
	get_tree().quit()


## The character sheet, the journal, and a conversation with skill checks.
func _skills(m: Node) -> void:
	var sk = m.skills
	m.journal.update("rider", "Marl wants to know who came through the gate tonight. Start at the stable.")
	m.journal.update("bell", "Somebody tied the bell rope up with a strip of linen.")
	m.journal.update("tally", "Count the spears on the rack.")
	m.journal.finish("tally")
	m.sheet_ui.open("sheet")
	m.sheet_ui.select(2)
	await get_tree().create_timer(0.3).timeout
	await _shot("ui_sheet")
	m.sheet_ui.open("journal")
	await get_tree().create_timer(0.3).timeout
	await _shot("ui_journal")
	m.sheet_ui.close()
	# a seed under which the first press fails and the count succeeds
	var press := Dialogue.check_key("showcase", "authority", 12, "white")
	var count := Dialogue.check_key("showcase", "logic", 10, "white")
	for seed in 500:
		sk.dice_seed = seed
		sk.rolls.clear()
		if not sk.roll(press, "authority", 12, "white").success and sk.roll(count, "logic", 10, "white").success:
			break
	sk.rolls.clear()
	var d := SystemsCheck.fixture_dialogue(m)
	m.ui.begin_conversation(m.npcs[0]._idle)
	d._begin("showcase", "marl", "")
	await get_tree().create_timer(2.5).timeout
	await _shot("ui_checks_offered")
	m.ui._pick(0)
	await get_tree().create_timer(2.0).timeout
	await _shot("ui_checks_failed")
	m.ui._pick(2)
	await get_tree().create_timer(2.0).timeout
	await _shot("ui_checks_rolled")


func _shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://shots"))
	get_viewport().get_texture().get_image().save_png(ProjectSettings.globalize_path("res://shots/%s.png" % name))
	print("shot ", name)
