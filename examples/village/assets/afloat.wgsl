// The water moves what is just above it, and hides what is below.
// for: sprite
struct Settings {
    depth: f32,  // 0 to 6 = 2, in pixels from the bottom
    speed: f32,  // 0 to 4 = 1
}

fn shade(at: vec2f, s: Settings) -> vec4f {
    let up = thing.size.y - floor(at.y);
    let wave = round(sin(thing.time * s.speed * 3.0 + floor(at.x) * 0.9));
    let here = pixel(at);
    if (up <= s.depth + wave) {
        return vec4f(mix(here.rgb, vec3f(0.55, 0.8, 0.95), 0.6), here.a * 0.7);
    }
    return here;
}
