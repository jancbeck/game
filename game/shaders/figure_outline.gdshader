// The dark contour of a figure in a painted location: the back faces of the figure pushed outward in
// the view plane (an inverted hull), drawn after the figure as its next pass. The camera is
// orthographic, so a width in metres is the same width in pixels everywhere in the picture and grows
// with the zoom as the painting's own lines do. The width wavers along the line (noise in UV space,
// fixed on the figure) and the hull sits a little behind the figure, so a limb in front of the body
// gets a line too. The colour is a dark, warm version of the surface's own colour, dimmed with the
// hour's ambient light.
shader_type spatial;
render_mode unshaded, cull_front, shadows_disabled, fog_disabled;

#include "res://shaders/figure_paint.gdshaderinc"

uniform int part = 0;
uniform bool has_tex = false;
uniform sampler2D tex : source_color, filter_linear_mipmap, repeat_enable;
uniform vec3 tint = vec3(1.0);
uniform float width_m = 0.022;           // mean width of the line
uniform float waver = 0.7;               // how much the width changes along the line
uniform float push_m = 0.03;             // the hull's distance behind the figure
uniform vec3 ink = vec3(0.045, 0.027, 0.016);
uniform float ink_colour = 0.35;         // share of the surface's own colour in the line
uniform float ink_light = 0.6;           // how far the line follows the hour's ambient (darker at night)

varying vec3 mpos;

vec3 srgb_to_linear(vec3 c) {
	return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c));
}

void vertex() {
	mpos = VERTEX;
	vec3 vp = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 vn = (MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz;
	vec2 d = vn.xy;
	float l = length(d);
	d = l > 1e-5 ? d / max(l, 0.35 * length(vn)) : vec2(0.0);
	float w = width_m * (1.0 - 0.5 * waver + waver * vnoise(vec3(UV * 22.0, 3.0)));
	vp.xy += d * w;
	vp.z -= push_m;
	POSITION = PROJECTION_MATRIX * vec4(vp, 1.0);
}

void fragment() {
	vec3 c;
	if (part == 0) {
		c = srgb_to_linear(clamp(COLOR.rgb, 0.0, 1.0)) * tint;
		// hair has the same ragged edge as in figure.gdshader
		if (UV2.y > 0.92) {
			float ang = atan(mpos.x, mpos.z) * 150.0;
			float ragged = vnoise(vec3(ang * 1.7, mpos.y * 60.0, 7.0));
			if (clamp(UV2.x, 0.0, 1.0) > 0.35 + 0.65 * ragged) {
				discard;
			}
		}
	} else {
		c = has_tex ? texture(tex, UV).rgb * tint : tint;
	}
	vec3 line = mix(ink, c * 0.3, ink_colour);
	// relative to noon's ambient of about 3
	line *= mix(1.0, clamp(luma(ambient_light) / 3.0, 0.2, 1.3), ink_light);
	ALBEDO = line;
}
