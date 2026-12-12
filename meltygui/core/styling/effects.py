"""Effect values, GLSL bodies and the live uniform rows of a retained surface."""
import inspect
import math
import re
import time
from dataclasses import dataclass
from functools import lru_cache
from numbers import Real


def numeric(name, value):
    if isinstance(value, Real) and math.isfinite(value):
        return float(value)
    if isinstance(value, tuple) and 2 <= len(value) <= 4 and all(isinstance(v, Real) and math.isfinite(v) for v in value):
        return tuple(map(float, value))
    raise TypeError(f'{name} expects a number or a vector of two to four numbers, got {value!r}')


def width(value):
    return len(value) if isinstance(value, tuple) else 1


@dataclass(frozen=True, init=False)
class effect:
    """A fragment body with typed initial values. Calling it overrides individual values."""
    body: str
    fields: tuple

    def __init__(self, body, **values):
        if not isinstance(body, str) or '\0' in body:
            raise TypeError('effect requires a GLSL body')
        fields = []
        for name, value in values.items():
            if not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', name):
                raise TypeError(f'invalid GLSL parameter {name!r}')
            value = numeric(name, value)
            if name == 'reach' and (isinstance(value, tuple) or value < 0):
                raise TypeError('reach expects a nonnegative number')
            fields.append((name, value, value, False))
        object.__setattr__(self, 'body', body)
        object.__setattr__(self, 'fields', tuple(fields))

    def __call__(self, **changes):
        fields = []
        for name, initial, given, parent in self.fields:
            if name in changes:
                given = changes.pop(name)
                parent = False
                if callable(given):
                    parent = bool(inspect.signature(given).parameters)
                else:
                    given = numeric(name, given)
                    if width(given) != width(initial) or name == 'reach' and given < 0:
                        raise TypeError(f'{name} must match its initial value {initial!r}')
            fields.append((name, initial, given, parent))
        if changes:
            raise TypeError(f'undeclared effect value {next(iter(changes))}')
        result = object.__new__(effect)
        object.__setattr__(result, 'body', self.body)
        object.__setattr__(result, 'fields', tuple(fields))
        return result


def collection(value):
    if value is None:
        return None
    values = value if isinstance(value, (tuple, list)) else (value,)
    result = []
    for item in values:
        if isinstance(item, str):
            item = effect(item)
        if not isinstance(item, effect):
            raise TypeError(f'invalid effect {item!r}')
        result.append(item)
    return tuple(result)


GLSL = """#version 330 core
in vec2 UV;
in vec4 Color;
out vec4 Out;
uniform vec2 viewport, size, mouse;
uniform vec4 corners;
uniform float time;
uniform sampler2D backdrop;
float shape(vec2 q) {
    vec2 d = q - size * 0.5;
    float r = d.y < 0.0 ? (d.x < 0.0 ? corners.x : corners.y) : (d.x < 0.0 ? corners.w : corners.z);
    r = clamp(r, 0.0, max(min(size.x,size.y)*0.5-1.0, 0.0));
    d = abs(d) - size * 0.5 + r;
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - r;
}
vec2 normal(vec2 q) {
    vec2 e = vec2(0.5, 0.0);
    vec2 n = vec2(shape(q+e.xy)-shape(q-e.xy), shape(q+e.yx)-shape(q-e.yx));
    return n / max(length(n), 1e-6);
}
vec4 behind(vec2 q, float blur) {
    vec2 at = gl_FragCoord.xy + (q-UV) * vec2(1.0,-1.0);
    return textureLod(backdrop, at/viewport, log2(max(blur,1.0)));
}
vec4 behind(vec2 q) { return behind(q, 0.0); }
"""


@lru_cache(256)
def shader(layout):
    definitions, steps = [], []
    index = 0
    for number, (body, fields) in enumerate(layout):
        params, args = [], []
        for name, lanes in fields:
            params.append(f', {("float", "vec2", "vec3", "vec4")[lanes-1]} {name}')
            args.append(f', values[{index}].{"xyzw"[:lanes]}')
            index += 1
        definitions.append(f'vec4 part{number}(vec2 p, vec4 color{"".join(params)}) {{\n{body}\n}}\n')
        steps.append(f'c = part{number}(UV, c{"".join(args)});')
    return (GLSL + f'uniform vec4 values[{max(index, 1)}];\n' + ''.join(definitions)
            + 'void main(){vec4 c=vec4(Color.rgb/max(Color.a,1e-6),1.0);\n'
            + '\n'.join(steps) + '\nOut=c*Color.a;}\n')


class Fill:
    def __init__(self, owner, looks, under, rect, parent, token, clock, pointer, level):
        self.owner, self.looks, self.under, self.rect = owner, looks, under, rect
        self.parent, self.token = parent, token
        self.answers = {}
        self.last = None
        self.reach = None
        self.clock, self.pointer, self.level = clock, pointer, level
        self.dynamic = self.clock or self.pointer or any(callable(v) for item in looks for _, _, v, _ in item.fields)
        self.update()

    def update(self):
        uniforms = []
        reach = -1.0
        for item in self.looks:
            for name, initial, given, takes_parent in item.fields:
                key = item.body, name
                if takes_parent:
                    outer = self.parent.get(key)
                    value = given(parent=outer.answers[key] if outer else initial)
                elif callable(given):
                    value = given()
                else:
                    value = given
                if callable(given):
                    value = numeric(name, value)
                    if width(value) != width(initial):
                        raise TypeError(f'effect rule for {name} changed its type')
                self.answers[key] = value
                if name == 'reach':
                    reach = max(value, 0.0)
                else:
                    vector = value if isinstance(value, tuple) else (value,)
                    uniforms.append(vector + (0.0,) * (4 - len(vector)))
        changed_size = self.reach is not None and self.reach != reach
        self.reach = reach
        clock = time.monotonic() - self.owner.start if self.clock else 0.0
        mouse = (0.0, 0.0)
        if self.pointer:
            x, y = self.owner.surface.imgui.get_io().mouse_pos
            left, top = self.owner.surface._position(self.under)
            mouse = (x - left - self.owner.surface.origin[0] - self.rect[0],
                     y - top - self.owner.surface.origin[1] - self.rect[1])
        sample = uniforms, clock, mouse
        changed = sample != self.last
        if changed:
            self.owner.surface.gpu.effect_values(self.token, *sample)
            self.last = sample
        return changed, changed_size


class Effects:
    def __init__(self, surface):
        self.surface = surface
        self.start = time.monotonic()
        self.programs = {}
        self.fills = {}
        self.moving = {}
        self.parents = {}
        self.grounds = {}
        self.previous = {}

    def begin(self, node):
        if node in self.previous:
            self.release(node)
        if node in self.fills:
            self.previous[node] = self.fills.pop(node), self.moving.pop(node, []), self.grounds.pop(node, [])
            self.surface.gpu.effect_ground(node, [])
        self.parents.pop(node, None)

    def release(self, node):
        for row in self.previous.pop(node)[0]:
            self.surface.gpu.forget_effect(row.token)

    def abort(self, node):
        previous = self.previous.pop(node, None)
        self.drop(node)
        if previous:
            fills, moving, ground = previous
            self.fills[node] = fills
            if moving:
                self.moving[node] = moving
            if ground:
                self.grounds[node] = ground
                self.surface.gpu.effect_ground(node, ground)

    def drop(self, node):
        if node in self.previous:
            self.release(node)
        for row in self.fills.pop(node, ()):
            self.surface.gpu.forget_effect(row.token)
        self.moving.pop(node, None)
        self.parents.pop(node, None)
        if self.grounds.pop(node, None):
            self.surface.gpu.effect_ground(node, [])

    def make(self, node, looks, index, parent_index, rect, corners, ground=False):
        parents = self.parents.setdefault(node, {})
        above = parents.get(parent_index, {})
        here = above.copy()
        parents[index] = here
        groups, inside = [], []
        for item in looks:
            if any(name == 'reach' for name, *_ in item.fields):
                groups.append((item,))
            else:
                inside.append(item)
        if inside:
            groups.append(tuple(inside))
        result = []
        for group in groups:
            layout = tuple((item.body, tuple((n, width(v)) for n, v, _, _ in item.fields if n != 'reach'))
                           for item in group)
            if layout not in self.programs:
                try:
                    self.programs[layout] = self.surface.gpu.effect_program(shader(layout))
                except RuntimeError as error:
                    print(f'GLSL effect: {error}')
                    self.programs[layout] = None
            program = self.programs[layout]
            if program is None:
                continue
            program, clock, pointer = program
            token = self.surface.gpu.effect_row(program, rect[2:], corners)
            try:
                row = Fill(self, group, node, rect, above, token, clock, pointer, 0 if ground else index)
            except BaseException:
                self.surface.gpu.forget_effect(token)
                raise
            self.fills.setdefault(node, []).append(row)
            here.update(dict.fromkeys(row.answers, row))
            if row.dynamic:
                self.moving.setdefault(node, []).append(row)
                if row.clock and self.surface.request_frame:
                    self.surface.request_frame()
            result.append((token, row.reach))
        return result

    def layout(self, node, scope):
        for row in self.fills.get(node, ()):
            rect = scope.effect_rect(row.level)
            if rect and rect != row.rect:
                row.rect = rect
                self.surface.gpu.effect_size(row.token, rect[2:])

    def tick(self):
        for node in tuple(self.previous):
            self.release(node)
        for node, rows in self.moving.items():
            for row in rows:
                changed, resized = row.update()
                if resized:
                    self.surface.graph.invalidate_node(node)
                if changed:
                    self.surface.graph.request_composition(node)
                    if self.surface.request_frame:
                        self.surface.request_frame()
