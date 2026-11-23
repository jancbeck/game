// The pre-rendered frame as a full-screen quad, composited in linear light:
//   colour = base + sum(group_i * intensity_i)
// plus rain on the ground: ripple rings that bend the reflections in puddles, and small splashes
// on wet upward faces. It writes the frame's depth, so real-time objects behind a wall, a post or
// the cart fail the depth test where the frame is closer.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_always, shadows_disabled, fog_disabled;

#define MAX_GROUPS 16

uniform sampler2D base_tex : filter_linear_mipmap;
uniform sampler2DArray groups_tex : filter_linear_mipmap;
uniform int group_count = 0;
uniform float intensity[MAX_GROUPS];
// metres along the camera axis, one texel per frame pixel
uniform sampler2D depth_m : filter_nearest;
uniform sampler2D puddle_tex : filter_linear;
uniform sampler2D wet_tex : filter_linear;
uniform float time = 0.0;
uniform float rain = 1.0;          // 0 turns ripples and splashes off
uniform float lod = 0.0;           // log2(frame width / viewport width), set by compositor.gd
uniform vec3 sky_glint = vec3(0.035, 0.05, 0.08);

void vertex() {
	// QuadMesh of size 2: VERTEX.xy is already in clip space
	POSITION = vec4(VERTEX.xy, 0.5, 1.0);
}

vec3 composite(vec2 uv) {
	// explicit LOD: the puddle branch moves uv, and implicit derivatives break across branches
	vec3 c = textureLod(base_tex, uv, lod).rgb;
	for (int i = 0; i < group_count; i++) {
		c += textureLod(groups_tex, vec3(uv, float(i)), lod).rgb * intensity[i];
	}
	return c;
}

vec3 hash3(vec2 p) {
	vec3 q = vec3(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)), dot(p, vec2(419.2, 371.9)));
	return fract(sin(q) * 43758.5453);
}

// Rings spreading from drops that land at random in cells of `cell` metres.
// Returns (slope x, slope z, ring brightness).
vec3 ripples(vec2 xz, float cell, float period, float seed) {
	vec2 base = floor(xz / cell);
	vec3 acc = vec3(0.0);
	for (int j = -1; j <= 1; j++) {
		for (int i = -1; i <= 1; i++) {
			vec2 c = base + vec2(float(i), float(j));
			vec3 h = hash3(c + seed);
			float age = fract(time / period + h.z) * period;
			vec2 centre = (c + 0.15 + 0.7 * h.xy) * cell;
			vec2 d = xz - centre;
			float r = length(d);
			float front = age * 0.3;
			float fade = 1.0 - age / period;
			float x = (r - front) / 0.03;
			float wave = sin(x * 2.4) * exp(-x * x) * fade * fade;
			acc.xy += (d / max(r, 1e-4)) * wave;
			acc.z += max(wave, 0.0);
		}
	}
	return acc;
}

// Short crowns of spray where a drop hits wet stone or wood.
float splashes(vec2 xz, float cell, float seed) {
	vec2 base = floor(xz / cell);
	float s = 0.0;
	for (int j = -1; j <= 1; j++) {
		for (int i = -1; i <= 1; i++) {
			vec2 c = base + vec2(float(i), float(j));
			vec3 h = hash3(c + seed);
			float period = 0.35 + 0.5 * h.y;
			float cycle = floor(time / period + h.z);
			float age = (time / period + h.z - cycle) * period;
			float life = 0.09;
			if (age > life) continue;
			// a new spot in the cell every cycle
			vec2 centre = (c + 0.1 + 0.8 * hash3(c + seed + cycle * 0.731).xy) * cell;
			float r = length(xz - centre);
			float u = age / life;
			float ring = smoothstep(0.012, 0.0, abs(r - 0.012 - 0.03 * u));
			s += ring * (1.0 - u);
		}
	}
	return s;
}

void fragment() {
	vec2 uv = SCREEN_UV;
	float d = texture(depth_m, uv).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(uv * 2.0 - 1.0, 0.0, 1.0);
	vec3 world = (INV_VIEW_MATRIX * vec4(v.xy / v.w, -d, 1.0)).xyz;
	vec3 col;
	float puddle = rain > 0.0 ? texture(puddle_tex, uv).r : 0.0;
	if (puddle > 0.01) {
		vec3 r = ripples(world.xz, 0.42, 0.95, 0.0) + ripples(world.xz + 0.2, 0.3, 0.7, 17.0);
		// the slope bends what the puddle reflects; the camera looks down at 38 degrees
		vec2 bend = vec2(r.x, -r.y * 0.62) * 0.0016 * puddle;
		col = composite(uv + bend);
		col += r.z * puddle * (sky_glint + 0.35 * col);
		col *= 1.0 - 0.08 * puddle * clamp(r.z, 0.0, 1.0);
	} else {
		col = composite(uv);
	}
	if (rain > 0.0) {
		vec3 n = normalize(cross(dFdy(world), dFdx(world)));
		float up = smoothstep(0.6, 0.9, abs(n.y));
		float wet = texture(wet_tex, uv).r * up;
		if (wet > 0.05) {
			// spray catches the light around it; on dark surfaces it stays faint
			float s = splashes(world.xz, 0.18, 3.0);
			col += s * wet * (vec3(0.012, 0.015, 0.02) + 0.6 * col);
		}
	}
	ALBEDO = col;
	// orthographic: view-space depth does not depend on x and y
	vec4 clip = PROJECTION_MATRIX * vec4(0.0, 0.0, -d, 1.0);
	DEPTH = clip.z / clip.w;
}
