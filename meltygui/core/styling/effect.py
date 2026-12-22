"""Effects: a fragment shader as a style.

    from meltygui import effect, style

    SHADOW = effect('''
        float a = 1.0 - smoothstep(-blur, blur, shape(p - offset));
        return vec4(0.0, 0.0, 0.0, strength * a);
    ''', offset=(0.0, 4.0), blur=12.0, strength=0.35, reach=24)

    with style(effect=SHADOW):                          # or a body alone: style(effect='return color * 0.9;')
        draw_list.add_rect_filled(...)
    with style(effect=[SHADOW, GLASS(frost=0.5)]):      # a list; an effect called is the same one with other values

The string is the body of `vec4 (vec2 p, vec4 color)`: what it returns is drawn in place of each
fill under the style (each level: an opaque filled rectangle, and a view's own `tint`), cut to
the fill's shape. Colours are linear and premultiplied, with no ceiling: `color * 0.5` is half
see-through, a colour with no alpha adds light, 4.0 is an HDR white.

What a body is given (`NAMES`):
- `p`: the pixel, from the top left of the shape. `size`: the shape's size. `color`: its fill as
  styled (in a list: what the effect before it returned).
- `shape(q)`: the distance from `q` to the shape's edge in pixels, negative inside, with its round
  corners. `normal(q)`: the direction out of the shape there.
- `behind(q)`: what is already drawn at `q`, as if the shape were not there, and `behind(q, blur)`
  the same blurred over `blur` pixels. It is what the pass that draws the shape holds. A view
  that reads it is kept in the pass of the view around it (the cache gives it no texture of its
  own: `Styles.backdrops`). With auto caching, floating windows can also sample lower window
  textures and roots in this surface (glass_regions.py). Disable auto caching to compare isolation.
- `time`: seconds, which keeps the frames coming. `mouse`: the pointer, in the pixels of `p`.
- Each keyword of the call, as a value of that name: a number is a float, a tuple of two, three or
  four a vec2, vec3 or vec4. Calling the effect gives the same one with other values, and there
  a value can be a rule: `GLOW(radius=lambda parent: parent * 0.5)` is asked for each level with
  the value on the level around it (as written on the outermost), and `GLOW(radius=lambda:
  Look.glow)` reads a setting. A rule that answers anew redraws with no view body run.
- `reach=` is no value of the body: an effect given one is drawn under the shape, that many pixels
  out on every side (a shadow, a glow), wherever it stands in a list. The effects without one are
  inside the shape and run in their order, each on what the last returned. A new reach runs the
  view, since it sizes what is drawn. A view's own ground (its `tint`, or a fill of its body that
  covers it) reaches past the view's rectangle, into the view around it; any other fill is cut
  at the edge of its view, as all a view draws is. (With `Toggles.Rust.auto_cache` off every view
  is a texture of its own size, and a ground's reach is cut at it too.)

An effect is for the fills a body paints in its block and for the view it is given to or called
under, not for the views that view calls (as `base`): `style(inside={object: style(effect=...)})`
is everything inside. `effect=[]` is none from there in. A body that does not compile says so once
(stderr) and its fills are drawn as written.

Where things are, and how to change them:
- Here: the effect and its values (`Effect`), the effects of one style made ready (`Look`:
  `parts`, one program for what is inside the shape and one for each effect under it), and the
  GLSL a part is assembled into (`fragment`, `GIVEN`). To give bodies another name, add it to
  `GIVEN` and `NAMES`; a uniform that changes per shape is set in `draw_look` (texture.rs).
- relative_style.py: `style(effect=)`, which look is in force for a run and a block
  (`begin_view`, `Capture.block`), and what moves without a body run (`Styles.move`).
- The binding (meltygui-imgui: relative_style.h, `Look` and `LookRow`): a level under effects is
  written as a draw command of its own with a row of its shape and values; a value's rule is
  asked there. The raster (native/gui_prototype/src/texture.rs: `draw_look`) draws that command
  with the part's program.

Cost: a fill under no effect is one test in the binding and each raster command one compare. Under
an effect a level is one more draw command: a run of commands of one program sets the program
and what it is given of the pass once, and each command its own row (`draw_look`). A shape that
reads `behind` has the pass copied where it was drawn since the last copy. A block that opens
again in a run hands the binding the telling it has (relative_style.py: `Styles.tell_look`), and
one that is as it was in the last run has its row of that run (`Context.enter`).
Measured (tests/benchmark_style_effect.py, 512 levels): 0.9 us a level under one block, 0.5 us
of it the effect; a block of its own around each costs 1.8 us more; a value that moves replays
the pass at 0.25 us a command; a shape that reads `behind` 1.8 us.
"""
import weakref

# What a body is given besides its values: none of them can be the name of a value.
NAMES = ('p', 'color', 'size', 'time', 'mouse', 'shape', 'normal', 'behind')
KINDS = (None, 'float', 'vec2', 'vec3', 'vec4')
# Lever: the taps of `behind(q, blur)`, on a spiral out to `blur` pixels, weighted as a bell.
TAPS = 32
# GLSL 330 only allows constant sampler indices. Keep this count aligned with Regions.layers.
SAMPLES = '\n'.join(
    f'    if (info.z <= {i}. || result.a >= 1.) return result;\n'
    f'    regionSample(result, at, {i}, regionImage[{i}]);' for i in range(12))
# What every program begins with. `rect` is the shape in the pass, `corners` its radii (top left,
# top right, bottom right, bottom left), `whole` the pass's size, `pointer` the pointer in the pass.
GIVEN = f'''#version 330 core
#if defined(GL_ARB_shading_language_420pack) && defined(MELTY_REGIONS)
#extension GL_ARB_shading_language_420pack : enable
layout(binding=2) uniform sampler1D regionMap;
layout(binding=3) uniform sampler2D regionImage[12];

// Front to back. Never fetch a lower texture past opaque cover.
void regionSample(inout vec4 result, vec2 at, int i, sampler2D layer) {{
    vec4 box = texelFetch(regionMap, i + 1, 0);
    vec2 here = at - box.xy;
    if (any(lessThan(here, vec2(0))) || any(greaterThanEqual(here, box.zw))) return;
    vec2 uv = here / vec2(textureSize(layer, 0));
    vec4 c = textureLod(layer, vec2(uv.x, 1.0 - uv.y), 0.);
    result += vec4(c.rgb * c.a, c.a) * (1. - result.a);
}}
vec4 regions(vec2 at, vec4 result, vec4 info) {{
    at += info.xy;
{SAMPLES}
    return result;
}}
#endif
in vec2 Pos; in vec4 Color;
uniform vec4 rect; uniform vec4 corners; uniform vec2 whole; uniform vec2 pointer; uniform float time;
uniform sampler2D backdrop;
layout(location=0) out vec4 Out;
vec2 size; vec2 mouse;
float shape(vec2 q) {{
    vec2 c = q - size * 0.5;
    float r = c.x < 0.0 ? (c.y < 0.0 ? corners.x : corners.w) : (c.y < 0.0 ? corners.y : corners.z);
    r = min(r, min(size.x, size.y) * 0.5);
    vec2 d = abs(c) - size * 0.5 + r;
    return min(max(d.x, d.y), 0.0) + length(max(d, 0.0)) - r;
}}
vec2 normal(vec2 q) {{
    vec2 e = vec2(0.5, 0.0);
    vec2 g = vec2(shape(q + e.xy) - shape(q - e.xy), shape(q + e.yx) - shape(q - e.yx));
    return g / max(length(g), 1e-6);
}}
vec4 behind(vec2 q) {{
    vec2 at = (q + rect.xy) / whole;
    vec4 local = texture(backdrop, vec2(at.x, 1.0 - at.y));
#if defined(GL_ARB_shading_language_420pack) && defined(MELTY_REGIONS)
    if (textureSize(regionMap, 0) == 13) {{
        vec4 info = texelFetch(regionMap, 0, 0);
        if (info.w == float(0x474C53)) {{
            if (any(lessThan(at, vec2(0))) || any(greaterThanEqual(at, vec2(1)))) local = vec4(0.);
            return regions(q + rect.xy, local, info);
        }}
    }}
#endif
    return local;
}}
vec4 behind(vec2 q, float blur) {{
    vec4 sum = behind(q);
    if (blur < 0.5) return sum;
    float total = 1.0;
    for (int i = 1; i <= {TAPS}; ++i) {{
        float t = float(i) / {TAPS}.0, turn = float(i) * 2.39996323, weight = exp(-2.0 * t);
        sum += weight * behind(q + sqrt(t) * blur * vec2(cos(turn), sin(turn)));
        total += weight;
    }}
    return sum / total;
}}
'''
BODIES = weakref.WeakValueDictionary()
LOOKS = weakref.WeakValueDictionary()
PROGRAMS = weakref.WeakValueDictionary()    # a shader layout -> Program, while a look or surface needs it
SERIAL = [0]


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value


def floats(name, value):
    """A value as written: a number, or two to four of them. TypeError names the value."""
    if number(value):
        return (float(value),)
    if isinstance(value, (tuple, list)) and 2 <= len(value) <= 4 and all(number(one) for one in value):
        return tuple(float(one) for one in value)
    raise TypeError(f'effect({name}=...) takes a number, or a tuple of two, three or four of them, not {value!r}')


def ruled(name, rule):
    """A rule of a value or of `reach`, as the binding asks it: it names `parent` or nothing."""
    from meltygui.core.styling import relative_style
    names = relative_style.named(rule)
    if names is not None and not set(names) <= {'parent'}:
        raise TypeError(f'effect({name}=...): a rule of a value takes parent, or nothing')
    return relative_style.kept(rule)


class Effect:
    """A fragment shader for the fills under a style: `body`, its `values` by name (floats, or
    a rule in an effect that was called), each as it was first `written` (which says its type),
    and its `reach` (None: inside the shape), with `far` the one it was written with."""
    __slots__ = ('body', 'values', 'written', 'reach', 'far', 'same', '__weakref__')

    def __init__(self, body, values, written, reach, far):
        self.body, self.values, self.written, self.reach, self.far = body, values, written, reach, far
        # What tells it from another effect: two that are the same are one program and one look.
        self.same = body, tuple(values.items()), tuple(written.items()), reach, far

    def __call__(self, **values):
        """The same effect with other values: a number or tuple of the shape it was written with,
        or a rule of the value around it (`parent`)."""
        given, reach = dict(self.values), self.reach
        for name, value in values.items():
            if name == 'reach':
                if self.reach is None:
                    raise TypeError('effect(reach=...): this effect was written without a reach, inside its shape')
                reach = ruled(name, value) if callable(value) else spread(value)
            elif name not in given:
                raise TypeError(f'this effect has no value {name!r}: it was written with {", ".join(given) or "none"}')
            elif callable(value):
                given[name] = ruled(name, value)
            else:
                given[name] = floats(name, value)
                if len(given[name]) != len(self.written[name]):
                    raise TypeError(f'effect({name}=...) was written with {len(self.written[name])} '
                                    f'number{"s" * (len(self.written[name]) != 1)}: {value!r} is another type')
        return Effect(self.body, given, self.written, reach, self.far)

    def __repr__(self):
        return f'effect({self.body.strip()[:40]!r}{"".join(f", {name}=..." for name in self.values)})'


def spread(value):
    if not number(value) or not 0.0 <= value < float('inf'):
        raise TypeError(f'effect(reach=...) takes pixels, not {value!r}')
    return float(value)


def effect(body, **values):
    """A fragment shader as a style: `body` is the body of `vec4 (vec2 p, vec4 color)`, and each
    keyword a value of that name it can read: a number (float) or a tuple of two to four (vec2,
    vec3, vec4). `reach=` draws it under the shape, that many pixels out. Used as
    `style(effect=...)`; called, it is the same effect with other values or rules."""
    if not isinstance(body, str):
        raise TypeError(f'effect takes the body of a fragment shader as a string, not {body!r}')
    if '\0' in body:
        raise TypeError('effect body contains a NUL character')
    written, reach = {}, None
    for name, value in values.items():
        if callable(value):
            raise TypeError(f'effect({name}=...) is written with a number or a tuple, which says its type: '
                            f'a rule is given by calling the effect, effect(...)({name}=rule)')
        if name == 'reach':
            reach = spread(value)
        elif name in NAMES or not name.isidentifier() or name.startswith('gl_'):
            raise TypeError(f'effect({name}=...): {name!r} is a name every body is given, or no name of a value')
        else:
            written[name] = floats(name, value)
    return Effect(body, dict(written), written, reach, reach)


def fragment(effects):
    """The fragment shader of the effects of one part, in their order: each body a function that
    is handed its values under the names they were written with (parameters, so a name is the
    body's own: `rgba.rgb` stays a swizzle), each a uniform of its own (`e0_blur`)."""
    given = GIVEN
    if any('behind' in one.body for one in effects):
        given = given.replace('#version 330 core', '#version 330 core\n#define MELTY_REGIONS', 1)
    source, uniforms, calls = [given], [], []
    for at, one in enumerate(effects):
        kinds = [(name, KINDS[len(one.written[name])]) for name in one.written]
        for name, kind in kinds:
            source.append(f'uniform {kind} e{at}_{name};\n')
            uniforms.append((f'e{at}_{name}', len(one.written[name])))
        source.append(f'vec4 effect{at}(vec2 p, vec4 color{"".join(f", {kind} {name}" for name, kind in kinds)}) {{{one.body}\n}}\n')
        calls.append(f'    c = effect{at}(p, c{"".join(f", e{at}_{name}" for name, _ in kinds)});\n')
    # `Color` is the fill, premultiplied, with the coverage of its smooth edge in its alpha.
    source.append('void main() {\n    size = rect.zw - rect.xy; mouse = pointer - rect.xy;\n    vec2 p = Pos - rect.xy;\n'
                  '    float cover = Color.a;\n    vec4 c = cover > 0.0 ? Color / cover : vec4(0.0);\n')
    source.extend(calls)
    source.append('    Out = c * cover;\n}\n')
    return ''.join(source), uniforms


class Program:
    """One source per layout. Each GL surface owns its link and the uniforms that survived it."""
    __slots__ = ('number', 'source', 'uniforms', '__weakref__')

    def __init__(self, effects):
        SERIAL[0] += 1
        self.number = SERIAL[0]
        self.source, self.uniforms = fragment(effects)


def program(effects):
    same = tuple((one.body, tuple((name, len(value)) for name, value in one.written.items())) for one in effects)
    found = PROGRAMS.get(same)
    if found is None:
        found = PROGRAMS[same] = Program(effects)
    return found


class Look:
    """The effects of one style, ready to be told to the binding. `parts`: (program, under,
    effects), the ones under the shape first (one for each effect with a reach), then the one
    inside it (the rest, in their order). `number` is this look's, for the binding. What moves
    without a body run depends on the active uniforms and on rules for values and reach.
    An empty list of effects clears the look."""
    __slots__ = ('effects', 'parts', 'number', 'ruled', 'reaches', 'fixed', '__weakref__')

    def __init__(self, effects):
        self.effects = effects
        under = [one for one in effects if one.reach is not None]
        inside = tuple(one for one in effects if one.reach is None)
        self.parts = [(program((one,)), True, (one,)) for one in under] + ([(program(inside), False, inside)] if inside else [])
        SERIAL[0] += 1
        self.number = SERIAL[0]
        self.ruled = any(callable(value) for one in effects for value in one.values.values())
        self.reaches = any(callable(one.reach) for one in effects)
        self.fixed = None
        if not self.reaches:
            self.fixed = self.told()

    def told(self):
        """As the binding takes it (DrawCapture.relook): (number, parts), each part (program,
        under, reach, values) and each value (floats, as told, as first written, rule or None).
        A reach that is a rule is asked here, with the reach it was written with as `parent`."""
        if not self.reaches and self.fixed is not None:
            return self.fixed
        parts = []
        for linked, under, effects in self.parts:
            reach = effects[0].reach if under else 0.0
            if callable(reach):
                from meltygui.core.styling import relative_style
                reach = spread(reach(*[effects[0].far for _ in relative_style.named(reach) or ()]))
            parts.append((linked.number, under, reach, tuple(
                (len(one.written[name]), one.written[name] if callable(value) else value, one.written[name],
                 value if callable(value) else None) for one in effects for name, value in one.values.items())))
        return self.number, tuple(parts)


def looked(value):
    """What `style(effect=...)` was given, as a Look: an effect, the body of one, or a list of
    them. The same effects are the same Look."""
    if value is None or value.__class__ is Look:
        return value
    effects = []
    for one in value if isinstance(value, (list, tuple)) else (value,):
        if one.__class__ is str:
            one = BODIES.get(one) or BODIES.setdefault(one, effect(one))
        if one.__class__ is not Effect:
            raise TypeError(f'style(effect=...) takes an effect, the body of one as a string, or a list of them, not {value!r}')
        effects.append(one)
    same = tuple(one.same for one in effects)
    try:
        found = LOOKS.get(same)
    except TypeError:                   # (a rule that has no hash: the effects are themselves)
        return Look(tuple(effects))
    if found is None:
        found = LOOKS[same] = Look(tuple(effects))
    return found
