"""Five procedural materials mixed as fields and lit once: trial F15 (docs/GUI_STYLING_TRIALS.md,
"Texture rendering"). A private prototype on the existing effect interface, with no framework change.

    from meltygui import style
    from meltygui.view.common.texture_fields import mixed

    with style(effect=mixed((0.5, 0.5, 0.0, 0.0, 0.0))):       # half METAL, half GLASS
        draw_list.add_rect_filled(...)
    with style(effect=mixed(lambda: Mix.weights, light=lambda: Mix.light)):      # follows a @save class

The five coordinates are `BASIS`, in that order. Each generator writes the same quantities at a
pixel: relief (a height and its slope), roughness, tint, metal, gloss, glow, cover (opacity) and
grain (the direction of its scratches). `FIELDS` adds them up by weight and lights the sum once.
The weight that is left of 1.0 belongs to the fill as styled, a flat matt field that lighting
returns as it is, so all zeros is the existing background, exactly.

Everything is drawn from the pixel, math and `seed`: no image, atlas or backdrop is read.

Levers, all values of the effect (`FIELDS(depth=2.0)`), each of which can be a rule:
- `weights`, `fifth`: the five coordinates (a value holds four floats at most, so the fifth is its own).
- `light`: the lamp, pixels from the shape's top left and its height over the surface.
- `depth`: relief strength, 0.0 is flat. `zoom`: pattern scale, 2.0 for a display of twice the density.
- `keep`: 0.0 adds slopes by weight; 1.0 divides them by the length of the weights, so two
  unrelated reliefs keep their strength at the midpoint instead of halving.
- `joined`: 1.0 places the pattern and lamp in the pass, one field across neighbouring shapes.
- `blend`: 1.0 is the control: light each material by itself and mix the pictures (trial F14's way).
- `show`: 1.0 gives (height, slope) as numbers, 2.0 the tint, 3.0 (rough, metal, cover), 4.0 the grain.

To change a material, edit its block in `BODY`: every block adds to the same sums. A grain
direction is kept as twice its angle so that two directions at right angles cancel to none
and a weight near zero cannot flip the result.
"""
from meltygui.core.styling.effect import effect

BASIS = ('METAL', 'GLASS', 'SOURCE_CODE', 'DISK', 'MEMORY')
SEED = 42.0
LIGHT = (72.0, 30.0, 140.0)

BODY = '''
#define F15_HASH(v) fract(sin(dot((v) + seed, vec2(12.9898, 78.233))) * 43758.5453)
#define F15_RAMP(v, a, e) smoothstep((a) - (e), (a) + (e), (v))
#define F15_UNIT(v, a, e) clamp(((v) - (a)) / (2.0 * (e)) + 0.5, 0.0, 1.0)
#define F15_RISE(v, a, e) (6.0 * F15_UNIT(v, a, e) * (1.0 - F15_UNIT(v, a, e)) / (2.0 * (e)))
    float given[5] = float[5](max(weights.x, 0.0), max(weights.y, 0.0), max(weights.z, 0.0), max(weights.w, 0.0), max(fifth, 0.0));
    float total = given[0] + given[1] + given[2] + given[3] + given[4];
    if (total <= 0.0) return color;
    for (int i = 0; i < 5; ++i) given[i] /= max(total, 1.0);
    float rest = max(1.0 - total, 0.0);
    vec4 ground = color.a > 0.0 ? vec4(color.rgb / color.a, color.a) : vec4(0.0);
    vec2 at = joined > 0.5 ? p + rect.xy : p;
    vec2 q = at / zoom;
    float soft = 0.6 / zoom;                    // half an edge in pattern pixels: 1.2 px on screen
    vec4 result = vec4(0.0);
    int passes = blend > 0.5 ? 5 : 1;
    for (int k = 0; k < passes; ++k) {
        float u[5] = given;
        float base = rest, gain = 1.0;
        if (blend > 0.5) {
            gain = given[k];
            if (gain <= 0.0) continue;
            u = float[5](0.0, 0.0, 0.0, 0.0, 0.0);
            u[k] = 1.0;
            base = 0.0;
        }
        vec2 slope = vec2(0.0), grain = vec2(0.0);
        vec3 tint = base * ground.rgb, glow = vec3(0.0);
        float high = 0.0, rough = base, metal = 0.0, gloss = 0.0, cover = base * ground.a, energy = base * base;
        for (int i = 0; i < 5; ++i) energy += u[i] * u[i];

        if (u[0] > 0.0) {
            // METAL: noise stretched along x, in three octaves of finer streaks, and grain along x.
            vec2 cell = vec2(120.0, 2.6);
            float strength = 0.34, streak = 0.0;
            for (int o = 0; o < 3; ++o) {
                float seen = smoothstep(1.0, 2.0, cell.y * zoom);       // a streak under a pixel fades out
                vec2 x = q / cell + float(o) * 17.0;
                vec2 corner = floor(x), f = fract(x), s = f * f * (3.0 - 2.0 * f), ds = 6.0 * f * (1.0 - f);
                float a = F15_HASH(corner), b = F15_HASH(corner + vec2(1.0, 0.0));
                float c = F15_HASH(corner + vec2(0.0, 1.0)), d = F15_HASH(corner + vec2(1.0, 1.0));
                float low = mix(a, b, s.x), up = mix(c, d, s.x);
                streak += seen * strength * (mix(low, up, s.y) - 0.5);
                slope += u[0] * seen * strength * vec2(ds.x * mix(b - a, d - c, s.y), ds.y * (up - low)) / cell;
                strength *= 0.7;
                cell *= vec2(0.6, 0.55);
            }
            high += u[0] * streak;
            tint += u[0] * vec3(0.60, 0.62, 0.66) * (1.0 + 0.5 * streak);
            rough += u[0] * 0.42; metal += u[0]; gloss += u[0] * 0.9; cover += u[0];
            grain += u[0] * vec2(0.9, 0.0);
        }
        if (u[1] > 0.0) {
            // GLASS: a quarter round bevel all along the edge, and a body with a slow drift of colour.
            float bevel = 6.0 * zoom, fall = 1.0 - clamp(-shape(p) / bevel, 0.0, 1.0);
            float arch = sqrt(max(1.0 - fall * fall, 0.03));
            slope -= u[1] * (fall / arch) * normal(p);
            high += u[1] * 6.0 * arch;
            vec2 x = q / 90.0 + 31.0;
            vec2 corner = floor(x), f = fract(x), s = f * f * (3.0 - 2.0 * f);
            float drift = mix(mix(F15_HASH(corner), F15_HASH(corner + vec2(1.0, 0.0)), s.x),
                              mix(F15_HASH(corner + vec2(0.0, 1.0)), F15_HASH(corner + vec2(1.0, 1.0)), s.x), s.y);
            tint += u[1] * mix(vec3(0.30, 0.66, 0.86), vec3(0.58, 0.80, 0.66), drift);
            rough += u[1] * 0.14; gloss += u[1]; cover += u[1] * 0.45;
        }
        if (u[2] > 0.0) {
            // SOURCE_CODE: lines 9 px apart, each a few strokes in 26 px slots, short or long, behind an indent.
            float line = floor(q.y / 9.0), down = q.y - line * 9.0;
            float indent = 12.0 * (floor(3.0 * F15_HASH(vec2(floor(line / 3.0), 3.0))) + step(0.6, F15_HASH(vec2(line, 9.0))));
            float along = q.x - 8.0 - indent, slot = floor(along / 26.0), within = along - slot * 26.0;
            float words = 1.0 + floor(5.0 * F15_HASH(vec2(line, 1.0)));
            float kind = F15_HASH(vec2(line, slot + 20.0));
            float reach = kind < 0.45 ? 9.0 : 21.0;
            float written = step(-0.5, slot) * step(slot, words - 0.5) * step(0.14, F15_HASH(vec2(line, 7.0)));
            float mx = F15_RAMP(within, 1.0, soft) - F15_RAMP(within, 1.0 + reach, soft);
            float my = F15_RAMP(down, 3.0, soft) - F15_RAMP(down, 6.0, soft);
            float dx = F15_RISE(within, 1.0, soft) - F15_RISE(within, 1.0 + reach, soft);
            float dy = F15_RISE(down, 3.0, soft) - F15_RISE(down, 6.0, soft);
            float ink = written * mx * my;
            vec3 hue = kind < 0.3 ? vec3(0.85, 0.45, 0.16) : kind < 0.75 ? vec3(0.50, 0.72, 0.95) : vec3(0.52, 0.80, 0.42);
            slope += u[2] * 0.6 * written * vec2(dx * my, mx * dy);
            high += u[2] * 0.6 * ink;
            tint += u[2] * mix(vec3(0.02, 0.023, 0.03), hue, ink);
            glow += u[2] * 0.22 * hue * ink;
            rough += u[2] * mix(0.9, 0.4, ink); gloss += u[2] * mix(0.1, 0.5, ink); cover += u[2];
        }
        if (u[3] > 0.0) {
            // DISK: tracks 4 px apart about one hub, bands of three tracks, a written sector in one of eight.
            vec2 from = q - vec2(96.0, 60.0);
            float radius = length(from);
            vec2 away = from / max(radius, 1e-3);
            float hub = smoothstep(5.0, 12.0, radius), seen = smoothstep(1.2, 2.4, 4.0 * zoom);
            float turn = 6.2831853 * radius / 4.0;
            slope -= u[3] * hub * seen * 0.2 * (6.2831853 / 4.0) * sin(turn) * away;
            high += u[3] * hub * seen * 0.2 * cos(turn);
            float band = floor(radius / 12.0), across = radius / 12.0 - band;
            float around = (atan(from.y, from.x) / 6.2831853 + 0.5) * 16.0 + 16.0 * F15_HASH(vec2(band, 30.0));
            float part = fract(around), arc = soft / max(radius * 6.2831853 / 16.0, 1e-3), ring = soft / 12.0;
            float sector = step(F15_HASH(vec2(band, mod(floor(around), 16.0) + 40.0)), 0.12) * hub
                * smoothstep(0.0, 2.0 * arc, part) * (1.0 - smoothstep(1.0 - 2.0 * arc, 1.0, part))
                * smoothstep(0.0, 2.0 * ring, across) * (1.0 - smoothstep(1.0 - 2.0 * ring, 1.0, across));
            tint += u[3] * mix(vec3(0.30, 0.29, 0.35), vec3(0.80, 0.50, 0.18), 0.85 * sector);
            rough += u[3] * mix(0.24, 0.45, sector); metal += u[3] * 0.9; gloss += u[3] * 0.9; cover += u[3];
            grain -= u[3] * hub * 0.9 * vec2(away.x * away.x - away.y * away.y, 2.0 * away.x * away.y);
        }
        if (u[4] > 0.0) {
            // MEMORY: banks of 12 by 9 cells, each cell 5 by 4 px, banks 8 px apart, one cell in twenty lit.
            vec2 pitch = vec2(68.0, 44.0), bank = floor(q / pitch), local = q - bank * pitch - 4.0;
            vec2 spot = floor(local / vec2(5.0, 4.0)), inner = local - spot * vec2(5.0, 4.0);
            float edge = min(soft, 0.5), seen = smoothstep(1.2, 2.4, 4.0 * zoom);
            float bx = F15_RAMP(local.x, 0.0, soft) - F15_RAMP(local.x, 60.0, soft);
            float by = F15_RAMP(local.y, 0.0, soft) - F15_RAMP(local.y, 36.0, soft);
            float cx = F15_RAMP(inner.x, 0.5, edge) - F15_RAMP(inner.x, 4.5, edge);
            float cy = F15_RAMP(inner.y, 0.5, edge) - F15_RAMP(inner.y, 3.5, edge);
            float dbx = F15_RISE(local.x, 0.0, soft) - F15_RISE(local.x, 60.0, soft);
            float dby = F15_RISE(local.y, 0.0, soft) - F15_RISE(local.y, 36.0, soft);
            float dcx = F15_RISE(inner.x, 0.5, edge) - F15_RISE(inner.x, 4.5, edge);
            float dcy = F15_RISE(inner.y, 0.5, edge) - F15_RISE(inner.y, 3.5, edge);
            float cells = mix(0.55, cx * cy, seen), chip = bx * by * cells;
            float lit = step(F15_HASH(bank * vec2(13.0, 7.0) + spot + 60.0), 0.05);
            slope += u[4] * 0.45 * vec2(dbx * by * cells + seen * bx * by * dcx * cy, bx * dby * cells + seen * bx * by * cx * dcy);
            high += u[4] * 0.45 * chip;
            tint += u[4] * mix(vec3(0.025, 0.06, 0.055), vec3(0.06, 0.19, 0.15), chip);
            glow += u[4] * 0.9 * lit * chip * vec3(0.25, 1.0, 0.55);
            rough += u[4] * mix(0.8, 0.5, chip); metal += u[4] * 0.25 * chip; gloss += u[4] * mix(0.15, 0.45, chip); cover += u[4];
        }

        // One light for the sum. A flat matt field comes back as its tint: the ground is untouched.
        float kept = mix(1.0, inversesqrt(max(energy, 1e-4)), keep);
        slope *= depth * kept;
        if (show > 0.5) return show < 1.5 ? vec4(high, slope, 1.0) : show < 2.5 ? vec4(tint, 1.0)
            : show < 3.5 ? vec4(rough, metal, cover, 1.0) : vec4(grain, energy, 1.0);
        vec3 n = normalize(vec3(-slope, 1.0));
        vec3 lamp = normalize(vec3(light.xy * zoom - at, light.z * zoom));
        float diffuse = 0.4 + 0.6 * max(dot(n, lamp), 0.0) / max(lamp.z, 0.05);
        vec3 mid = normalize(lamp + vec3(0.0, 0.0, 1.0));
        float up = dot(n, mid);
        vec2 side = (mid - n * up).xy;
        float width = max(rough * rough, 0.004), strong = length(grain);
        vec2 way = grain * (min(strong, 0.95) / max(strong, 1e-5));
        strong = min(strong, 0.95);
        // A lobe 1.0 at its middle, narrow along the grain and wide across it. Its height keeps the
        // light it spreads: a rough surface has a faint wide sheen, a smooth one a small hot spot (4.0 at most).
        float spread = ((2.0 + 2.1 * strong) * dot(side, side)
            + 3.9 * (way.x * (side.x * side.x - side.y * side.y) + way.y * 2.0 * side.x * side.y)) / (2.0 * width * width) + up * up;
        float lobe = up > 0.0 ? pow(up * up / spread, 2.0) : 0.0;
        float toward = dot(n.xy, lamp.xy) / (length(n.xy) * length(lamp.xy) + 1e-4);
        float glint = pow(1.0 - n.z, 1.5) * (0.3 + 0.7 * (0.5 + 0.5 * toward)) * (1.0 - rough) * 0.9;
        float peak = min(0.05 * sqrt((1.0 + 3.0 * strong) * (1.0 - 0.9 * strong)) / (width * width), 4.0);
        vec3 shine = gloss * (mix(vec3(0.04), tint, min(metal, 1.0)) * lobe * peak + glint);
        vec4 lit = vec4(tint * diffuse * mix(1.0, 0.5, min(metal, 1.0)) * cover + shine + glow, cover);
        result += gain * lit;
    }
    if (blend > 0.5) result += rest * color;
    return result;
#undef F15_HASH
#undef F15_RAMP
#undef F15_UNIT
#undef F15_RISE
'''

FIELDS = effect(BODY, weights=(0.0, 0.0, 0.0, 0.0), fifth=0.0, light=LIGHT, depth=1.0, zoom=1.0, seed=SEED,
                keep=0.0, joined=0.0, blend=0.0, show=0.0)


def mixed(coordinates, **values):
    """`FIELDS` at five coordinates of `BASIS`: a tuple, or a function that gives one (asked as
    frames come, so a moved coordinate redraws with no body run). `values` are its other levers."""
    if callable(coordinates):
        return FIELDS(weights=lambda: tuple(coordinates()[:4]), fifth=lambda: coordinates()[4], **values)
    return FIELDS(weights=tuple(coordinates[:4]), fifth=coordinates[4], **values)
