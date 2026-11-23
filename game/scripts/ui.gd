## Hover name near the cursor, and a dialogue column on the right in the manner of Disco Elysium:
## a dark scrolling log of plain serif text, the speaker in capitals, numbered responses below.
extends CanvasLayer

signal closed

const INK := Color(0.86, 0.83, 0.76)
const SPEAKER := "#d9b77a"
const OPTION := "#c8553d"

var font: SystemFont
var hover: Label
var panel: PanelContainer
var log_text: RichTextLabel
var option: RichTextLabel
var history: Array[String] = []
var fade: ColorRect
var card: Label
var busy := false
var tags: Array[Label] = []


func _ready() -> void:
	layer = 10
	font = SystemFont.new()
	font.font_names = PackedStringArray(["Georgia", "Baskerville", "Libre Baskerville", "Times New Roman", "serif"])
	font.antialiasing = TextServer.FONT_ANTIALIASING_GRAY

	hover = Label.new()
	hover.add_theme_font_override("font", font)
	hover.add_theme_font_size_override("font_size", 28)
	hover.add_theme_color_override("font_color", INK)
	hover.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9))
	hover.add_theme_constant_override("outline_size", 8)
	hover.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hover.visible = false
	add_child(hover)

	panel = PanelContainer.new()
	panel.anchor_left = 1.0
	panel.anchor_right = 1.0
	panel.anchor_top = 0.0
	panel.anchor_bottom = 1.0
	panel.offset_left = -680
	panel.offset_right = -40
	panel.offset_top = 40
	panel.offset_bottom = -40
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.035, 0.035, 0.04, 0.88)
	sb.border_color = Color(0.55, 0.45, 0.3, 0.5)
	sb.border_width_left = 2
	sb.content_margin_left = 30
	sb.content_margin_right = 26
	sb.content_margin_top = 28
	sb.content_margin_bottom = 26
	panel.add_theme_stylebox_override("panel", sb)
	panel.visible = false
	add_child(panel)

	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 22)
	panel.add_child(box)
	log_text = _rich(27)
	log_text.size_flags_vertical = Control.SIZE_EXPAND_FILL
	log_text.scroll_following = true
	box.add_child(log_text)
	var rule := ColorRect.new()
	rule.color = Color(0.55, 0.45, 0.3, 0.35)
	rule.custom_minimum_size = Vector2(0, 1)
	box.add_child(rule)
	option = _rich(27)
	option.fit_content = true
	option.mouse_filter = Control.MOUSE_FILTER_STOP
	option.gui_input.connect(_on_option_input)
	option.mouse_entered.connect(func(): _draw_option(true))
	option.mouse_exited.connect(func(): _draw_option(false))
	box.add_child(option)

	fade = ColorRect.new()
	fade.color = Color.BLACK
	fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	fade.modulate.a = 0.0
	add_child(fade)
	card = Label.new()
	card.set_anchors_preset(Control.PRESET_FULL_RECT)
	card.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	card.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	card.add_theme_font_override("font", font)
	card.add_theme_font_size_override("font_size", 60)
	card.add_theme_color_override("font_color", INK)
	card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	card.modulate.a = 0.0
	add_child(card)


func _rich(size: int) -> RichTextLabel:
	var r := RichTextLabel.new()
	r.bbcode_enabled = true
	r.add_theme_font_override("normal_font", font)
	r.add_theme_font_override("bold_font", font)
	r.add_theme_font_size_override("normal_font_size", size)
	r.add_theme_font_size_override("bold_font_size", size)
	r.add_theme_color_override("default_color", INK)
	r.add_theme_constant_override("line_separation", 5)
	return r


func show_hover(text: String, pos: Vector2) -> void:
	hover.visible = text != "" and not panel.visible
	if hover.visible:
		hover.text = text
		hover.reset_size()
		var vp := get_viewport().get_visible_rect().size
		hover.position = (pos + Vector2(18, 14)).clamp(Vector2.ZERO, vp - hover.size)


## Names of every interactable at their screen positions (while Tab is held); [] hides them.
func show_tags(items: Array) -> void:
	while tags.size() < items.size():
		var l := Label.new()
		l.add_theme_font_override("font", font)
		l.add_theme_font_size_override("font_size", 22)
		l.add_theme_color_override("font_color", Color(INK, 0.85))
		l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
		l.add_theme_constant_override("outline_size", 7)
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(l)
		move_child(l, 0)
		tags.append(l)
	for i in tags.size():
		var on := i < items.size() and not panel.visible
		tags[i].visible = on
		if on:
			tags[i].text = items[i][0]
			tags[i].reset_size()
			tags[i].position = items[i][1] - Vector2(tags[i].size.x * 0.5, tags[i].size.y + 6)


func say(speaker: String, text: String) -> void:
	history.append("[color=%s]%s[/color] — %s" % [SPEAKER, speaker.to_upper(), text])
	# earlier entries stay above, dimmed, like a running log
	var parts: Array[String] = []
	for i in history.size():
		var line := history[i]
		if i < history.size() - 1:
			line = "[color=#8a857c]%s[/color]" % line.replace("[color=%s]" % SPEAKER, "[color=#8a7a5c]")
		parts.append(line)
	log_text.text = "\n\n".join(parts)
	_draw_option(false)
	panel.visible = true
	hover.visible = false


func _draw_option(hot: bool) -> void:
	var col := "#f08a6a" if hot else OPTION
	option.text = "[color=%s]1. [Leave.][/color]" % col


func _on_option_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		close()


func _unhandled_input(event: InputEvent) -> void:
	if panel.visible and event is InputEventKey and event.pressed and event.keycode == KEY_1:
		close()


func is_open() -> bool:
	return panel.visible


func close() -> void:
	if panel.visible:
		panel.visible = false
		closed.emit()


## Fade to black, show a title card, fade back. `midway` runs while the screen is black.
func title_card(text: String, midway: Callable = Callable()) -> void:
	busy = true
	hover.visible = false
	card.text = text
	var tw := create_tween()
	tw.tween_property(fade, "modulate:a", 1.0, 0.6)
	tw.tween_property(card, "modulate:a", 1.0, 0.4)
	tw.tween_interval(1.6)
	tw.tween_property(card, "modulate:a", 0.0, 0.4)
	if midway.is_valid():
		tw.tween_callback(midway)
	tw.tween_property(fade, "modulate:a", 0.0, 0.7)
	await tw.finished
	busy = false
