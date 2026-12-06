// What a figure does to the picture around it: the shadow of its body from up to three lights, and a
// small dark pool of ambient occlusion at the feet. It multiplies the frame (blend_mul), so the texture
// of the surface stays.
//
// The mesh is a quad on the floor under the figure. It only marks the screen area to work on: every
// fragment looks up the picture's depth there and rebuilds the surface point P the picture shows, from
// the orthographic camera of scene.json. P can be floor, a wall, the top or side of a crate, or the
// water below a quay edge. The fragment writes P's depth, so the figure itself and anything real-time in
// front of P hide the shadow.
//
// The body is a vertical capsule from the feet to the head. P is in shadow from a light at L when the
// segment P -> L passes the capsule's axis closer than the body's radius. The edge softens with the
// horizontal distance from P to that closest point (the light is a flame or the sun's disc, not a
// point). A surface that faces away from the light gets no cast shadow: the painting already has it
// in shade. Normals come from the depth of the neighbouring pixels.
shader_type spatial;
render_mode unshaded, blend_mul, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

uniform vec3 foot = vec3(0.0);           // world position of the feet
uniform float body_height = 1.6;
uniform float body_radius = 0.22;
uniform vec4 lamp_a = vec4(0.0);         // xyz position, w how much of the floor's light it gives (0 = none)
uniform vec4 lamp_b = vec4(0.0);
uniform vec4 lamp_c = vec4(0.0);
uniform vec3 shade = vec3(0.20, 0.24, 0.38);   // what the frame is multiplied by in full shadow
uniform float pool = 0.38;               // strength of the pool under the feet
uniform vec2 pool_size = vec2(0.30, 0.30);   // its half axes in metres: across, along the figure's facing
uniform float pool_yaw = 0.0;            // the figure's rotation about Y
uniform float strength = 1.5;
uniform float reach = 6.5;               // the shadow fades out this far from the feet (horizontal metres)

// The picture: its depth (metres along the camera axis from cam_origin) and its orthographic camera.
// Without a depth (picture_on false) P is the quad's own point on the floor.
uniform bool picture_on = false;
uniform sampler2D picture_depth : filter_nearest, repeat_disable;
uniform vec3 cam_origin = vec3(0.0);
uniform vec3 cam_right = vec3(1.0, 0.0, 0.0);
uniform vec3 cam_up = vec3(0.0, 1.0, 0.0);
uniform vec3 cam_fwd = vec3(0.0, 0.0, -1.0);
uniform vec2 cam_size_m = vec2(46.0, 25.875);   // the picture's width and height in metres
uniform float depth_bias = 0.03;         // the shadow is drawn this much in front of P

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec2 picture_uv(vec3 p) {
	vec3 d = p - cam_origin;
	return vec2(0.5 + dot(d, cam_right) / cam_size_m.x, 0.5 - dot(d, cam_up) / cam_size_m.y);
}

vec3 picture_point(vec2 uv) {
	float depth = texture(picture_depth, uv).r;
	return cam_origin + cam_right * ((uv.x - 0.5) * cam_size_m.x) + cam_up * ((0.5 - uv.y) * cam_size_m.y)
		+ cam_fwd * depth;
}

// The surface normal at uv from the depth around it; each axis takes the side whose depth jumps less, so
// the edge of a wall does not tilt the floor next to it. It always faces the camera.
vec3 picture_normal(vec2 uv, vec3 pc) {
	vec2 e = 2.0 / vec2(textureSize(picture_depth, 0));
	vec3 pr = picture_point(uv + vec2(e.x, 0.0));
	vec3 pl = picture_point(uv - vec2(e.x, 0.0));
	vec3 pd = picture_point(uv + vec2(0.0, e.y));
	vec3 pu = picture_point(uv - vec2(0.0, e.y));
	vec3 dx = abs(dot(pr - pc, cam_fwd)) < abs(dot(pc - pl, cam_fwd)) ? pr - pc : pc - pl;
	vec3 dy = abs(dot(pd - pc, cam_fwd)) < abs(dot(pc - pu, cam_fwd)) ? pd - pc : pc - pu;
	vec3 n = normalize(cross(dx, dy));
	return dot(n, cam_fwd) > 0.0 ? -n : n;
}

// Closest approach of the segment p -> l to the body's axis: x distance, y height on the axis (0 feet,
// 1 head), z horizontal distance from p to the closest point of the segment.
vec3 closest(vec3 p, vec3 l) {
	vec3 a = foot;
	vec3 ab = vec3(0.0, body_height, 0.0);
	vec3 pl = l - p;
	vec3 r = p - a;
	float aa = dot(ab, ab);
	float bb = dot(pl, pl);
	float c = dot(ab, pl);
	float d = dot(ab, r);
	float e = dot(pl, r);
	float den = aa * bb - c * c;
	float t = den > 1e-6 ? clamp((d * bb - c * e) / den, 0.0, 1.0) : 0.0;
	float s = clamp((c * t - e) / bb, 0.0, 1.0);
	t = clamp((s * c + d) / aa, 0.0, 1.0);
	vec3 on_axis = a + ab * t;
	vec3 on_ray = p + pl * s;
	return vec3(length(on_axis - on_ray), t, length((on_ray - p).xz));
}

// 1 inside the shadow of the body from one light at P, 0 outside
float cast_shadow(vec4 lamp, vec3 p, vec3 n) {
	if (lamp.w <= 0.001 || body_height < 0.3) {
		return 0.0;
	}
	vec3 c = closest(p, lamp.xyz);
	float t = c.y;
	// the stripe narrows toward the head, and its edge softens with the distance from the body
	float r = body_radius * (1.0 - 0.35 * t);
	float soft = 0.05 + 0.22 * min(t, c.z / 1.5);
	float inside = 1.0 - smoothstep(r - soft, r + soft, c.x);
	// the far end of a long shadow is thin and faint
	float fade = 1.0 - 0.55 * t;
	// round the feet, the side toward the light gets half
	vec2 away = foot.xz - lamp.xz;
	float side = smoothstep(-0.05, 0.1, dot(p.xz - foot.xz, away) / max(length(away), 0.05));
	// a surface turned away from the light is in its own shade already
	float facing = smoothstep(0.02, 0.2, dot(n, normalize(lamp.xyz - p)));
	return inside * fade * mix(0.5, 1.0, side) * facing * lamp.w;
}

void fragment() {
	vec3 p = wpos;
	vec3 n = vec3(0.0, 1.0, 0.0);
	if (picture_on) {
		vec2 uv = picture_uv(wpos);
		if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) {
			discard;
		}
		p = picture_point(uv);
		n = picture_normal(uv, p);
		vec4 clip = PROJECTION_MATRIX * VIEW_MATRIX * vec4(p - cam_fwd * depth_bias, 1.0);
		DEPTH = clip.z / clip.w;
	} else {
		DEPTH = FRAGCOORD.z;
	}
	float far = length(p.xz - foot.xz);
	float s = cast_shadow(lamp_a, p, n) + cast_shadow(lamp_b, p, n) + cast_shadow(lamp_c, p, n);
	s *= 1.0 - smoothstep(reach * 0.75, reach, far);
	// the pool is an ellipse in the figure's own frame (x across, z along), on surfaces at the feet' height
	vec2 q = p.xz - foot.xz;
	float cs = cos(pool_yaw);
	float sn = sin(pool_yaw);
	vec2 local = vec2(cs * q.x - sn * q.y, sn * q.x + cs * q.y) / pool_size;
	float contact = pool * exp(-dot(local, local)) * (1.0 - smoothstep(0.15, 0.4, abs(p.y - foot.y)));
	float k = clamp(max(s, 0.0) * strength + contact, 0.0, 1.0);
	if (k < 0.002) {
		discard;
	}
	ALBEDO = mix(vec3(1.0), shade, k);
}
