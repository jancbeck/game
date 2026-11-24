## Hover name near the cursor, and a dialogue column on the right in the manner of Disco Elysium:
## a dark scrolling log of plain serif text, the speaker in capitals, numbered responses below.
## In a conversation a small portrait of the speaker sits at the top of the column.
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
var portrait: TextureRect
var choices: Array = []           # option labels; empty = the single [Leave.] of a look-text
var pad_mode := false             # a controller is in use: the first response is highlighted
var _on_choice: Callable
var _hot := -1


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
	portrait = TextureRect.new()
	portrait.custom_minimum_size = Vector2(240, 240)
	portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	portrait.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	portrait.visible = false
	box.add_child(portrait)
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
	option.meta_underlined = false
	option.meta_clicked.connect(func(meta): _pick(int(str(meta))))
	option.meta_hover_started.connect(func(meta): _hot = int(str(meta)); _draw_option())
	option.meta_hover_ended.connect(func(_meta): _hot = -1; _draw_option())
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


## A line in the log; without a speaker it is narration.
func say(speaker: String, text: String) -> void:
	history.append("[color=%s]%s[/color] — %s" % [SPEAKER, speaker.to_upper(), text] if speaker != "" else text)
	# earlier entries stay above, dimmed, like a running log
	var parts: Array[String] = []
	for i in history.size():
		var line := history[i]
		if i < history.size() - 1:
			line = "[color=#8a857c]%s[/color]" % line.replace("[color=%s]" % SPEAKER, "[color=#8a7a5c]")
		parts.append(line)
	log_text.text = "\n\n".join(parts)
	_draw_option()
	panel.visible = true
	hover.visible = false


## Start a conversation: a fresh log and the speaker's portrait at the top of the column.
func begin_conversation(face: Texture2D) -> void:
	history.clear()
	portrait.texture = face
	portrait.visible = face != null


func set_portrait(face: Texture2D) -> void:
	portrait.texture = face


## Numbered responses; on_choice gets the index of the one picked.
func set_options(labels: Array, on_choice: Callable) -> void:
	choices = labels
	_on_choice = on_choice
	_hot = 0 if pad_mode else -1
	_draw_option()


## The responses stay hidden while a speaker is still talking.
func set_options_visible(on: bool) -> void:
	option.visible = on


## Controller: step the highlighted response (wraps).
func move_option(step: int) -> void:
	var n := maxi(choices.size(), 1)
	_hot = posmod(_hot + step, n) if _hot >= 0 else (0 if step > 0 else n - 1)
	_draw_option()


## Controller: pick the highlighted response.
func confirm_option() -> void:
	if option.visible:
		_pick(maxi(_hot, 0))


func _draw_option() -> void:
	var labels: Array = choices if not choices.is_empty() else ["[Leave.]"]
	var rows: Array[String] = []
	for i in labels.size():
		var col := "#f08a6a" if i == _hot else OPTION
		rows.append("[url=%d][color=%s]%d. %s[/color][/url]" % [i, col, i + 1, labels[i]])
	option.text = "\n".join(rows)


func _pick(i: int) -> void:
	_hot = -1
	if choices.is_empty() or not _on_choice.is_valid():
		close()
	elif i >= 0 and i < choices.size():
		_on_choice.call(i)


func _unhandled_input(event: InputEvent) -> void:
	if panel.visible and option.visible and event is InputEventKey and event.pressed:
		var i: int = event.keycode - KEY_1
		if i >= 0 and i < maxi(choices.size(), 1):
			_pick(i)


func is_open() -> bool:
	return panel.visible


func close() -> void:
	if panel.visible:
		panel.visible = false
		portrait.visible = false
		option.visible = true
		choices = []
		_on_choice = Callable()
		closed.emit()


## Fade the screen to black (alpha 1) or back (0).
func fade_to(alpha: float, seconds: float) -> void:
	if seconds <= 0.0:
		fade.modulate.a = alpha
		return
	var tw := create_tween()
	tw.tween_property(fade, "modulate:a", alpha, seconds)
	await tw.finished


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
