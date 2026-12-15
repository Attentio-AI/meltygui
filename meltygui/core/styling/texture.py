"""A7. Bind the rule once, keep its signed inputs and shade only at the end."""
from functools import lru_cache
from math import isfinite
from typing import NamedTuple

from meltygui.core.styling.effect import effect, looked

METAL, GLASS, SOURCE_CODE, DISK, MEMORY = 'metal', 'glass', 'source_code', 'disk', 'memory'
TEST_BASIS = (METAL, GLASS, SOURCE_CODE, DISK, MEMORY, 'lines', 'points')


class Palette(NamedTuple):
    names: tuple
    soft: bool = False
    reset: bool = False


class Layer(NamedTuple):
    palette: Palette | None
    entering: tuple | None
    rule: object


def layer(textures, texture):
    palette = textures
    if textures is not None:
        if not isinstance(textures, Palette):
            palette = Palette(tuple(textures))
        if len(set(palette.names)) != len(palette.names):
            raise ValueError('duplicate texture generator')
        for name in palette.names:
            if name not in TEST_BASIS:
                raise ValueError(f'missing texture generator {name!r}')
    if callable(texture):
        from meltygui.core.styling.relative_style import kept
        return Layer(palette, None, kept(texture))
    entering = None if texture is None else tuple(map(float, texture))
    if entering is not None:
        if palette and len(entering) != len(palette.names):
            raise ValueError(f'texture needs {len(palette.names)} coordinates')
        if not all(isfinite(x) for x in entering):
            raise ValueError('texture needs finite coordinates')
    return Layer(palette, entering, None)


def over(outer, inner):
    # Rebinding starts a fresh rule. The fill inherits by identity in TextureBinding.
    if inner is None:
        return outer
    if outer is None or inner.palette is not None:
        return inner
    return Layer(outer.palette, outer.entering if inner.entering is None else inner.entering,
                 outer.rule if inner.rule is None else inner.rule)


# Local pixels, fixed light from the upper left. Give each signal a linear RGB appearance.
CUES = {
    METAL: """
        float grain = fract(sin(dot(floor(p / vec2(18., 1.)), vec2(12.9898, 78.233)) + seed) * 43758.545);
        float band = exp(-pow(abs(uv.x + uv.y * .32 - .44) * 5., 2.));
        vec3 sampleColor = base * (.57 + .18 * grain) + vec3(.86, .92, 1.) * (.045 + .08 * grain + .38 * band);
    """,
    GLASS: """
        float rim = exp(-abs(shape(p) + 1.5) * 1.45);
        float glow = exp(-3. * length(uv - vec2(.18, .04)));
        vec3 sampleColor = base * .74 + vec3(.22, .64, .88) * (.065 + .23 * glow) + vec3(.7, .9, 1.) * .69 * rim;
    """,
    SOURCE_CODE: """
        float line = floor(p.y / 9.);
        float col = floor(p.x / 164.);
        float x = mod(p.x, 164.) - 5. - 7. * abs(mod(floor(line * .5) + col, 6.) - 3.);
        float n = fract(sin(line * 16.13 + col * 7.1 + seed) * 1931.45);
        float mark = (1. - smoothstep(1.1, 1.85, abs(mod(p.y, 9.) - 4.5)))
                     * step(0., x) * step(x, min(size.x * .8, 22. + 97. * n))
                     * step(2.6, mod(x, 15. + 9. * n));
        vec3 sampleColor = .78 * base + mix(vec3(.08,.26,.21), vec3(.33,.19,.09), step(.66, n)) * mark;
    """,
    DISK: """
        vec2 d = p - .5 * size;
        float track = length(d) / 5.;
        float ring = 1. - smoothstep(.07, .32, abs(fract(track) - .5));
        float sector = step(.83, fract(atan(d.y, d.x + .0001) * 2.4 + floor(track) * .618));
        vec3 sampleColor = .76 * base + vec3(.82, .59, .31) * (.015 + ring * (.105 + .24 * sector));
    """,
    MEMORY: """
        vec2 s = vec2(7., 5.);
        vec2 cell = floor(p / s);
        vec2 edges = abs(mod(p, s) - s * .5);
        float grid = step(edges.x, 2.1) * step(edges.y, 1.25) * step(1., mod(cell.x, 8.)) * step(1., mod(cell.y, 6.));
        float hot = step(.89, fract(sin(dot(cell, vec2(23.4, 31.7)) + seed) * 32185.4));
        vec3 sampleColor = .73 * base + vec3(.46, .62, 1.) * grid * (.085 + .37 * hot);
    """,
    'lines': 'vec3 sampleColor = base + .1 * step(3., mod(p.x, 4.));',
    'points': 'vec3 sampleColor = base + .1 * step(length(mod(p, 6.) - 3.), 1.5);',
}


@lru_cache(maxsize=48)
def generator(names, soft=False):
    """One shader per ordered palette and display mode. Uniforms are chunks of four."""
    body = ['vec2 uv = p / max(size, vec2(1.)); float seed = 42.;',
            'vec3 base = color.rgb; vec3 change = vec3(0.);']
    values = {}
    for start in range(0, len(names), 4):
        length = min(4, len(names)-start)
        values[f'w{start//4}'] = (0.,)*length if length > 1 else 0.
    for name in TEST_BASIS:
        if name in names:
            i = names.index(name)
            key = f'w{i//4}'
            w = key if values[key] == 0. else f'{key}[{i%4}]'
            body.append(f'if ({w} != 0.) {{ {CUES[name]} change += {w} * (sampleColor - base); }}')
    if soft:
        body.append("""
            vec3 room = max(mix(base, 1. - base, step(vec3(0.), change)), vec3(1e-6));
            change = sign(change) * room * (1. - exp(-abs(change) / room));
        """)
    body.append('return vec4(base + change, color.a);')
    return effect('\n'.join(body), **values)


class Material:
    """Use an ordinary look, with one rule shared by its leading uniforms."""
    def __init__(self, layer, look):
        names = layer.palette.names
        shader = generator(names, layer.palette.soft)
        self.look = looked([shader, *(look.effects if look else ())])
        self.parts = self.look.parts
        for program, _, _ in self.parts:
            if sum(n for _, n in program.uniforms) > 32:
                raise ValueError('texture and effect exceed 32 floats')
        self.reaches = self.look.reaches
        self.ruled = self.look.ruled or layer.rule is not None
        self.binding = tuple(TEST_BASIS.index(name) for name in names), layer.entering, layer.rule, layer.palette.reset

    def told(self):
        return (*self.look.told(), self.binding)


def material(layer, look):
    if layer is None:
        return look
    if layer.palette is None:
        raise ValueError('texture needs a textures binding')
    if layer.entering is not None and len(layer.entering) != len(layer.palette.names):
        raise ValueError(f'texture needs {len(layer.palette.names)} coordinates')
    return Material(layer, look) if layer.palette.names else look
