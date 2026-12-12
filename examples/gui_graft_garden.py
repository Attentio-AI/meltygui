"""A fern leaf made of fern leaf controls. Run with Astra's MeltyGUI and binding on PYTHONPATH.

growth() builds the recursive style table. compound_fern() draws one midrib and
declares fern_leaf() for each pinna. The selected row gives each child its own
inside table. Click a leaflet to switch the style at that point in the tree.
"""
from dataclasses import dataclass, replace
from functools import cached_property, lru_cache
from math import ceil, floor, pi, sin
from random import Random

from meltygui import effect, gui, imgui, os_window, save, style
from meltygui.rust import draw_button, draw_dropdown


@dataclass(frozen=True)
class Recipe:
    fern: tuple = ('Fern', 'Fern')
    coral: tuple = ('Coral', 'Fern')
    levels: int = 3
    seed: int = 17


@save
class Garden:
    recipe = Recipe()
    grafts = frozenset()


@dataclass(frozen=True)
class Leaf:
    base: complex
    axis: complex
    wing: complex
    seed: int
    identity: tuple = ()

    @cached_property
    def frame(self):
        corners = (self.base - self.wing, self.base + self.wing,
                   self.base + self.axis - self.wing, self.base + self.axis + self.wing)
        left = floor(min(p.real for p in corners)) - 1
        top = floor(min(p.imag for p in corners)) - 1
        return (left, top, ceil(max(p.real for p in corners)) + 1 - left,
                ceil(max(p.imag for p in corners)) + 1 - top)

    def world(self, along, across=0.0):
        bow = 0.18 * sin(self.seed) * sin(pi * along)
        return self.base + along * self.axis + (across + (1.0 - abs(across)) * bow) * self.wing

    def point(self, along, across=0.0):
        p = self.world(along, across)
        return p.real - self.frame[0], p.imag - self.frame[1]

    def child(self, key, base, axis, wing, rng):
        return Leaf(base, axis, wing, rng.getrandbits(32), self.identity + (key,))

    @cached_property
    def pinnae(self):
        rng = Random(self.seed)
        children = []
        pairs = max(2, min(7, int(abs(self.axis) / 60)))
        step = 0.76 / pairs
        for row in range(pairs):
            along = 0.065 + row * step
            spread = (0.22 + 0.75 * sin(pi * (along + 0.12))) * (1.0 - 0.35 * along)
            for side in (-1, 1):
                rise = step * rng.uniform(0.75, 0.95) + 0.04
                base = self.world(along)
                axis = self.world(along + rise, side * spread * rng.uniform(0.90, 1.03)) - base
                wing = self.axis * (0.46 * step * side)
                key = row * 2 + int(side > 0)
                children.append(('bud', self.child(key, base, axis, wing, rng)))
        base = self.world(0.80)
        children.append(('stem', self.child(-1, base, self.world(1.0) - base, self.wing * 0.24, rng)))
        return tuple(children)

    @cached_property
    def forks(self):
        rng = Random(self.seed)
        children = []
        for key, side in enumerate((-1, 1)):
            along = 0.28 + key * 0.17
            axis = self.axis * rng.uniform(0.37, 0.47) + self.wing * side * 0.66
            wing = self.wing * 0.24 - self.axis * side * 0.08
            children.append(('bud', self.child(key, self.world(along), axis, wing, rng)))
        children.append(('stem', self.child(-1, self.world(0.59),
                                            self.axis * 0.41, self.wing * 0.31, rng)))
        return tuple(children)


@lru_cache(maxsize=8)
def specimen_shape(width, height, seed):
    rng = Random(seed)
    length = max(3.0, min(height * 0.83, width * 1.10))
    spread = min(width * 0.43, length * 0.49)
    lean = rng.uniform(-0.18, 0.18) * spread
    base = complex((width - lean) * 0.50, (height + length) * 0.50)
    return Leaf(base, complex(lean, -length), complex(spread, 0), seed)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


JADE = (0.26, 0.68, 0.47)
MOSS = (0.12, 0.39, 0.31)
POLLEN = (0.83, 0.93, 0.55)
CORAL = (0.96, 0.50, 0.33)
PEARL = (1.0, 0.85, 0.65)


def blade(shape, draw, hot):
    base, tip = shape.point(0), shape.point(1)
    light = 0.83 if hot else 0.12 + (shape.seed % 71) * 0.008
    for side, color in ((-1, mix(MOSS, JADE, light)), (1, mix(JADE, POLLEN, light))):
        edge = [shape.point(t, side * sin(pi * t) ** 0.9) for t in (0.16, 0.34, 0.54, 0.76, 0.90)]
        points = [base, *edge, tip]
        if side * (shape.axis.conjugate() * shape.wing).imag > 0:
            points.reverse()
        for point in points:
            draw.path_line_to(*point)
        draw.path_fill_convex(color)
    if abs(shape.wing) > 2:
        draw.add_line(*base, *tip, mix(JADE, POLLEN, 0.62), 0.8)


def polyp(shape, draw, hot):
    color = PEARL if hot else CORAL
    radius = max(0.7, min(3.0, abs(shape.wing) * 0.42))
    for side in (-1, 1):
        previous = shape.point(0)
        for t in (0.24, 0.49, 0.72, 0.93):
            point = shape.point(t, side * (0.70 * t * t))
            draw.add_line(*previous, *point, color, max(0.8, radius * (1.9 - t)))
            previous = point
        draw.add_circle_filled(*previous, radius * 1.55, (*CORAL, 0.19), 10)
        draw.add_circle_filled(*previous, radius, PEARL, 10)


def graft(shape, event, on_graft):
    if on_graft is not None and event.left_mouse_clicked():
        on_graft(shape.identity)
    return event.is_hovered()


@gui
def fern_leaf(input_value: Leaf, grafts=(), on_graft=None, event=None):
    """A terminal leaf and the call used for every child, whatever style draws it."""
    blade(input_value, imgui.get_window_draw_list(), graft(input_value, event, on_graft))


@gui
def coral_tip(input_value: Leaf, grafts=(), on_graft=None, event=None):
    polyp(input_value, imgui.get_window_draw_list(), graft(input_value, event, on_graft))


def plant(shape, role, parent_origin, grafts, on_graft):
    left, top, width, height = shape.frame
    name = 'grafted ' + role if shape.identity in grafts else role
    fern_leaf(shape, name=name, key=shape.identity, grafts=grafts, on_graft=on_graft,
              left=left - parent_origin[0], top=top - parent_origin[1], width=width, height=height)


@gui
def compound_fern(input_value: Leaf, grafts=(), on_graft=None, event=None):
    shape = input_value
    draw = imgui.get_window_draw_list()
    hot = graft(shape, event, on_graft)
    if abs(shape.wing) < 5 or abs(shape.axis) < 14:
        return blade(shape, draw, hot)
    color = POLLEN if hot else mix(JADE, POLLEN, 0.38)
    previous = shape.point(0)
    for t in (0.16, 0.32, 0.48, 0.64, 0.80):
        point = shape.point(t)
        draw.add_line(*previous, *point, color, max(0.8, abs(shape.axis) * 0.009 * (1.0 - 0.70 * t)))
        previous = point
    for role, child in shape.pinnae:
        plant(child, role, shape.frame, grafts, on_graft)


@gui
def sea_fan(input_value: Leaf, grafts=(), on_graft=None, event=None):
    shape = input_value
    draw = imgui.get_window_draw_list()
    hot = graft(shape, event, on_graft)
    if abs(shape.wing) < 4 or abs(shape.axis) < 10:
        return polyp(shape, draw, hot)
    color = PEARL if hot else CORAL
    width = max(1.2, min(abs(shape.wing) * 0.11, abs(shape.axis) * 0.03))
    previous = shape.point(0)
    for t in (0.15, 0.28, 0.45, 0.59):
        point = shape.point(t)
        draw.add_line(*previous, *point, color, width * (1 - t))
        draw.add_circle_filled(*point, width * (1 - t) * 0.5, color, 10)
        previous = point
    for role, child in shape.forks:
        plant(child, role, shape.frame, grafts, on_graft)


def other(kind):
    return 'Coral' if kind == 'Fern' else 'Fern'


@lru_cache(maxsize=256)
def growth(kind, levels, fern_children, coral_children):
    if levels == 0:
        return style(view=fern_leaf if kind == 'Fern' else coral_tip, inside={})
    stem, bud = fern_children if kind == 'Fern' else coral_children
    routes = {'stem': stem, 'bud': bud, 'grafted stem': other(stem), 'grafted bud': other(bud)}
    return style(view=compound_fern if kind == 'Fern' else sea_fan, inside={
        name: growth(child, levels - 1, fern_children, coral_children) for name, child in routes.items()
    })


PAPER = style(effect=effect("""
    vec2 uv = p / size;
    float pool = exp(-3.8 * dot(uv - vec2(0.5, 0.60), uv - vec2(0.5, 0.60)));
    float grain = fract(52.9829189 * fract(dot(floor(p), vec2(0.06711056, 0.00583715))));
    vec3 ink = mix(vec3(0.003, 0.008, 0.012), vec3(0.013, 0.047, 0.043), pool);
    return vec4(ink * (0.91 + 0.18 * grain), 1.0);
"""))
KINDS = ('Fern', 'Coral')


@gui
def specimen(input_value: Leaf, recipe=Recipe(), grafts=(), on_graft=None, width=0.0, height=0.0):
    draw = imgui.get_window_draw_list()
    with PAPER:
        draw.add_rect_filled(0, 0, width, height, (0.16, 0.24, 0.23, 1.0))
    with style(inside={'root': growth('Fern', recipe.levels, recipe.fern, recipe.coral),
                       'grafted root': growth('Coral', recipe.levels, recipe.fern, recipe.coral)}):
        plant(input_value, 'root', (0, 0), grafts, on_graft)


@gui(listen=())
def legend(input_value: Recipe, width=0.0):
    draw = imgui.get_window_draw_list()
    ink = (0.90, 0.93, 0.90, 1.0)
    muted = (0.62, 0.72, 0.67, 1.0)
    with style(font=25, weight=600):
        draw.add_text(16, 15, ink, 'Child styles')
    draw.add_text(76, 66, muted, 'Stem')
    draw.add_text(164, 66, muted, 'Bud')
    draw.add_text(16, 101, ink, 'Fern')
    draw.add_text(16, 145, ink, 'Coral')
    draw.add_text(16, 190, muted, 'Choose each child’s style')
    draw.add_line(16, 228, width - 16, 228, (0.21, 0.27, 0.26, 1.0), 1.0)
    draw.add_text(16, 256, ink, f'Levels   {input_value.levels}')
    draw.add_text(16, 308, ink, f'Seed   {input_value.seed}')
    draw.add_text(16, 370, muted, 'Click a leaflet to graft\nits subtree.')


def controls(recipe):
    updated = recipe
    for i, parent in enumerate(('fern', 'coral')):
        children = getattr(recipe, parent)
        for j, kind in enumerate(children):
            picked, value = draw_dropdown(kind, choices=KINDS, key=(parent, j),
                                          left=72 + 88 * j, top=95 + 44 * i, width=82, height=32)
            if picked:
                pair = list(children)
                pair[j] = value
                updated = replace(updated, **{parent: tuple(pair)})
    down, _ = draw_button('-', name='less', left=135, top=250, width=34, height=32)
    up, _ = draw_button('+', name='more', left=179, top=250, width=34, height=32)
    if down or up:
        updated = replace(updated, levels=max(0, min(5, recipe.levels + int(up) - int(down))))
    reseed, _ = draw_button('New seed', name='new', left=119, top=302, width=94, height=32)
    if reseed:
        updated = replace(updated, seed=recipe.seed + 1)
    return updated


def toggle(identity):
    Garden.grafts = frozenset(Garden.grafts) ^ {identity}


@os_window(name='Graft garden', app_id='astra-graft-garden', width=1000, height=628,
           min_width=475, min_height=452, use_cache=False)
def garden(width=0.0, height=0.0):
    sidebar = 256.0
    legend(Garden.recipe, name='legend', left=0, top=0, width=sidebar, height=height)
    recipe = controls(Garden.recipe)
    if recipe != Garden.recipe:
        Garden.recipe = recipe
    wide = max(1.0, width - sidebar)
    specimen(specimen_shape(wide, height, recipe.seed), recipe=recipe, grafts=Garden.grafts, on_graft=toggle,
             name='plant', left=sidebar, top=0, width=wide, height=height)
