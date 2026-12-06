## The baked navmesh as a grid of 0.1 m cells, so "is this point walkable" costs a lookup. The
## NavigationServer answers the same question in about 35 us, too slow for fifty people every
## frame. A cell is free when its centre lies inside a navmesh polygon (the polygons already keep
## the agent radius from walls and props). Flat locations only: the grid has no height.
extends RefCounted

const CELL := 0.1

var origin := Vector2.ZERO     # world x, z of the grid's corner
var width := 0
var height := 0
var _free := PackedByteArray()


## Rasterises every polygon of `mesh` (x, z plane).
func build(mesh: NavigationMesh) -> void:
	var verts := mesh.get_vertices()
	var lo := Vector2(INF, INF)
	var hi := Vector2(-INF, -INF)
	for v in verts:
		lo = Vector2(minf(lo.x, v.x), minf(lo.y, v.z))
		hi = Vector2(maxf(hi.x, v.x), maxf(hi.y, v.z))
	origin = lo - Vector2(CELL, CELL)
	width = int((hi.x - lo.x) / CELL) + 3
	height = int((hi.y - lo.y) / CELL) + 3
	_free = PackedByteArray()
	_free.resize(width * height)
	for p in mesh.get_polygon_count():
		var idx := mesh.get_polygon(p)
		for k in range(1, idx.size() - 1):
			_fill(verts[idx[0]], verts[idx[k]], verts[idx[k + 1]])


func _fill(a: Vector3, b: Vector3, c: Vector3) -> void:
	var z0 := mini(mini(floori((a.z - origin.y) / CELL), floori((b.z - origin.y) / CELL)), floori((c.z - origin.y) / CELL))
	var z1 := maxi(maxi(ceili((a.z - origin.y) / CELL), ceili((b.z - origin.y) / CELL)), ceili((c.z - origin.y) / CELL))
	var tri := [a, b, c]
	for j in range(maxi(z0, 0), mini(z1, height - 1) + 1):
		var z := origin.y + (j + 0.5) * CELL
		var x_lo := INF
		var x_hi := -INF
		for e in 3:
			var p: Vector3 = tri[e]
			var q: Vector3 = tri[(e + 1) % 3]
			if (p.z <= z and q.z > z) or (q.z <= z and p.z > z):
				var x := p.x + (q.x - p.x) * (z - p.z) / (q.z - p.z)
				x_lo = minf(x_lo, x)
				x_hi = maxf(x_hi, x)
		if x_lo > x_hi:
			continue
		var i0 := maxi(ceili((x_lo - origin.x) / CELL - 0.5), 0)
		var i1 := mini(floori((x_hi - origin.x) / CELL - 0.5), width - 1)
		for i in range(i0, i1 + 1):
			_free[j * width + i] = 1


func is_free(x: float, z: float) -> bool:
	var i := floori((x - origin.x) / CELL)
	var j := floori((z - origin.y) / CELL)
	return i >= 0 and j >= 0 and i < width and j < height and _free[j * width + i] != 0


## The point itself when it is walkable, else the centre of the nearest free cell within `reach` metres
## (the point again when there is none).
func clamp_to_free(p: Vector2, reach := 1.5) -> Vector2:
	if is_free(p.x, p.y):
		return p
	var ci := floori((p.x - origin.x) / CELL)
	var cj := floori((p.y - origin.y) / CELL)
	var best := p
	var best_d := INF
	var span := int(reach / CELL)
	for ring in range(1, span + 1):
		for j in range(cj - ring, cj + ring + 1):
			for i in range(ci - ring, ci + ring + 1):
				if absi(i - ci) != ring and absi(j - cj) != ring:
					continue
				if i < 0 or j < 0 or i >= width or j >= height or _free[j * width + i] == 0:
					continue
				var c := origin + Vector2((i + 0.5) * CELL, (j + 0.5) * CELL)
				var d := c.distance_squared_to(p)
				if d < best_d:
					best_d = d
					best = c
		# the next ring cannot hold a cell nearer than the ring just searched
		if best_d < INF and sqrt(best_d) <= ring * CELL:
			break
	return best


## True when the straight line a -> b stays on walkable cells.
func line_free(a: Vector2, b: Vector2) -> bool:
	var n := maxi(1, int(a.distance_to(b) / (CELL * 2.0)))
	for k in n + 1:
		var q := a.lerp(b, float(k) / n)
		if not is_free(q.x, q.y):
			return false
	return true
