// Shared by figure.gdshader and figure_outline.gdshader: noise, and the painting around a figure.
//
// The painting of the hour (two plates mixed, as background.gdshader shows them) is read at a coarse
// mip level where the figure stands. Its colour is the light and the palette of the place: the
// painted style pulls the cloth toward its hue and lights the shadow side with it.

uniform sampler2D plate_a : filter_linear_mipmap, repeat_disable;
uniform sampler2D plate_b : filter_linear_mipmap, repeat_disable;
uniform float plate_mix = 0.0;
uniform bool plate_on = false;
uniform vec4 plate_u = vec4(0.0);        // world position -> picture uv: u = dot(xyz, p) + w
uniform vec4 plate_v = vec4(0.0);
uniform float plate_lod = 6.5;           // about 0.7 m of the picture around the feet
uniform vec3 ambient_light = vec3(1.0);  // the hour's flat ambient, colour times energy (main.gd)

float hash31(vec3 p) {
	p = fract(p * 0.3183099 + vec3(0.71, 0.113, 0.419));
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float vnoise(vec3 x) {
	vec3 i = floor(x);
	vec3 f = fract(x);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash31(i), hash31(i + vec3(1, 0, 0)), f.x),
			mix(hash31(i + vec3(0, 1, 0)), hash31(i + vec3(1, 1, 0)), f.x), f.y),
			mix(mix(hash31(i + vec3(0, 0, 1)), hash31(i + vec3(1, 0, 1)), f.x),
			mix(hash31(i + vec3(0, 1, 1)), hash31(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

// Linear light of the painting around a world position; zero when there is no painting.
vec3 plate_light(vec3 world) {
	if (!plate_on) {
		return vec3(0.0);
	}
	vec2 uv = vec2(dot(world, plate_u.xyz) + plate_u.w, dot(world, plate_v.xyz) + plate_v.w);
	vec3 a = textureLod(plate_a, uv, plate_lod).rgb;
	vec3 b = textureLod(plate_b, uv, plate_lod).rgb;
	return max(mix(a, b, plate_mix), vec3(0.0));
}

// Mean light of the whole painting: its smallest mip level.
vec3 plate_mean() {
	if (!plate_on) {
		return vec3(1.0);
	}
	return max(mix(textureLod(plate_a, vec2(0.5), 16.0).rgb, textureLod(plate_b, vec2(0.5), 16.0).rgb, plate_mix), vec3(1e-4));
}

float luma(vec3 c) {
	return dot(c, vec3(0.2126, 0.7152, 0.0722));
}
