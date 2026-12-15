"""Trial F13, bounded texture coverage: one script, three builds, the same cases.

    melty-wave1-results/F13/run.sh candidate [strip|camera|palette|dashboard]
    melty-wave1-results/F13/run.sh styled ...        the closest edit on the unchanged tree
    melty-wave1-results/F13/run.sh plain ...         no style

candidate  `style(textures=PALETTE, texture=...)`: five coordinates, kept signed and whole between
           levels, views and layers; the shader alone bounds them.
styled     stock `style(effect=...)`: the same generators and the same bound, written in line in
           one effect, with four coefficients in a vec4 and a rule per level. It has no fifth
           coordinate, no `delta`, no layer, and starts over in every view.
plain      the cases with no style.

The dials are `Dial`, a `@save(to_code=True)` class: a slider writes the tuple in this file's
copy, and an edit of the tuple there moves the sliders.
"""
import contextlib
import importlib.util
import sys
from pathlib import Path

from meltygui import effect, gui, imgui, os_window, save, style
from meltygui.rust import draw_any

MODE = sys.argv[1] if len(sys.argv) > 1 else 'candidate'
CASE = sys.argv[2] if len(sys.argv) > 2 else 'strip'
# The trial's tree: the generators are read from it in every mode, so all three draw the same cues.
TREE = Path('/home/lukas/Desktop/meltygui-w1-f13')
if MODE == 'candidate':
    from meltygui.core.styling import texture
else:
    spec = importlib.util.spec_from_file_location('f13_texture', TREE / 'meltygui/core/styling/texture.py')
    texture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(texture)
if 'always' in sys.argv[3:]:
    texture.FIT[0] = 'always'       # the rejected rule: every nonzero vector at full strength
PALETTE = (texture.METAL, texture.GLASS, texture.SOURCE_CODE, texture.DISK, texture.MEMORY)
NAMES = tuple(one.name for one in PALETTE)

# Lever: the cells of the strip. (label, five coordinates), in rows.
STRIP = (
    ('pure endpoints', [(name, tuple(float(at == place) for at in range(5))) for place, name in enumerate(NAMES)]),
    ('one channel at 0.4', [(f'0.4 {name}', tuple(0.4 * (at == place) for at in range(5))) for place, name in enumerate(NAMES)]),
    ('two at once, overshoot, cancellation', [
        ('METAL .5 GLASS .5', (0.5, 0.5, 0, 0, 0)), ('CODE .5 MEMORY .5', (0, 0, 0.5, 0, 0.5)),
        ('(0.8, 0.2)', (0.8, 0.2, 0, 0, 0)), ('(1.6, 0.4)', (1.6, 0.4, 0, 0, 0)), ('METAL .5 GLASS -.3', (0.5, -0.3, 0, 0, 0))]),
    ('a total passing through one: CODE 0.6 + DISK', [
        ('+ 0.2 (0.8)', (0, 0, 0.6, 0.2, 0)), ('+ 0.4 (1.0)', (0, 0, 0.6, 0.4, 0)), ('+ 0.6 (1.2)', (0, 0, 0.6, 0.6, 0)),
        ('+ 0.8 (1.4)', (0, 0, 0.6, 0.8, 0)), ('five at 0.2', (0.2, 0.2, 0.2, 0.2, 0.2))]),
)
CELL = (176.0, 78.0)            # a cell of the strip
GAP = 10.0
FACE = (0.16, 0.18, 0.22)       # a fill, as written
DEEP = (0.11, 0.12, 0.15)       # the ground the cards lie on
TEXT = (0.90, 0.92, 0.95)
DIM = (0.62, 0.66, 0.72)
TAKEN = (0.0, 0.0, 0.4, 0.0, 0.0)   # what the block around the fourth level takes away
LOW, HIGH = -1.0, 2.0           # a dial's range: past zero and past one, where the bound takes over
CAMERA = {'Exposure': 0.5, 'Lens': {'Aperture': 2.8, 'Focus': {'Distance': 3.2, 'Auto': True}}, 'Name': 'Main'}


@save(to_code=True)
class Dial:
    add = (0.0, 0.0, 0.4, 0.0, 0.0)     # what each level adds to the vector of the level it lies on
    flip = False                        # bind the palette in the opposite order, coordinates with it
    reset = False                       # a scope with another basis starts at zero (texture.REBASE)


def inline():
    """The stock effect: the generators written in line, four coefficients in `w`."""
    blocks = ''.join(f'    {{ vec3 tx = base;{one.body}\n    mixed += amount[{at}] * fit * tx; }}\n' for at, one in enumerate(PALETTE[:4]))
    return effect(texture.COMMON + '''
    vec3 base = color.rgb;
    vec4 amount = max(w, 0.0);
    float total = amount.x + amount.y + amount.z + amount.w;
    float fit = 1.0 / max(total, 1.0);
    vec3 mixed = base * max(1.0 - total, 0.0);
''' + blocks + '    return vec4(mixed, color.a);', w=(0.0, 0.0, 0.0, 0.0))


STOCK = inline() if MODE == 'styled' else None


def basis():
    return PALETTE[::-1] if Dial.flip else PALETTE


def placed(vector):
    """Five coordinates in the order of METAL ... MEMORY, as the bound palette takes them."""
    return tuple(vector[::-1]) if Dial.flip else tuple(vector)


def under(vector=None, each=None):
    """A block whose levels hold `vector`, or add `each` to the vector of the level they lie on."""
    if MODE == 'candidate':
        if each is None:
            return style(textures=basis(), texture=placed(vector))
        step = placed(each)
        return style(textures=basis(), texture=lambda parent, delta: parent + delta + step)
    if MODE == 'styled':
        if each is None:
            return style(effect=STOCK(w=tuple(vector[:4])))
        step = tuple(each[:4])
        return style(effect=STOCK(w=lambda parent: parent + step))
    return contextlib.nullcontext()


def told(vector):
    """A vector as text: what was asked, what the bound draws of it, what it lost."""
    drawn, fill = texture.covered(vector)
    asked = '  '.join(f'{name} {amount:+.2f}' for name, amount in zip(NAMES, vector) if abs(amount) > 5e-4) or 'zero'
    shown = '  '.join(f'{name} {amount:.2f}' for name, amount in zip(NAMES, drawn) if amount > 5e-4) or 'nothing'
    total = sum(max(one, 0.0) for one in vector)
    lost = ([f'strength x{total:.2f}'] if total > 1.0 + 5e-4 else []) + [
        f'{name} {amount:+.2f}' for name, amount in zip(NAMES, vector) if amount < -5e-4]
    return asked, f'{shown}  fill {fill:.2f}', ', '.join(lost)


def dials(input_value):
    """The dials, in the root's body (what reads `Dial` runs with it): one per coordinate of
    `Dial.add`, and the two edits of the brief."""
    add = list(input_value.add)
    # (The buttons first: a slider drawn after them shows what they wrote, in the same run.)
    if imgui.button('+ 0.4 SOURCE_CODE'):
        add[2] = round(add[2] + 0.4, 3)
    imgui.same_line()
    if imgui.button('- 0.4 SOURCE_CODE'):
        add[2] = round(add[2] - 0.4, 3)
    imgui.same_line()
    if imgui.button('zero'):
        add = [0.0] * 5
    imgui.same_line()
    _, input_value.flip = imgui.checkbox('opposite palette order', input_value.flip)
    imgui.same_line()
    _, input_value.reset = imgui.checkbox('another basis starts at zero', input_value.reset)
    for at, name in enumerate(NAMES):
        imgui.set_next_item_width(300.0)
        changed, value = imgui.slider_float(f'{name} per level', add[at], LOW, HIGH)
        if changed:
            add[at] = round(value, 3)
    if tuple(add) != tuple(input_value.add):
        input_value.add = tuple(add)


@gui(listen=(), tint=DEEP, height=None)
def draw_strip(input_value: tuple, flip=False, width=0.0):
    """The shared strip: fixed vectors, one fill each, the same light and scale in every cell."""
    draw_list = imgui.get_window_draw_list()
    top = GAP
    for title, cells in input_value:
        draw_list.add_text(GAP, top, DIM, title)
        top += 20.0
        for at, (label, vector) in enumerate(cells):
            left = GAP + at * (CELL[0] + GAP)
            with under(vector):
                draw_list.add_rect_filled(left, top, left + CELL[0], top + CELL[1], FACE, 8.0)
            draw_list.add_text(left + 4.0, top + CELL[1] + 2.0, TEXT, label)
        top += CELL[1] + 26.0
    imgui.dummy(5 * (CELL[0] + GAP) + GAP, top)


@gui(listen=(), tint=DEEP, height=None)
def draw_levels(input_value: tuple, flip=False, width=0.0):
    """Four nested fills, each adding `input_value` to the one it lies on, and a block around the
    last that takes 0.4 SOURCE_CODE away again. The text is the vector each one holds."""
    draw_list = imgui.get_window_draw_list()
    wide, high = 420.0, 216.0
    with under(each=input_value):
        for at in range(3):
            inset = GAP + at * 22.0
            draw_list.add_rect_filled(inset, inset, wide - at * 22.0, high - at * 22.0, FACE, 8.0)
        with take():
            draw_list.add_rect_filled(GAP + 66.0, GAP + 66.0, wide - 66.0, high - 66.0, FACE, 8.0)
    held = stepped(input_value)
    for at, vector in enumerate(held):
        asked, shown, lost = told(vector)
        y = GAP + at * 52.0
        draw_list.add_text(wide + 16.0, y, TEXT, f'level {at + 1}{" = level 3 less 0.4 SOURCE_CODE" if at == 3 else ""}   holds  {asked}')
        draw_list.add_text(wide + 16.0, y + 16.0, DIM, f'draws  {shown}' if MODE != 'plain' else 'draws the fill')
        if lost and MODE != 'plain':
            draw_list.add_text(wide + 16.0, y + 32.0, (0.95, 0.62, 0.30), f'not drawn  {lost}')
    imgui.dummy(wide + 560.0, high + GAP)


def take():
    """A block further in whose level is its parent's vector less 0.4 SOURCE_CODE: a later layer,
    asked with the whole vector of the level it lies on."""
    if MODE == 'candidate':
        less = placed(TAKEN)
        return style(texture=lambda parent: parent - less)
    if MODE == 'styled':
        return style(effect=STOCK(w=lambda parent: parent - (0.0, 0.0, 0.4, 0.0)))
    return contextlib.nullcontext()


def stepped(each):
    """The vectors of the four levels of `draw_levels`, as the style asks for them."""
    if MODE == 'candidate':
        bound = texture.bound(basis())
        around = (texture.written(lambda parent, delta: parent + delta + placed(each)), bound)
        chain, state, found = texture.chain(bound, (around,)), texture.ZERO, []
        for _ in range(3):
            state = chain.step(state.number)
            found.append(state.mix)
        less = placed(TAKEN)
        last = texture.chain(bound, (around, (texture.written(lambda parent: parent - less), bound))).step(state.number)
        return [tuple(placed(one)) for one in (*found, last.mix)]
    # Stock: four coefficients (no MEMORY), compounding within this one view. The block of the
    # fourth fill is another effect to the binding, so its rule starts from the value as written.
    first = tuple(each[:4]) + (0.0,)
    return [tuple(one * (at + 1) for one in first) for at in range(3)] + [tuple(-one for one in TAKEN)]


@gui(height=None, tint=FACE)
def draw_card(input_value: str, depth=0):
    """A card that holds a card: each a view of its own with its own fill."""
    imgui.text(input_value)
    if depth:
        draw_card(f'card {4 - depth} lies on it', depth=depth - 1, name='inner')
    else:
        imgui.button('a button on the last card')


@gui(height=None, tint=DEEP)
def draw_pair(input_value: dict, reset=False):
    """Two sibling palettes in opposite orders with the same coordinates per generator, then one
    block that binds a narrower basis under a rule that compounds: DISK keeps the amount of the
    level it lies on by what it is (or starts at zero: `Dial.reset`), MEMORY has no place there."""
    draw_list = imgui.get_window_draw_list()
    vector = (0.15, 0.1, 0.3, 0.2, 0.25)
    for at, (label, palette, amounts) in enumerate((('METAL ... MEMORY', PALETTE, vector), ('MEMORY ... METAL', PALETTE[::-1], vector[::-1]))):
        left = GAP + at * (CELL[0] + GAP)
        if MODE == 'candidate':
            block = style(textures=palette, texture=amounts)
        else:
            block = under(vector)
        with block:
            draw_list.add_rect_filled(left, GAP, left + CELL[0], GAP + CELL[1], FACE, 8.0)
        draw_list.add_text(left + 4.0, GAP + CELL[1] + 2.0, TEXT, label)
    left = GAP + 2 * (CELL[0] + GAP)
    with under(each=(0.0, 0.0, 0.0, 0.5, 0.25)):
        draw_list.add_rect_filled(left, GAP, left + 2 * CELL[0], GAP + CELL[1], FACE, 8.0)
        if MODE == 'candidate':
            with style(textures=(texture.DISK, texture.METAL), texture=lambda parent, delta: parent + delta + (0.0, 0.3)):
                draw_list.add_rect_filled(left + 60.0, GAP + 14.0, left + 2 * CELL[0] - 14.0, GAP + CELL[1] - 14.0, FACE, 6.0)
    draw_list.add_text(left + 4.0, GAP + CELL[1] + 2.0, TEXT, 'DISK 0.5 MEMORY 0.25 per level, then a block that binds (DISK, METAL) and adds 0.3 METAL')
    imgui.dummy(4 * (CELL[0] + GAP) + GAP, CELL[1] + 30.0)


def counted():
    """Diagnostic, in all three modes: gui_module loses count of a child opened as
    `with imgui.begin_child(...)` (tests/gauntlet/readout.py: `counted_children`), and both screens
    here open theirs so. The exit goes through the host's shim for the life of this process."""
    from meltygui.core.rendering import gui_module as hosting
    begin = hosting.Imgui.begin_child

    class Opened:
        def __init__(self, shim, visible):
            self.shim, self.visible = shim, visible

        def __bool__(self):
            return bool(self.visible)

        def __enter__(self):
            return self.visible

        def __exit__(self, *error):
            self.shim.end_child()

        def __getattr__(self, name):
            return getattr(self.visible, name)

    hosting.Imgui.begin_child = lambda self, *args, **kwargs: Opened(self, begin(self, *args, **kwargs))


def hosted(name):
    """A gauntlet screen as an embedded app, drawn under the same rule as everything else."""
    from meltygui import gui_module
    counted()
    source = (TREE / f'tests/gauntlet/screens/{name}.py').read_text()
    path = Path(f'{name}_hosted.py')
    path.write_text(source + '\n\nimport glfw\nwhile True:\n    glfw.wait_events()\n    imgui.new_frame()\n    draw()\n')
    return gui_module(str(path.resolve()), background=False, live=False)


GUESTS = {'palette': '128_swatches_tiles', 'dashboard': '130_dashboard_tiles'}
GUEST = hosted(GUESTS[CASE]) if CASE in GUESTS else None


@os_window(name=f'F13 {MODE} {CASE}', app_id=f'meltygui-f13-{MODE}-{CASE}', width=1040, height=1010)
def app():
    dials(Dial)
    if MODE == 'candidate' and texture.REBASE[0] != ('reset' if Dial.reset else 'map'):
        texture.rebase('reset' if Dial.reset else 'map')     # (after the dials: the views below run with it)
    if CASE == 'strip':
        draw_strip(STRIP, flip=Dial.flip, name='strip')
        draw_levels(Dial.add, flip=Dial.flip, name='levels')
        draw_pair({}, reset=Dial.reset, name='pair')
    elif CASE == 'camera':
        # The transfer: the same rule and values around views this file does not draw.
        with under(each=Dial.add):
            draw_any(CAMERA, name='camera', height=None)
            draw_card('card 1, a view with a fill', depth=2, name='cards')
    else:
        with under(each=Dial.add):
            GUEST(name='guest', width=1000, height=680)

