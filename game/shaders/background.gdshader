// The pre-rendered still as a full-screen quad. It writes the still's colour and its depth, so
// real-time objects behind a wall, a post or the cart fail the depth test where the still is closer.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_always, shadows_disabled, fog_disabled;

uniform sampler2D background : source_color, filter_linear;
// metres along the camera axis, one texel per background pixel
uniform sampler2D depth_m : filter_nearest;

void vertex() {
	// QuadMesh of size 2: VERTEX.xy is already in clip space
	POSITION = vec4(VERTEX.xy, 0.5, 1.0);
}

void fragment() {
	ALBEDO = texture(background, SCREEN_UV).rgb;
	float d = texture(depth_m, SCREEN_UV).r;
	// orthographic: view-space depth does not depend on x and y
	vec4 clip = PROJECTION_MATRIX * vec4(0.0, 0.0, -d, 1.0);
	DEPTH = clip.z / clip.w;
}
