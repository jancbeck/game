## Where a location's scene.json lives. The start location (config.json -> start, the courtyard)
## keeps config.json -> data; any other location <name> is exported to
## locations/<name>/data/scene.json, with every path inside it relative to game/ like the courtyard's.
extends RefCounted

const DEFAULT_START := "courtyard"

## name -> data path, for checks that need a location without an export.
static var overrides := {}


static func start(config: Dictionary) -> String:
	return config.get("start", DEFAULT_START)


static func data_path(config: Dictionary, name: String) -> String:
	if overrides.has(name):
		return overrides[name]
	if name == start(config):
		return config.get("data", "data/scene.json")
	return "locations/%s/data/scene.json" % name


static func exists(config: Dictionary, name: String) -> bool:
	return name != "" and FileAccess.file_exists("res://" + data_path(config, name))
