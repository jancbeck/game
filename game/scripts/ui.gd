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


func _ready() -> void:
	layer = 10
	font = SystemFont.new()
	font.font_names = PackedStringArray(["Georgia", "Baskerville", "Libre Baskerville", "Times New Roman", "serif"])
	font.antialiasing = TextServer.FONT_ANTIALIASING_GRAY

	hover = Label.new()
	hover.add_theme_font_override("font", font)
	hover.add_theme_font_size_override("font_size", 20)
	hover.add_theme_color_override("font_color", INK)
	hover.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9))
	hover.add_theme_constant_override("outline_size", 6)
	hover.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hover.visible = false
	add_child(hover)

	panel = PanelContainer.new()
	panel.anchor_left = 1.0
	panel.anchor_right = 1.0
	panel.anchor_top = 0.0
	panel.anchor_bottom = 1.0
	panel.offset_left = -470
	panel.offset_right = -28
	panel.offset_top = 28
	panel.offset_bottom = -28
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
	log_text = _rich(19)
	log_text.size_flags_vertical = Control.SIZE_EXPAND_FILL
	log_text.scroll_following = true
	box.add_child(log_text)
	var rule := ColorRect.new()
	rule.color = Color(0.55, 0.45, 0.3, 0.35)
	rule.custom_minimum_size = Vector2(0, 1)
	box.add_child(rule)
	option = _rich(19)
	option.fit_content = true
	option.mouse_filter = Control.MOUSE_FILTER_STOP
	option.gui_input.connect(_on_option_input)
	option.mouse_entered.connect(func(): _draw_option(true))
	option.mouse_exited.connect(func(): _draw_option(false))
	box.add_child(option)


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
