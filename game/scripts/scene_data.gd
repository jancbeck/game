## Loads game/config.json and the scene.json it names; resolves data paths and file formats.
##
## Every path inside scene.json is relative to game/. Files are read raw at run time
## (the asset folders carry a .gdignore), so a new export shows up on the next run.
extends RefCounted

const Locations := preload("res://scripts/locations.gd")

var config: Dictionary
var scene: Dictionary
var hotspots: Array = []
var data_path: String
var location: String


## `loc` names the location to load ("" = the start location of config.json).
func _init(loc := "") -> void:
	config = _json("config.json")
	location = loc if loc != "" else Locations.start(config)
	data_path = Locations.data_path(config, location)
	if location == Locations.start(config):
		for arg in OS.get_cmdline_user_args():
			if arg.begins_with("--data="):
				data_path = arg.substr(7)
	scene = _json(data_path)
	var hs := data_path.get_base_dir().path_join("hotspots.json")
	hotspots = _json(hs) if FileAccess.file_exists(res(hs)) else []
	print("data: %s: %s (%s)" % [location, data_path, "STAND-IN" if data_path.begins_with("assets_stub") else "export"])


static func res(path: String) -> String:
	return "res://" + path


static func abs_path(path: String) -> String:
	return ProjectSettings.globalize_path("res://" + path)


static func _json(path: String) -> Variant:
	var text := FileAccess.get_file_as_string(res(path))
	if text == "":
		push_error("cannot read " + path)
		return {}
	return JSON.parse_string(text)


static func v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func has(key: String) -> bool:
	return scene.has(key) and scene[key] != null


## Image from a data path: PNG, EXR (editor builds) or anything else Image can read.
static func image(path: String) -> Image:
	if path == null or path == "":
		return null
	var img := Image.load_from_file(abs_path(path))
	if img == null:
		push_error("cannot load image " + path)
	return img


## float32 little-endian raw image (depth.f32 and friends).
static func f32_image(path: String, w: int, h: int) -> Image:
	var bytes := FileAccess.get_file_as_bytes(res(path))
	if bytes.size() != w * h * 4:
		push_error("%s: %d bytes, expected %d x %d floats" % [path, bytes.size(), w, h])
		return null
	return Image.create_from_data(w, h, false, Image.FORMAT_RF, bytes)


## Frame size in pixels (the camera resolution of the export).
func frame_size() -> Vector2i:
	var r: Array = scene.camera.get("resolution", [2560, 1440])
	return Vector2i(int(r[0]), int(r[1]))
