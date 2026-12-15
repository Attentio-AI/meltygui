"""Trial F15, live: one mix of five procedural materials drawn four ways (docs/GUI_STYLING_TRIALS.md).

    /home/lukas/Desktop/melty-wave1-results/F15/run.sh examples/field_blend.py

The cards: plain (no style), stock (the closest the current build says: `draw_texture` tiles, weight
as alpha), pictures (each material lit alone, the pictures mixed) and fields (the candidate: the
materials' fields mixed, then lit once). Drag `along` for a named sweep or a material's own slider.
Drag on any card to carry the lamp over it.

`Mix` is the state and this file keeps it: what a drag changed is written over the literals below
when the window closes. To try another sweep add a row to `PATHS`; the materials are in
meltygui/view/common/texture_fields.py.
"""
from meltygui import gui, imgui, os_window, save, style
from meltygui.rust import draw_texture
from meltygui.view.common.texture_fields import BASIS, mixed


@save(to_code=True)
class Mix:
    weights = (0.5, 0.5, 0.0, 0.0, 0.0)     # METAL, GLASS, SOURCE_CODE, DISK, MEMORY
    light = (72.0, 30.0, 140.0)             # the lamp: x, y on a card, and its height over it
    depth = 1.0                             # relief strength
    keep = False                            # a mix keeps the relief strength of its parts
    joined = False                          # one field across the cards, not one for each
    path = 0                                # the row of PATHS that `along` follows
    along = 0.5


# Levers: the sweeps `along` follows (stops in BASIS), the panel and card sizes, the colours.
PATHS = (('metal to glass', (0, 1)), ('code to memory', (2, 4)), ('metal, glass, disk, metal', (0, 1, 3, 0)))
WAYS = ('plain', 'stock', 'pictures', 'fields')
PANEL, GAP, ROUND = 300.0, 12.0, 12.0
FILL, TEXT, DIM = (0.22, 0.22, 0.24, 1.0), (0.96, 0.96, 0.97, 1.0), (0.80, 0.82, 0.86, 1.0)
LINES = ('The quick brown fox jumps over the lazy dog.', 'weights = parent + delta + (0, 0, 0.4, 0, 0)', '0123456789  il1I  O0o  rn m')
# The current build's closest tile for each material: (kind, arguments, tint), alpha times the weight.
STOCK = (('lines', dict(scale=3.0, size=1.0, color=(0.80, 0.82, 0.86, 0.55)), (0.40, 0.41, 0.44, 1.0)),
         ('noise', dict(scale=48.0, color=(1.0, 1.0, 1.0, 0.08)), (0.30, 0.66, 0.86, 0.45)),
         ('lines', dict(scale=9.0, size=3.0, color=(0.50, 0.72, 0.95, 0.85)), (0.02, 0.023, 0.03, 1.0)),
         ('rings', dict(scale=24.0, size=1.5, color=(0.80, 0.50, 0.18, 0.8)), (0.30, 0.29, 0.35, 1.0)),
         ('grid', dict(scale=5.0, size=1.0, color=(0.025, 0.06, 0.055, 1.0)), (0.06, 0.19, 0.15, 1.0)))


def look(blend):
    """The mix as a style that follows `Mix`: a moved value redraws the cards with no body run."""
    return style(effect=mixed(lambda: Mix.weights, light=lambda: Mix.light, depth=lambda: Mix.depth,
                              keep=lambda: float(Mix.keep), joined=lambda: float(Mix.joined), blend=blend))


LOOKS = {'pictures': look(1.0), 'fields': look(0.0)}


def stops(path, t):
    """The weights at `t` (0 to 1) of the way through the stops of `path`, straight from each to the next."""
    place = min(max(t, 0.0), 1.0 - 1e-9) * (len(path) - 1)
    at, part = int(place), place - int(place)
    weights = [0.0] * len(BASIS)
    weights[path[at]] += 1.0 - part
    weights[path[at + 1]] += part
    return tuple(round(weight, 3) for weight in weights)


@gui
def card(input_value: str, weights=(), width=0.0, height=0.0, event=None):
    """The mix drawn the way `input_value` names. `weights` is passed to the stock card only: the
    others read `Mix` through their look. A left drag carries the lamp."""
    if event.left_mouse_down() or event.left_mouse_drag():
        Mix.light = (round(float(event.x), 1), round(float(event.y), 1), Mix.light[2])
    draw_list = imgui.get_window_draw_list()
    if input_value in LOOKS:
        with LOOKS[input_value]:
            draw_list.add_rect_filled(0.0, 0.0, width, height, FILL, ROUND)
    else:
        draw_list.add_rect_filled(0.0, 0.0, width, height, FILL, ROUND)
    for at, weight in enumerate(weights):
        kind, arguments, tint = STOCK[at]
        if weight > 0.0:
            color, weight = arguments['color'], min(weight, 1.0)
            draw_texture(kind, name=f'tile {at}', left=0.0, top=0.0, width=width, height=height,
                         **{**arguments, 'color': (*color[:3], color[3] * weight)}, tint=(*tint[:3], tint[3] * weight))
    line = imgui.get_text_line_height()
    draw_list.add_text(14.0, 12.0, TEXT, input_value)
    for at, text in enumerate(LINES):
        draw_list.add_text(14.0, 16.0 + line * (at + 1.5), DIM, text)
    return False, input_value


@os_window(name='Field blend F15', app_id='meltygui-w1-f15-field-blend', width=1240, height=660)
def field_blend(width=None, height=None):
    imgui.push_item_width(150.0)
    weights, edited = list(Mix.weights), False
    for at, name in enumerate(BASIS):
        moved, weights[at] = imgui.slider_float(name, weights[at], 0.0, 1.0)
        edited = edited or moved
    if edited:
        Mix.weights = tuple(round(weight, 3) for weight in weights)
    picked, Mix.path = imgui.combo('path', Mix.path, [name for name, _ in PATHS])
    moved, along = imgui.slider_float('along', Mix.along, 0.0, 1.0)
    if picked or moved:
        Mix.along = round(along, 3)
        Mix.weights = stops(PATHS[Mix.path][1], Mix.along)
    if imgui.button('all five'):
        Mix.weights = (0.2,) * len(BASIS)
    imgui.same_line()
    if imgui.button('zero'):
        Mix.weights = (0.0,) * len(BASIS)
    moved, depth = imgui.slider_float('depth', Mix.depth, 0.0, 3.0)
    if moved:
        Mix.depth = round(depth, 3)
    _, Mix.keep = imgui.checkbox('keep relief', Mix.keep)
    _, Mix.joined = imgui.checkbox('joined field', Mix.joined)
    imgui.pop_item_width()
    wide, high = (width - PANEL - 3.0 * GAP) * 0.5, (height - 3.0 * GAP) * 0.5
    for at, way in enumerate(WAYS):
        card(way, name=way, left=PANEL + GAP + (at % 2) * (wide + GAP), top=GAP + (at // 2) * (high + GAP),
             width=wide, height=high, weights=Mix.weights if way == 'stock' else ())
