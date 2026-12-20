"""Common fills for style(effect=...). Call an effect to override its defaults."""

from meltygui import effect as _effect

__all__ = ['glass', 'shadow', 'blur']


glass = _effect("""
    float rim = bevel > 0.0 ? smoothstep(-bevel, 0.0, shape(p)) : 0.0;
    vec2 n = normal(p);
    vec2 q = (p - size * 0.5) / (zoom == 0.0 ? 1.0 : zoom) + size * 0.5;
    vec4 bg = behind(q + n * bend * rim * rim, blur);
    float highlight = pow(abs(dot(n, vec2(0.6, 0.8))), 5.0);
    return mix(bg, color, frost) + vec4(vec3(highlight * rim * shine), 0.0);
""", blur=8., frost=0.1, bend=16., bevel=24., zoom=1., shine=0.3)


shadow = _effect("""
    float d = shape(p - offset);
    float coverage = blur > 0.0 ? 1.0 - smoothstep(-blur, blur, d) : step(d, 0.0);
    return vec4(tint, 1.0) * (strength * coverage);
""", offset=(0., 6.), blur=12., strength=0.35, tint=(0., 0., 0.), reach=32)


blur = _effect("return behind(p, radius);", radius=8.)
