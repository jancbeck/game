// A person's cloth, leather, linen, hair, skin and eyes, lit by the scene's real-time lights and the
// flat ambient, and drawn into the same linear HDR frame that view.gd grades.
//
// What it does:
//   - cloth is matte: no specular, a soft wrap and a grazing sheen (the nap of wet wool); leather and hair
//     keep a small, broad highlight; skin wraps light around the terminator with a red shift and lets a
//     little light through thin parts (ears, nose), which is the cheap stand-in for subsurface scattering
//   - every light's irradiance is compressed above a knee, so a fire half a metre away cannot burn a sleeve
//     to white while the same fire at three metres stays physical
//   - the albedo's chroma is trimmed (FigureLook.saturation): the view transform's "Punchy" look and the
//     lift of the post push a dark orange-brown to red-magenta, and the set's own cloth is nearly grey
//   - a baked occlusion (UV2.x) darkens creases; UV2.y says which cloth it is (wool, leather, linen, hair)
//   - a cool rim from the sky on the upward-facing edges, so a figure in shade still parts from the wall
//
// The painted style (`painted`, FigureLook.style "painted") makes a figure sit in a painting: the cloth
// pulled toward the hue of the painting around it, a brush mottle fixed in UV space, the light gathered
// into a light side, a half tone and a shadow side with ragged edges, a lit edge on the light side, the
// flat ambient partly replaced by the painting's own light, and a dark inner contour at grazing angles.
// figure_outline.gdshader draws the outer contour.
//
// Vertex colour COLOR holds the garment colour in sRGB (characters/build_human.py): Godot stores a vertex
// colour in 8 bits, and linear values would band in the dark wool.
shader_type spatial;
render_mode cull_disabled;

uniform int part = 0;                    // 0 garment (cloth, leather, linen, hair by UV2.y), 1 skin, 2 eye
uniform bool has_tex = false;
uniform sampler2D tex : source_color, filter_linear_mipmap, repeat_enable;
uniform vec3 tint = vec3(1.0);

uniform float saturation = 0.62;         // share of the albedo's chroma that is kept
uniform float brightness = 1.0;
uniform vec3 balance = vec3(1.0);        // white balance of the cloth's albedo against the scene's light cast
uniform float irr_knee = 5.0;            // irradiance above this is compressed (energy units of the lights)
uniform float ao_amount = 0.85;
uniform vec3 rim_color = vec3(0.30, 0.42, 0.75);
uniform float rim_strength = 0.30;
uniform float spec_gain = 1.0;
uniform vec3 bounce = vec3(0.0);         // light the lit floor throws up at the figure (lights.gd, every frame)
uniform vec3 fill = vec3(0.0);           // the room's indirect light at the figure, from every lamp (lights.gd)

// the part's own look, set in fragment() and read by light()
varying vec3 g_wrap;           // wrap of the diffuse light per colour channel
varying vec4 g_look;           // x translucency, y sheen, z roughness, w specular
varying float g_brush;         // the brush mottle, 0..1, for the ragged edge between light and shadow
varying vec3 g_key;            // the hue of the painting around, its colour over its luminance

#include "res://shaders/figure_paint.gdshaderinc"

uniform bool painted = false;
uniform float palette_pull = 0.2;        // share of the cloth's hue taken from the painting around it
uniform float ambient_keep = 0.2;        // share of the flat ambient kept as it is
uniform float plate_fill = 0.45;        // the rest of the ambient, in the painting's hue, more from above
uniform float brush_amount = 0.25;       // brightness swing of the brush mottle
uniform float brush_scale = 40.0;        // mottle frequency in UV units
uniform float edge_light = 1.0;          // the lit edge on the light side
uniform float sun_gain = 1.8;            // the direct light, against the weaker ambient
uniform float light_key = 0.3;           // share of the painting's hue in the direct light
uniform float inner_ink = 0.75;          // darkening of the inner contour
varying vec3 g_plate;          // the painting's light where the figure stands
varying float g_shade;         // that light against the painting's mean: a figure in a painted shadow is darker

vec3 srgb_to_linear(vec3 c) {
	return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c));
}

varying vec3 mpos;

void vertex() {
	mpos = VERTEX;
	g_plate = vec3(0.0);
	g_shade = 1.0;
	if (painted) {
		g_plate = plate_light(NODE_POSITION_WORLD);
		g_shade = clamp(sqrt(luma(g_plate) / luma(plate_mean())), 0.6, 1.3);
	}
}

// Brush mottle in UV space: two stretched noises across each other, like dabs laid in two directions.
float brush(vec2 uv) {
	vec2 q = uv * brush_scale;
	float a = vnoise(vec3(q.x * 1.0, q.y * 2.6, 1.0));
	float b = vnoise(vec3((q.x + q.y) * 2.2, (q.x - q.y) * 0.9, 5.0));
	float c = vnoise(vec3(q * 5.0, 9.0));
	return clamp(0.42 * a + 0.38 * b + 0.2 * c, 0.0, 1.0);
}

void fragment() {
	vec3 albedo;
	float occlusion = clamp(UV2.x, 0.0, 1.0);
	float kind = UV2.y;
	float leather = smoothstep(0.2, 0.3, kind) * (1.0 - smoothstep(0.45, 0.55, kind));
	float linen = smoothstep(0.55, 0.65, kind) * (1.0 - smoothstep(0.8, 0.9, kind));
	float hair = smoothstep(0.9, 0.95, kind);
	float alpha = 1.0;
	if (part == 0) {
		albedo = srgb_to_linear(clamp(COLOR.rgb, 0.0, 1.0));
		float wool = 1.0 - max(max(leather, linen), hair);
		// hair: strands run down the head; UV2.x is the distance to the ragged edge (1 at the edge)
		if (hair > 0.5) {
			float ang = atan(mpos.x, mpos.z) * 150.0;          // model space is y up: strands run along y
			float strands = vnoise(vec3(ang, mpos.y * 14.0, 0.0)) * 0.5 + vnoise(vec3(ang * 2.1, mpos.y * 45.0, 3.0)) * 0.5;
			albedo *= 0.78 + 0.5 * strands;
			float ragged = vnoise(vec3(ang * 1.7, mpos.y * 60.0, 7.0));
			alpha = step(occlusion, 0.35 + 0.65 * ragged);
			occlusion = 0.25;
		}
		g_wrap = vec3(0.10 * wool + 0.18 * linen + 0.12 * hair);
		g_look = vec4(0.12 * linen,
				0.55 * wool + 0.12 * leather + 0.35 * linen + 0.25 * hair,
				wool + 0.5 * leather + linen + 0.42 * hair,
				0.85 * leather + 0.6 * hair);
		// fine texture of the cloth at close range: a mottle that follows the surface
		float fibre = vnoise(mpos * 70.0);
		albedo *= 1.0 + (0.5 * wool + 0.3 * linen + 0.2 * leather) * 0.12 * (fibre - 0.5);
		float l = dot(albedo, vec3(0.2126, 0.7152, 0.0722));
		albedo = mix(vec3(l), albedo, saturation);
		albedo *= tint * balance * brightness * (1.0 - 0.18 * leather);
	} else {
		albedo = has_tex ? texture(tex, UV).rgb * tint : tint;
		if (part == 1) {
			g_wrap = vec3(0.62, 0.28, 0.14);
			g_look = vec4(0.28, 0.0, 0.55, 0.5);
			float l = dot(albedo, vec3(0.2126, 0.7152, 0.0722));
			albedo = mix(vec3(l), albedo, 0.9) * 0.88;
		} else {
			g_wrap = vec3(0.0);
			g_look = vec4(0.0, 0.0, 0.12, 1.0);
		}
	}
	float ink = 0.0;
	if (painted) {
		g_brush = part == 2 ? 0.5 : brush(UV);
		// the hue of the painting around: its colour over its luminance, kept within reason
		float pl = luma(g_plate);
		vec3 key = pl > 1e-4 ? clamp(g_plate / pl, vec3(0.35), vec3(2.2)) : vec3(1.0);
		g_key = key;
		albedo = mix(albedo, luma(albedo) * key, palette_pull * (part == 2 ? 0.0 : 1.0));
		// the brush: brightness and a little hue per dab
		float hue = fract(g_brush * 7.0) - 0.5;
		albedo *= (1.0 + brush_amount * (g_brush - 0.5) * 2.0) * (vec3(1.0) + vec3(0.08, 0.0, -0.08) * hue);
		// inner contour: surfaces turning away from the eye go dark, with a ragged width
		float vdn0 = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
		ink = (1.0 - smoothstep(0.12, 0.34, vdn0 + (g_brush - 0.5) * 0.2)) * inner_ink * (part == 2 ? 0.0 : 1.0);
		albedo *= 1.0 - ink;
	} else {
		g_brush = 0.5;
		g_key = vec3(1.0);
	}
	ALBEDO = albedo;
	ALPHA = alpha;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;                      // the sky's reflection is left out: light() adds the lamps' highlight
	AO = (1.0 - occlusion * ao_amount) * (painted ? ambient_keep : 1.0);
	AO_LIGHT_AFFECT = painted ? 0.0 : 0.3;
	// a cool rim from the sky, strongest on edges that face up
	vec3 wn = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz;
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.5);
	float up = clamp(wn.y * 0.5 + 0.5, 0.0, 1.0);
	// the floor lit by the fire, seen from below and from the side: a Lambert bounce
	float down = clamp(0.5 - 0.5 * wn.y, 0.0, 1.0);
	EMISSION = albedo * (bounce * down + fill) * (1.0 - occlusion * ao_amount);
	if (painted) {
		// the ambient in the painting's hue, from above more than from below; no cool sky rim
		EMISSION += albedo * g_key * luma(ambient_light) * plate_fill * g_shade * (0.4 + 0.6 * up) * (1.0 - occlusion * ao_amount);
	} else {
		EMISSION += rim_color * rim_strength * fres * (0.2 + 0.8 * up) * (1.0 - 0.7 * occlusion) * (part == 2 ? 0.0 : 1.0);
	}
}

void light() {
	float ndl = dot(NORMAL, LIGHT);
	vec3 irr = LIGHT_COLOR * ATTENUATION / PI;
	float m = max(irr.r, max(irr.g, irr.b));
	irr /= 1.0 + m / irr_knee;
	if (painted) {
		// three tones: shadow side, half tone, light side, with edges as ragged as the brush
		float x = ndl + (g_brush - 0.5) * 0.4;
		float tone = 0.45 * smoothstep(-0.2, -0.02, x) + 0.55 * smoothstep(0.3, 0.45, x);
		float vdn = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
		float edge = smoothstep(0.5, 0.72, 1.0 - vdn) * smoothstep(0.2, 0.45, x) * edge_light;
		DIFFUSE_LIGHT += irr * mix(vec3(1.0), g_key, light_key) * (tone + edge) * sun_gain;
	} else {
		vec3 diff = clamp((vec3(ndl) + g_wrap) / (1.0 + g_wrap), 0.0, 1.0);
		float vdn = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
		float sheen = pow(1.0 - vdn, 3.0) * clamp(ndl + 0.35, 0.0, 1.0) * g_look.y;
		// light through thin parts, red
		float back = clamp(-ndl, 0.0, 1.0) * g_look.x;
		vec3 trans = vec3(1.0, 0.35, 0.18) * back;
		DIFFUSE_LIGHT += irr * (diff + vec3(sheen) + trans);
		if (g_look.w > 0.0) {
			vec3 h = normalize(LIGHT + VIEW);
			float ndh = clamp(dot(NORMAL, h), 0.0, 1.0);
			float a = max(g_look.z * g_look.z, 0.03);
			float a2 = a * a;
			float dd = ndh * ndh * (a2 - 1.0) + 1.0;
			float d = a2 / (PI * dd * dd);
			float f = 0.04 + 0.96 * pow(1.0 - clamp(dot(LIGHT, h), 0.0, 1.0), 5.0);
			SPECULAR_LIGHT += irr * PI * d * f * 0.25 * clamp(ndl, 0.0, 1.0) * g_look.w * spec_gain;
		}
	}
}
