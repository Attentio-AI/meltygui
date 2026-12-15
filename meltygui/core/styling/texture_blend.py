"""Blend procedural appearances: wave one trial F14 (docs/GUI_STYLING_TRIALS.md, "Texture rendering").

    from meltygui import style
    from meltygui.core.styling.texture_blend import blend

    with style(effect=blend((0.5, 0.5, 0.0, 0.0, 0.0))):       # half METAL, half GLASS
        draw_list.add_rect_filled(...)
    LOOK = style(effect=blend(lambda: Mix.weights))            # weights that move: no body runs, no shader compiles

A weight vector over `BASIS` (METAL, GLASS, SOURCE_CODE, DISK, MEMORY) is a list of effects for
`style(effect=...)`: `BASE` keeps `1 - sum(weights)` of the fill as written, then each texture
adds `w` times its finished appearance at the same sample point. Every appearance is linear and
premultiplied, so the result is the weighted sum of the finished pictures: all zero is the fill
as written, one weight of 1 is that texture alone, and the order of the stages does not matter.
Weights are not limited: over one or below zero is the same sum.

One program serves every vector (effect.py: a list is one fragment shader, each stage a function
with its own uniforms), so a moving weight is a uniform. A stage whose weight is 0 returns at once
(lever `SKIP`).

A texture is a function of the pixel, numbers and `SEED`: no image, no clock, no pointer. To add
one, write its body (`return color + w * vec4(rgb * a, a);` at sample point `s`) and name it in
`BASIS`. Levers: the constants below, in logical pixels and sRGB.

What the effect interface does not give a stage, worked around here:
- helper functions: a body is the inside of one function, so the hash and the box filter are
  macros (`COMMON`), defined by the first stage that is compiled.
- the fill as written after the first stage: `BASE` scales it, so a texture cannot tint by it.
- the shape's place in the pass: `field=1` samples in the pass's pixels through the `rect` and
  `whole` uniforms of effect.py's `GIVEN`, which bodies are not promised.
"""
from meltygui.core.styling.effect import effect

SEED = 42                           # every pattern's random numbers
LIGHT = (-0.5, -0.7)                # where the light is, from a point of the surface (up and left)
SKIP = True                         # a stage of weight 0 returns before it samples
# METAL: fine directional grain and a broad highlight.
STEEL, SHINE = (0.56, 0.58, 0.62), (0.90, 0.92, 0.96)
GRAIN, FINE = 18.0, 4.0             # length of a streak and of the finer one on it; a streak is 1 px tall
BAND = 0.30                         # width of the highlight, as a share of the card
# GLASS: soft translucent colour and a narrow analytic rim.
PANE = (0.55, 0.76, 0.98)
COVER, FALL = 0.26, 0.14            # alpha at the bottom, and how much more at the top
RIM, GLINT, EDGE = 2.5, 0.85, 0.30  # rim width, its light where it faces LIGHT, and its alpha
# SOURCE_CODE: rows of short and long aligned strokes with changing indent.
PAPER, TEXT, KEYWORD, STRING = (0.09, 0.10, 0.12), (0.72, 0.76, 0.80), (0.86, 0.52, 0.30), (0.52, 0.76, 0.46)
LINE, STROKE, CHAR, SLOT, INDENT, MARGIN = 9.0, 3.0, 4.0, 40.0, 12.0, 10.0
# DISK: concentric tracks and occasional sectors.
PLATTER, GROOVE, SECTOR, HUB = (0.20, 0.22, 0.27), (0.07, 0.08, 0.10), (0.95, 0.66, 0.20), (0.46, 0.48, 0.52)
TRACK, CUT, SECTORS, WRITTEN, SHEEN = 5.0, 1.0, 16.0, 0.16, 0.10
# MEMORY: banks of fine rectangular cells with sparse activity.
BOARD, IDLE, LIVE = (0.06, 0.07, 0.09), (0.17, 0.22, 0.27), (0.30, 0.95, 0.76)
CELL, BANK, GAP, ACTIVE = (6.0, 4.0), (8.0, 4.0), 1.0, 0.07


def lin(srgb):
    """An sRGB colour of the levers as a GLSL vec3 of linear light."""
    return 'vec3(%s)' % ', '.join(f'{c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4:.5f}' for c in srgb)


# A hash of a cell and a key (lowbias32 on whole numbers: the same on every GPU), and how much of
# the stretch a..b a pixel `w` wide at `x` covers.
COMMON = f'''
#ifndef BLEND_HASH
#define BLEND_A(x) (((x) ^ ((x) >> 16u)) * 0x7feb352du)
#define BLEND_B(x) (((x) ^ ((x) >> 15u)) * 0x846ca68bu)
#define BLEND_C(x) ((x) ^ ((x) >> 16u))
#define BLEND_HASH(x) (float(BLEND_C(BLEND_B(BLEND_A(x))) >> 8u) * (1.0 / 16777216.0))
#define BLEND_KEY(c, k) (uint(int((c).x) + 32768) * 0x9E3779B1u ^ uint(int((c).y) + 32768) * 0x85EBCA77u ^ ({SEED}u + (k)) * 0xC2B2AE3Du)
#define BLEND_BOX(a, b, x, w) clamp((min(b, (x) + 0.5 * (w)) - max(a, (x) - 0.5 * (w))) / (w), 0.0, 1.0)
#endif
    {'if (w == 0.0) return color;' if SKIP else ''}
    vec2 s = (p + field * rect.xy) / scale;         // the sample point: the card's own, or the pass's (field 1)
    vec2 ext = mix(size, whole, field) / scale;     // what the pattern is laid out in
    float px = fwidth(s.x);                         // one pixel of the pass, in the pattern's
'''
VALUES = dict(w=0.0, scale=1.0, field=0.0)

BASE = effect('return color * rest;', rest=1.0)

METAL = effect(COMMON + f'''
    float row = floor(s.y);
    uint k = BLEND_KEY(vec2(0.0, row), 1u);
    float x = s.x / {GRAIN} + BLEND_HASH(k) * 64.0, i = floor(x), f = x - i;
    uint a = BLEND_KEY(vec2(i, row), 2u), b = BLEND_KEY(vec2(i + 1.0, row), 2u);
    float grain = mix(BLEND_HASH(a), BLEND_HASH(b), f * f * (3.0 - 2.0 * f));
    x = s.x / {FINE} + BLEND_HASH(k) * 512.0; i = floor(x); f = x - i;
    a = BLEND_KEY(vec2(i, row), 3u); b = BLEND_KEY(vec2(i + 1.0, row), 3u);
    grain = 0.6 * grain + 0.4 * mix(BLEND_HASH(a), BLEND_HASH(b), f);
    float across = dot(s / ext - vec2(0.30, 0.28), normalize(vec2(0.35, 1.0)));
    float band = exp(-across * across / {BAND * BAND});
    vec3 rgb = {lin(STEEL)} * (0.62 + 0.38 * grain) + {lin(SHINE)} * band * (0.45 + 0.55 * grain);
    return color + w * vec4(rgb, 1.0);
''', **VALUES)

GLASS = effect(COMMON + f'''
    float rim = smoothstep(-{RIM}, 0.0, shape(p));
    float lit = 0.5 + 0.5 * dot(normal(p), normalize(vec2({LIGHT[0]}, {LIGHT[1]})));
    float a = {COVER} + {FALL} * (1.0 - s.y / ext.y);
    vec4 pane = vec4({lin(PANE)} * a, a) + rim * vec4(vec3({GLINT} * (0.25 + 0.75 * lit)), {EDGE});
    return color + w * pane;
''', **VALUES)

SOURCE_CODE = effect(COMMON + f'''
    float row = floor(s.y / {LINE}), y = s.y - row * {LINE};
    uint k = BLEND_KEY(vec2(0.0, row), 10u), block = BLEND_KEY(vec2(1.0, floor(row / 3.0)), 11u);
    float depth = floor(BLEND_HASH(block) * 3.0) + step(0.55, BLEND_HASH(k));
    float x = s.x - {MARGIN} - depth * {INDENT}, slot = floor(x / {SLOT});
    uint word = BLEND_KEY(vec2(slot, row), 12u), next = k + 7u, gone = k + 3u, tone = word + 5u;
    float length_ = {CHAR} * (2.0 + floor(BLEND_HASH(word) * {SLOT / CHAR - 3.0}));
    float words = 1.0 + floor(BLEND_HASH(next) * 4.0);
    float ink = BLEND_BOX(0.0, length_, x - slot * {SLOT}, px)
        * BLEND_BOX({(LINE - STROKE) * 0.5}, {(LINE + STROKE) * 0.5}, y, px)
        * step(0.0, slot) * step(slot, words - 0.5) * step(0.1, BLEND_HASH(gone));
    float kind = BLEND_HASH(tone);
    vec3 pen = slot < 0.5 && kind < 0.45 ? {lin(KEYWORD)} : kind > 0.8 ? {lin(STRING)} : {lin(TEXT)};
    return color + w * vec4(mix({lin(PAPER)}, pen, ink), 1.0);
''', **VALUES)

DISK = effect(COMMON + f'''
    vec2 c = s - 0.5 * ext;
    float out_ = length(c), t = out_ / {TRACK}, track = floor(t), turn = atan(c.y, c.x);
    float groove = BLEND_BOX({-0.5 * CUT}, {0.5 * CUT}, (t - track - step(0.5, t - track)) * {TRACK}, px);
    float around = (turn / 6.2831853 + 0.5) * {SECTORS}, sector = floor(around), arc = out_ * 6.2831853 / {SECTORS};
    uint k = BLEND_KEY(vec2(sector, track), 20u);
    float lit = step(BLEND_HASH(k), {WRITTEN}) * BLEND_BOX(0.5, arc - 0.5, (around - sector) * arc, px) * (1.0 - groove);
    vec3 rgb = mix({lin(PLATTER)} + {SHEEN} * pow(abs(cos(turn - 0.95)), 8.0), {lin(GROOVE)}, groove);
    rgb = mix(mix(rgb, {lin(SECTOR)}, lit), {lin(HUB)}, 1.0 - smoothstep({2.0 * TRACK} - px, {2.0 * TRACK}, out_));
    return color + w * vec4(rgb, 1.0);
''', **VALUES)

MEMORY = effect(COMMON + f'''
    vec2 pitch = vec2({CELL[0]}, {CELL[1]}), bank_pitch = pitch * vec2({BANK[0] + 1.0}, {BANK[1] + 1.0});
    vec2 g = s - {MARGIN * 0.5}, bank = floor(g / bank_pitch), in_bank = g - bank * bank_pitch;
    vec2 cell = floor(in_bank / pitch), in_cell = in_bank - cell * pitch;
    float cover = step(cell.x, {BANK[0] - 0.5}) * step(cell.y, {BANK[1] - 0.5})
        * BLEND_BOX({GAP}, pitch.x, in_cell.x, px) * BLEND_BOX({GAP}, pitch.y, in_cell.y, px);
    uint k = BLEND_KEY(bank * 64.0 + cell, 30u), dim = k + 1u;
    vec3 lamp = mix({lin(IDLE)} * (0.7 + 0.3 * BLEND_HASH(dim)), {lin(LIVE)}, step(BLEND_HASH(k), {ACTIVE}));
    return color + w * vec4(mix({lin(BOARD)}, lamp, cover), 1.0);
''', **VALUES)

BASIS = (METAL, GLASS, SOURCE_CODE, DISK, MEMORY)
NAMES = ('METAL', 'GLASS', 'SOURCE_CODE', 'DISK', 'MEMORY')


def weight(weights, at):
    """The rule of one stage's weight: the same rule for the same `weights` and place."""
    return lambda: weights()[at]

def blend(weights, textures=BASIS, scale=1.0, field=0.0):
    """The effects of `style(effect=...)` that draw the `weights` of `textures`: a tuple of numbers,
    or a function of nothing that returns one (asked as frames arrive: build it once, not per run).
    `scale` enlarges every pattern; `field=1.0` samples in the pass's pixels, so cards side by side
    cut one shared pattern (0.0: each card its own, moving with it)."""
    if callable(weights):
        return [BASE(rest=lambda: 1.0 - sum(weights()))] + [
            one(w=weight(weights, at), scale=scale, field=field) for at, one in enumerate(textures)]
    if len(weights) != len(textures):
        raise TypeError(f'blend takes one weight for each of its {len(textures)} textures, not {weights!r}')
    return [BASE(rest=1.0 - sum(weights))] + [one(w=w, scale=scale, field=field) for one, w in zip(textures, weights)]
