// Falling rain streaks over the whole frame, three layers from faint and short to bright and long.
shader_type canvas_item;

uniform float intensity = 0.22;
uniform vec3 tint : source_color = vec3(0.72, 0.78, 0.9);
uniform float wind = 0.1;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float layer(vec2 uv, float cols, float rows, float speed, float len, float density, float seed) {
	vec2 p = vec2(uv.x * cols, uv.y * rows);
	p.x -= p.y * wind * cols / rows;
	p.y -= TIME * speed;
	vec2 cell = floor(p);
	vec2 f = fract(p);
	if (hash(cell + seed) > density) {
		return 0.0;
	}
	float x0 = 0.15 + 0.7 * hash(cell + seed + 7.1);
	float y0 = hash(cell + seed + 3.7) * (1.0 - len);
	float across = 1.0 - smoothstep(0.0, 0.06, abs(f.x - x0));
	float along = smoothstep(y0, y0 + len * 0.3, f.y) * (1.0 - smoothstep(y0 + len * 0.7, y0 + len, f.y));
	return across * along;
}

void fragment() {
	vec2 uv = SCREEN_UV;
	float a = 0.0;
	a += 0.45 * layer(uv, 90.0, 5.0, 3.2, 0.35, 0.30, 1.0);
	a += 0.7 * layer(uv, 55.0, 3.5, 2.4, 0.45, 0.22, 17.0);
	a += 1.0 * layer(uv, 32.0, 2.2, 1.7, 0.5, 0.14, 41.0);
	COLOR = vec4(tint, clamp(a, 0.0, 1.0) * intensity);
}
