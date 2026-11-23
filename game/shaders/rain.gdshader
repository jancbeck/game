// Rain streaks: every quad is a drop. Its position is a function of time and two random numbers
// (UV2), looping through a box; the quad is stretched along the drop's motion as the camera sees
// it, as far as the drop travels in one camera shutter. Each streak picks up the colour of what
// lies behind it, so drops near the fire glint orange.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

uniform vec3 box_min;
uniform vec3 box_size;
uniform float time = 0.0;
uniform float fall = 8.5;           // m/s
uniform float gust = 0.3;           // 0..1, from the wind curve
uniform float intensity = 1.0;
uniform float shutter = 0.02;       // s of motion per streak
uniform float width_m = 0.014;
uniform vec3 tint = vec3(0.55, 0.62, 0.75);
uniform sampler2D screen : hint_screen_texture, filter_linear_mipmap;
// open fires: xyz position, w = flicker intensity; drops near them catch their light
uniform vec4 fires[4];
uniform int fire_count = 0;
uniform vec3 fire_color = vec3(1.0, 0.42, 0.12);
uniform float fire_glint = 3.0;
uniform float fire_reach = 2.2;      // m

varying vec2 corner;
varying float fade;
varying vec3 glint;

void vertex() {
	vec2 h = UV2;
	float h3 = fract(h.x * 91.7 + h.y * 13.1);
	float h4 = fract(h.x * 53.3 + h.y * 71.9);
	float speed = fall * (0.8 + 0.4 * h3);
	// wind toward +X (12 degrees off it, as in anim.py), stronger in gusts
	vec3 wind = vec3(0.978, 0.0, -0.208) * (0.6 + 2.2 * gust);
	float period = box_size.y / speed;
	float t = time + h4 * period * 13.0;
	float k = mod(t, period);
	vec3 p;
	p.y = box_min.y + box_size.y - k * speed;
	p.x = box_min.x + mod(h.x * box_size.x + wind.x * t, box_size.x);
	p.z = box_min.z + mod(h.y * box_size.z + wind.z * t, box_size.z);
	vec3 vel = vec3(wind.x, -speed, wind.z);
	vec3 centre = (VIEW_MATRIX * vec4(p, 1.0)).xyz;
	vec3 v = (VIEW_MATRIX * vec4(vel, 0.0)).xyz;
	vec2 axis = normalize(v.xy);
	vec2 side = vec2(-axis.y, axis.x);
	float len = length(v.xy) * shutter * (0.7 + 0.6 * h4);
	vec3 q = centre + vec3(axis * (UV.y - 0.5) * len + side * UV.x * width_m, 0.0);
	POSITION = PROJECTION_MATRIX * vec4(q, 1.0);
	corner = UV;
	glint = vec3(0.0);
	for (int i = 0; i < fire_count; i++) {
		float d = length(p - fires[i].xyz) / fire_reach;
		glint += fire_color * fires[i].w * fire_glint / (1.0 + d * d * d * d);
	}
	// drops vary in brightness; each fades in at the top of the box
	fade = (0.35 + 0.65 * h3) * smoothstep(0.0, 1.0, k / period * 8.0);
}

void fragment() {
	float across = 1.0 - abs(corner.x);
	float along = sin(3.14159 * corner.y);
	vec3 behind = textureLod(screen, SCREEN_UV, 3.0).rgb;
	ALBEDO = tint * 0.07 + behind * 1.4 + glint;
	ALPHA = clamp(across * across * along * fade * intensity * 0.7, 0.0, 1.0);
}
