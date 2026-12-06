// The pre-rendered frame as a full-screen quad, composited in linear light:
//   colour = base + sum(group_i * intensity_i)
// from up to three sources of the same picture (compositor.gd): the main frame, the wide view
// around it (zoom < 1) and a hotspot's 2x tile (zoom 2). view_rect maps the screen to the main
// frame's uv; every other source is placed by its own rect in that uv.
// On top: rain on the ground (ripple rings that bend the reflections in puddles, small splashes on
// wet upward faces) and the hover outline from the ids masks. It writes the frame's depth, so
// real-time objects behind a wall, a post or the cart fail the depth test where the frame is closer.
// A painted plate (scripts/paint_plate.py) replaces the main frame's picture: the plate is the
// frame with every group at intensity 1, and the rendered layers only relight it, by the ratio of
// the current light to that state. Depth, masks and ids stay those of the render.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_always, shadows_disabled, fog_disabled;

#define MAX_GROUPS 16
#define MAX_IDS 32

uniform vec4 view_rect = vec4(0.0, 0.0, 1.0, 1.0);   // screen -> main frame uv
uniform vec2 frame_size = vec2(2560.0, 1440.0);
uniform float lod = 0.0;           // log2(main-frame texels per screen pixel)

// main frame
uniform sampler2D base_tex : filter_linear_mipmap, repeat_disable;
uniform sampler2DArray groups_tex : filter_linear_mipmap, repeat_disable;
uniform int group_count = 0;
uniform float intensity[MAX_GROUPS];
uniform sampler2D depth_m : filter_nearest, repeat_disable;   // metres along the camera axis
uniform sampler2D puddle_tex : filter_linear, repeat_disable;
uniform sampler2D wet_tex : filter_linear, repeat_disable;
uniform sampler2D ids_tex : filter_nearest, repeat_disable;
uniform bool plate_on = false;
uniform sampler2D plate_tex : filter_linear_mipmap, repeat_disable;
// daylight: the paintings before and after the hour; the light groups are added on top
uniform bool day_on = false;
uniform float day_lod_bias = 0.0;  // log2(painting texels per frame pixel): paintings may be finer than the frame
uniform sampler2D day_a : filter_linear_mipmap, repeat_disable;
uniform sampler2D day_b : filter_linear_mipmap, repeat_disable;
uniform float day_mix = 0.0;
uniform sampler2D water_tex : filter_linear, repeat_disable;
uniform vec3 water_glint = vec3(0.0);
uniform vec2 water_drift_px = vec2(26.0, 9.0);   // how far the paint slides in one period, frame px
uniform float water_period = 7.0;

// wide view
uniform bool wide_on = false;
uniform vec4 wide_rect = vec4(-0.5, -0.5, 2.0, 2.0);
uniform float wide_lod_bias = -1.0;   // log2(wide texels per main-frame texel)
uniform sampler2D wide_base : filter_linear_mipmap, repeat_disable;
uniform sampler2DArray wide_groups : filter_linear_mipmap, repeat_disable;
uniform int wide_count = 0;
uniform float wide_intensity[MAX_GROUPS];
uniform sampler2D wide_depth : filter_nearest, repeat_disable;
uniform sampler2D wide_ids : filter_nearest, repeat_disable;
uniform float wide_offset = 0.0;

// zoom tile
uniform float tile_mix = 0.0;
uniform vec4 tile_rect = vec4(0.0, 0.0, 0.5, 0.5);
uniform float tile_lod_bias = 1.0;
uniform sampler2D tile_base : filter_linear_mipmap, repeat_disable;
uniform sampler2DArray tile_groups : filter_linear_mipmap, repeat_disable;
uniform int tile_count = 0;
uniform float tile_intensity[MAX_GROUPS];
uniform sampler2D tile_depth : filter_nearest, repeat_disable;
uniform sampler2D tile_ids : filter_nearest, repeat_disable;
uniform sampler2D tile_puddle : filter_linear, repeat_disable;
uniform sampler2D tile_wet : filter_linear, repeat_disable;

uniform float time = 0.0;
// motion: painted things that move are frames of a generated clip (layers.motion in scene.json). A frame
// replaces the painting where its alpha is set. Its colour is the light at the hour of its own painting;
// the hour's light over that painting's light (both blurred over 16 px) carries it to the current hour.
uniform sampler2DArray motion_tex : filter_linear, repeat_disable;
uniform sampler2D motion_ref : filter_linear, repeat_disable;
uniform int motion_count = 0;
uniform float motion_max = 4.0;
uniform vec4 motion_rect[6];             // frame uv: x0, y0, x1, y1
uniform vec4 motion_at[6];               // atlas uv: x0, y0, width, height
uniform vec3 motion_frame[6];            // the two frames to mix, and how far
uniform float rain = 1.0;          // 0 turns ripples and splashes off
uniform float puddle_wind = 0.0;   // painted puddles without rain: how much wind ripples them
uniform vec3 sky_glint = vec3(0.035, 0.05, 0.08);

// hover outline: strength per hotspot number; width in canvas pixels
uniform float highlight[MAX_IDS];
uniform bool any_highlight = false;
uniform vec2 px_uv = vec2(0.00039, 0.00069);
uniform float outline_px = 9.0;
uniform vec3 outline_color = vec3(1.0, 0.86, 0.62);
uniform float outline_gain = 0.28;

void vertex() {
	// QuadMesh of size 2: VERTEX.xy is already in clip space
	POSITION = vec4(VERTEX.xy, 0.5, 1.0);
}

vec2 local_uv(vec2 fuv, vec4 r) {
	return (fuv - r.xy) / r.zw;
}

// 1 inside the unit square, fading to 0 over `px` texels at the edge
float inside(vec2 uv, vec2 size_px, float px) {
	vec2 d = min(uv, 1.0 - uv) * size_px;
	return clamp(min(d.x, d.y) / px, 0.0, 1.0);
}

float w_main(vec2 fuv) {
	if (wide_on) return inside(fuv, frame_size, 3.0);
	return step(0.0, min(min(fuv.x, 1.0 - fuv.x), min(fuv.y, 1.0 - fuv.y)));
}

float w_tile(vec2 fuv) {
	if (tile_mix <= 0.0) return 0.0;
	return tile_mix * inside(local_uv(fuv, tile_rect), tile_rect.zw * frame_size, 4.0);
}

vec3 moving(vec2 fuv, vec3 m) {
	for (int i = 0; i < motion_count; i++) {
		vec4 r = motion_rect[i];
		if (fuv.x >= r.x && fuv.x <= r.z && fuv.y >= r.y && fuv.y <= r.w) {
			vec2 auv = motion_at[i].xy + (fuv - r.xy) / (r.zw - r.xy) * motion_at[i].zw;
			vec3 fr = motion_frame[i];
			vec4 f0 = texture(motion_tex, vec3(auv, fr.x));
			vec4 f1 = texture(motion_tex, vec3(auv, fr.y));
			// two frames are mixed only where they are nearly alike; where an edge has moved, one frame
			// gives way to the next at half time, so nothing is ever seen twice
			float moved = smoothstep(0.015, 0.05, length(f1.rgb - f0.rgb));
			vec4 f = mix(f0, f1, mix(fr.z, step(0.5, fr.z), moved));
			if (f.a <= 0.0) {
				continue;       // rects may overlap
			}
			float l = day_lod_bias + 2.0;        // the light's average over 4 px, as in motion_ref
			vec3 now = mix(textureLod(day_a, fuv, l).rgb, textureLod(day_b, fuv, l).rgb, day_mix);
			vec3 then = texture(motion_ref, auv).rgb;
			then = then * then * motion_max;
			return mix(m, f.rgb * f.rgb * motion_max * clamp(now / max(then, vec3(1e-3)), 0.0, 8.0), f.a);
		}
	}
	return m;
}

vec3 composite(vec2 fuv) {
	// explicit LOD: the puddle branch moves uv, and implicit derivatives break across branches
	float wm = w_main(fuv);
	float wt = w_tile(fuv);
	vec3 c = vec3(0.0);
	if (wm < 1.0 && wide_on) {
		vec2 uv = local_uv(fuv, wide_rect);
		float l = max(lod + wide_lod_bias, 0.0);
		vec3 w = textureLod(wide_base, uv, l).rgb;
		for (int i = 0; i < wide_count; i++) {
			w += textureLod(wide_groups, vec3(uv, float(i)), l).rgb * wide_intensity[i];
		}
		c = w * (1.0 - wm);
	}
	if (wm > 0.0 && wt < 1.0) {
		float l = max(lod, 0.0);
		float ld = max(lod + day_lod_bias, 0.0);
		vec3 m = day_on ? mix(textureLod(day_a, fuv, ld).rgb, textureLod(day_b, fuv, ld).rgb, day_mix) : textureLod(base_tex, fuv, l).rgb;
		// lamp layers hold half the plate's detail: the plate's own finest detail (it against its average over
		// a layer's pixel) is put on their light, so a lit wall is as sharp as the same wall unlit
		vec3 fine = vec3(1.0);
		if (day_on && ld < day_lod_bias) {
			float lc = day_lod_bias;         // the plate's level where one texel is one pixel of a lamp layer
			vec3 coarse = mix(textureLod(day_a, fuv, lc).rgb, textureLod(day_b, fuv, lc).rgb, day_mix);
			fine = clamp((m + 1e-4) / (coarse + 1e-4), 0.4, 2.5);
		}
		if (day_on && motion_count > 0) {
			m = moving(fuv, m);
		}
		vec3 full = m;
		for (int i = 0; i < group_count; i++) {
			vec3 g = textureLod(groups_tex, vec3(fuv, float(i)), l).rgb * fine;
			m += g * intensity[i];
			full += g;
		}
		m = max(m, vec3(0.0));       // a painted lamp layer may take a channel away
		if (plate_on) {
			m = textureLod(plate_tex, fuv, l).rgb * clamp((m + 0.002) / (full + 0.002), 0.0, 4.0);
		}
		c += m * wm * (1.0 - wt);
	}
	if (wt > 0.0) {
		vec2 uv = local_uv(fuv, tile_rect);
		float l = max(lod + tile_lod_bias, 0.0);
		vec3 t = textureLod(tile_base, uv, l).rgb;
		for (int i = 0; i < tile_count; i++) {
			t += textureLod(tile_groups, vec3(uv, float(i)), l).rgb * tile_intensity[i];
		}
		c += t * wt;
	}
	return c;
}

// depth along the main camera's axis, from the source that dominates here
float depth_at(vec2 fuv) {
	if (w_tile(fuv) > 0.5) return texture(tile_depth, local_uv(fuv, tile_rect)).r;
	if (w_main(fuv) > 0.5) return texture(depth_m, fuv).r;
	if (wide_on) return texture(wide_depth, local_uv(fuv, wide_rect)).r + wide_offset;
	return 190.0;
}

float mask(vec2 fuv, bool wet) {
	if (w_tile(fuv) > 0.5) {
		vec2 uv = local_uv(fuv, tile_rect);
		return wet ? texture(tile_wet, uv).r : texture(tile_puddle, uv).r;
	}
	if (w_main(fuv) > 0.5) return wet ? texture(wet_tex, fuv).r : texture(puddle_tex, fuv).r;
	return 0.0;
}

int id_at(vec2 fuv) {
	float v = 0.0;
	if (w_tile(fuv) > 0.5) v = textureLod(tile_ids, local_uv(fuv, tile_rect), 0.0).r;
	else if (w_main(fuv) > 0.5) v = textureLod(ids_tex, fuv, 0.0).r;
	else if (wide_on) v = textureLod(wide_ids, local_uv(fuv, wide_rect), 0.0).r;
	return clamp(int(round(v * 255.0)), 0, MAX_IDS - 1);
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

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash3(i).x, hash3(i + vec2(1.0, 0.0)).x, f.x), mix(hash3(i + vec2(0.0, 1.0)).x, hash3(i + vec2(1.0, 1.0)).x, f.x), f.y);
}

// Open water (daylight locations): the painted water drifts with the wind. Two copies of the paint
// slide `water_drift_px` along the wind and take turns, so the motion never jumps; `shore` (the water
// mask: 0 at a quay or hull, 1 from 40 px out) scales the slide, so paint at the shore stays where it
// is and nothing but water is ever sampled. Where fields of ruffled water pass, the painted wave
// crests catch the sky.
vec3 open_water(vec2 fuv, vec3 world, float shore) {
	vec2 slide = water_drift_px / frame_size * shore;
	float ph = time / water_period + vnoise(world.xz * 0.35) * 0.9;
	float pa = fract(ph);
	float pb = fract(ph + 0.5);
	vec3 a = composite(fuv + slide * (pa - 0.5));
	vec3 b = composite(fuv + slide * (pb - 0.5));
	vec3 c = mix(a, b, abs(1.0 - 2.0 * pa));
	float l = max(lod + day_lod_bias, 0.0) + 4.5;
	vec3 mean = mix(textureLod(day_a, fuv, l).rgb, textureLod(day_b, fuv, l).rgb, day_mix);
	float lm = dot(mean, vec3(0.2126, 0.7152, 0.0722));
	float crest = clamp((dot(c, vec3(0.2126, 0.7152, 0.0722)) - lm) / max(lm, 0.002), 0.0, 1.0);
	vec2 p = world.xz * 0.16 + vec2(time * 0.035, -time * 0.02);
	float field = smoothstep(0.45, 0.8, 0.6 * vnoise(p) + 0.4 * vnoise(p * 2.7 + 9.0));
	return c * (1.0 + 1.4 * field * crest * shore) + water_glint * 0.2 * field * crest * crest * shore;
}

// Soft glow around the highlighted objects, outside their silhouette, and a faint rim inside.
float outline(vec2 fuv) {
	float self_h = highlight[id_at(fuv)];
	float outer = 0.0;
	float wsum = 0.0;
	float edge = 0.0;
	for (int k = 0; k < 16; k++) {
		float a = float(k) * 0.392699 + 0.2;
		vec2 dir = vec2(cos(a), sin(a));
		for (int r = 1; r <= 3; r++) {
			float rad = outline_px * float(r) / 3.0;
			float w = 1.0 / float(r);
			float h = highlight[id_at(fuv + dir * rad * px_uv)];
			outer += h * w;
			wsum += w;
			if (r == 1) edge += step(0.001, abs(h - self_h));
		}
	}
	outer /= wsum;
	float glow = outer * (1.0 - step(0.001, self_h)) * 1.8;
	float rim = self_h * (0.12 + 0.8 * edge / 16.0);
	return clamp(glow + rim, 0.0, 1.5);
}

void fragment() {
	vec2 fuv = view_rect.xy + SCREEN_UV * view_rect.zw;
	float d = depth_at(fuv);
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, 0.0, 1.0);
	vec3 world = (INV_VIEW_MATRIX * vec4(v.xy / v.w, -d, 1.0)).xyz;
	vec3 col;
	float puddle = (rain > 0.0 || puddle_wind > 0.0) ? mask(fuv, false) : 0.0;
	if (rain > 0.0 && puddle > 0.01) {
		vec3 r = ripples(world.xz, 0.42, 0.95, 0.0) + ripples(world.xz + 0.2, 0.3, 0.7, 17.0);
		// the slope bends what the puddle reflects; the camera looks down at 38 degrees
		vec2 bend = vec2(r.x, -r.y * 0.62) * 0.0016 * puddle;
		col = composite(fuv + bend);
		col += r.z * puddle * (sky_glint + 0.35 * col);
		col *= 1.0 - 0.08 * puddle * clamp(r.z, 0.0, 1.0);
	} else {
		col = composite(fuv);
		if (puddle > 0.01 && puddle_wind > 0.0) {
			// wind on a puddle: patches of fine ripples drift over it and catch the sky. Light only; the paint stays where it is
			vec2 p = world.xz;
			float gust = smoothstep(0.4, 0.75, vnoise(p * 0.22 + vec2(time * 0.10, time * 0.04)));
			float fine = smoothstep(0.5, 0.85, vnoise(vec2(p.x * 7.0 + p.y * 3.0 + time * 0.8, p.y * 11.0 - time * 0.35)));
			float k = puddle * puddle_wind * gust;
			col += k * fine * (water_glint * 0.05 + 0.55 * col);
			col *= 1.0 - 0.12 * k * (1.0 - fine);
		}
	}
	if (rain > 0.0) {
		vec3 n = normalize(cross(dFdy(world), dFdx(world)));
		float up = smoothstep(0.6, 0.9, abs(n.y));
		float wet = mask(fuv, true) * up;
		if (wet > 0.05) {
			// spray catches the light around it; on dark surfaces it stays faint
			float s = splashes(world.xz, 0.18, 3.0);
			col += s * wet * (vec3(0.012, 0.015, 0.02) + 0.6 * col);
		}
	}
	if (day_on && w_main(fuv) > 0.5) {
		float shore = texture(water_tex, fuv).r;
		if (shore > 0.004) {
			col = open_water(fuv, world, shore);
		}
	}
	if (any_highlight) {
		float o = outline(fuv);
		col = col * (1.0 + 0.8 * o) + outline_color * outline_gain * o;
	}
	ALBEDO = col;
	// orthographic: view-space depth does not depend on x and y
	vec4 clip = PROJECTION_MATRIX * vec4(0.0, 0.0, -d, 1.0);
	DEPTH = clip.z / clip.w;
}
