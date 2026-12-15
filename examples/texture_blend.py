"""The F14 fixture: five procedural textures blended by a weight vector, beside the fills as
written and the nearest stock look (docs/GUI_STYLING_TRIALS.md, "Texture rendering").

    .venv/bin/python examples/texture_blend.py

Run a copy in a folder of its own: `Mix` is kept in this file's source (`to_code`), so an edit
made in the window is written over the literals below when it closes.
What to try:
- Drag `Along` with a path picked: the weights follow it, and the third pane and the floating
  card change with no shader compiled. Drag back: the midpoint is the same picture both ways.
- Drag a weight past 1 or below 0: the sum is not limited.
- `Shared field`: the cards cut one pattern laid over the window instead of each carrying its own.
- Drag the floating card (left drag moves, right drag resizes) and scroll the list.
"""
import itertools

from meltygui import gui, imgui, os_window, save, style
from meltygui.core.styling.texture_blend import BASE, BASIS, NAMES, blend

# Levers: sizes in logical pixels, colours.
CARD_W, CARD_H, GAP, RADIUS = 90.0, 64.0, 8.0, 10.0
PANE_W, PANE_H = 300.0, 170.0
BAR = 124.0                                     # the controls above the cards
CARD = (0.2, 0.2, 0.2, 1.0)
NEUTRAL = (0.35, 0.35, 0.35, 1.0)
WARM, COOL = (0.85, 0.45, 0.20, 1.0), (0.15, 0.35, 0.75, 1.0)
TEXT, DIM = (1.0, 1.0, 1.0, 1.0), (0.85, 0.87, 0.9, 1.0)
SHORT = ('ME', 'GL', 'CO', 'DI', 'MM')
PATHS = ('Free', 'Metal to glass', 'Code to memory', 'Metal, glass, code, metal')
LOW, HIGH = -0.5, 1.5                           # how far a weight slider goes


@save(to_code=True)
class Mix:
    """What the window edits. `weights` is in the order of BASIS: METAL, GLASS, SOURCE_CODE, DISK, MEMORY."""
    weights = (0.5, 0.5, 0.0, 0.0, 0.0)
    path = 1
    along = 0.5
    field = False
    gradient = False
    scale = 1.0


def unit(at):
    return tuple(1.0 if i == at else 0.0 for i in range(len(BASIS)))


def mixed(*places):
    return tuple(1.0 / len(places) if i in places else 0.0 for i in range(len(BASIS)))


STOPS = {1: (unit(0), unit(1)), 2: (unit(2), unit(4)), 3: (unit(0), unit(1), unit(2), unit(0))}
CASES = ([(SHORT[at], unit(at)) for at in range(5)]
         + [(f'{SHORT[a]}+{SHORT[b]}', mixed(a, b)) for a, b in itertools.combinations(range(5), 2)]
         + [('ALL', mixed(0, 1, 2, 3, 4))])


def placed(stops, along):
    """The vector `along` (0 to 1) the straight legs through `stops`."""
    at = along * (len(stops) - 1)
    leg = min(int(at), len(stops) - 2)
    return tuple(round(a + (b - a) * (at - leg), 4) for a, b in zip(stops[leg], stops[leg + 1]))


# The looks, made once: a moving value is a rule, so no run of a body and no shader follows a drag.
MOVING = style(effect=blend(lambda: Mix.weights, scale=lambda: Mix.scale, field=lambda: float(Mix.field)))
ALONE = [style(effect=[BASE(rest=0.0), one(w=1.0, scale=lambda: Mix.scale, field=lambda: float(Mix.field))]) for one in BASIS]
FIXED = [style(effect=blend(weights, scale=lambda: Mix.scale, field=lambda: float(Mix.field))) for _, weights in CASES]


def stock(weights):
    """The nearest look without blending: the texture of the largest weight alone, or the fill as written."""
    at = max(range(len(weights)), key=lambda i: weights[i])
    return ALONE[at] if weights[at] > 0.0 else None


def fill(draw_list, x, y, width, height, look, label, note=''):
    if look is None:
        draw_list.add_rect_filled(x, y, x + width, y + height, CARD, RADIUS)
    else:
        with look:
            draw_list.add_rect_filled(x, y, x + width, y + height, CARD, RADIUS)
    draw_list.add_text(x + 10.0, y + 8.0, TEXT, label)
    if note:
        draw_list.add_text(x + 10.0, y + 8.0 + imgui.get_text_line_height() + 4.0, DIM, note)


@gui(tint=CARD)
def sample(input_value: str, width=0.0, height=0.0):
    """A card whose ground is its tint: the look around its call paints it."""
    draw_list = imgui.get_window_draw_list()
    draw_list.add_text(10.0, 8.0, TEXT, input_value)
    draw_list.add_text(10.0, 8.0 + imgui.get_text_line_height() + 4.0, DIM, f'{width:.0f} by {height:.0f}')
    return False, input_value


@gui(scroll=True, tint=(0.12, 0.12, 0.12, 1.0))
def rows(input_value: int, width=0.0, height=0.0):
    """A scrolling list of cards under the moving look."""
    for at in range(input_value):
        with MOVING:
            sample(f'Row {at + 1}', key=at, left=GAP, top=GAP + at * (CARD_H + GAP), width=width - 2.0 * GAP, height=CARD_H)
    return False, input_value


def controls():
    """The dial: a path and how far along it, or the five weights by hand."""
    imgui.set_cursor_pos((GAP, GAP))
    imgui.begin_group()
    for at, name in enumerate(PATHS):
        if imgui.radio_button(name, Mix.path == at):
            Mix.path = at
        imgui.same_line(0.0, 16.0)
    _, Mix.field = imgui.checkbox('Shared field', Mix.field)
    imgui.same_line(0.0, 16.0)
    _, Mix.gradient = imgui.checkbox('Gradient behind', Mix.gradient)
    imgui.push_item_width(420.0)
    moved, along = imgui.slider_float('Along', Mix.along, 0.0, 1.0)
    if moved:
        Mix.along = round(along, 4)                 # (the slider's float32 would be written as 0.7590000033378601)
    if Mix.path:
        Mix.weights = placed(STOPS[Mix.path], Mix.along)
    imgui.pop_item_width()
    imgui.same_line(0.0, 24.0)
    imgui.push_item_width(150.0)
    moved, scale = imgui.slider_float('Scale', Mix.scale, 0.5, 4.0)
    if moved:
        Mix.scale = round(scale, 3)
    weights = list(Mix.weights)
    for at, name in enumerate(NAMES):
        changed, weights[at] = imgui.slider_float(name, weights[at], LOW, HIGH)
        if changed:
            Mix.path, Mix.weights = 0, tuple(round(w, 4) for w in weights)
        if at < len(NAMES) - 1:
            imgui.same_line(0.0, 16.0)
    imgui.pop_item_width()
    imgui.text(f'Mix.weights = {Mix.weights}    total {sum(Mix.weights):.2f}, fill kept {1.0 - sum(Mix.weights):.2f}')
    imgui.end_group()


@os_window(name='Texture blend F14', width=1720, height=760)
def app(width=None, height=None):
    controls()
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, BAR, width, height, NEUTRAL)
    if Mix.gradient:
        steps = 32
        for at in range(steps):
            t = at / (steps - 1)
            draw_list.add_rect_filled(width * at / steps, BAR, width * (at + 1) / steps, height,
                                      tuple(a + (b - a) * t for a, b in zip(WARM, COOL)))
    # The dial's three panes: as written, the nearest stock look, the blend.
    top = BAR + GAP + 20.0
    for at, (label, look) in enumerate((('As written', None), ('Stock: largest weight alone', stock(Mix.weights)),
                                        ('F14 blend', MOVING))):
        fill(draw_list, GAP + at * (PANE_W + GAP), top, PANE_W, PANE_H, look, label, 'The quick brown fox 0123456789')
    with MOVING:
        sample('Drag me', name='floating', melty_window=True,
               initial={'left': 3.0 * (PANE_W + GAP) + 3.0 * GAP, 'top': top, 'width': 260.0, 'height': 150.0})
    rows(12, name='rows', left=3.0 * (PANE_W + GAP) + 300.0, top=top, width=320.0, height=PANE_H)
    # The strip: every case as written, stock and blended.
    top += PANE_H + 3.0 * GAP
    for column, (label, weights) in enumerate(CASES):
        x = GAP + column * (CARD_W + GAP)
        for row, look in enumerate((None, stock(weights), FIXED[column])):
            fill(draw_list, x, top + row * (CARD_H + GAP), CARD_W, CARD_H, look, label)
    for row, caption in enumerate(('As written', 'Stock', 'F14 blend')):
        draw_list.add_text(GAP + len(CASES) * (CARD_W + GAP) + GAP, top + row * (CARD_H + GAP) + 22.0, TEXT, caption)
