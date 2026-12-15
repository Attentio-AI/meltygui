"""F9 size trial: one dial, three panes of the same unedited inspector.

    python examples/size_trial.py

plain: no style. stock: the closest edit the current build has, a size on the one call this file
makes. F9: `style(width=, height=)` around that same call, or naming the chip inside in a table.
The inspector (`draw_inspector`, `draw_chip`, `draw_note`) is "somebody else's": no pane edits it.

Levers: `Dial` (the edit: written back into this file as literals), `PANE` (the room each pane
gives the inspector), `look` (the style the F9 pane builds from the dial), `stock` (the sizes the
stock pane passes by hand).
"""
import os
import time

from meltygui import gui, imgui, os_window, save, style
from meltygui.rust import draw_button

PANE = (440.0, 300.0)           # the most room a variant gives the inspector: `Dial.room` narrows it
PANEL = (320.0, 200.0)          # the inspector's size, as its author fixed it: the stock pane has to repeat it
NOTE = 'The river turns north at the old railway bridge, then runs through the valley to the lake.'
READOUT = 130.0                 # room under each pane for what was asked and drawn
REQUESTS = ('offset', 'wrap', 'fill')
TARGETS = ('chip', 'inspector')
BACK, CARD, CHIP, EDGE = (0.07, 0.08, 0.10), (0.13, 0.17, 0.23), (0.20, 0.36, 0.52), (0.95, 0.60, 0.25)
TEXT, DIM, WARN = (0.92, 0.94, 0.96), (0.60, 0.64, 0.70), (0.95, 0.45, 0.35)


@save(to_code=True)
class Dial:
    width = 0           # pixels added to the span, across
    height = 0          # and down
    across = 'offset'   # 'offset', 'wrap' or 'fill': the request the offset starts from
    down = 'offset'
    target = 'chip'     # 'inspector': the call this file makes. 'chip': a view inside it, which no call here reaches
    follow = False      # with target 'inspector': the chip keeps its distance from it (parent + delta)
    parent = 320        # the inspector's width on its call: drag it while the style holds still
    room = 440          # the width of the pane around the inspector: the parent of a wrapping or filling one
    minimum = 24        # the chip's smallest height, in code
    dangerous = False   # a drag that meets `minimum` lowers it, and gives it back on the way up


# --- somebody else's inspector: never edited for a style ---------------------
@gui(width=120, height=36)
def draw_chip(input_value: str, width=0.0, height=0.0):
    """Fixed at 120 by 36; its content reserves 96 by 24 (the outlined box)."""
    pen = imgui.get_window_draw_list()
    pen.add_rect_filled(0, 0, width, height, CHIP, 6)
    pen.add_rect(0, 0, 96, 24, EDGE, 6)
    pen.add_text(8, 4, TEXT, input_value)
    imgui.dummy(96, 24)
    return False, input_value


@gui(height=None)
def draw_note(input_value: str, width=0.0):
    imgui.push_text_wrap_pos(width)
    imgui.text_unformatted(input_value)
    imgui.pop_text_wrap_pos()
    return False, input_value


@gui(width=PANEL[0], height=PANEL[1], tint=CARD)
def draw_inspector(input_value: dict):
    draw_chip(input_value['title'], left=40, top=20, min_height=input_value['minimum'])
    draw_note(input_value['note'], left=40, top=70)
    draw_button('Apply', left=40, width=None)
    return False, input_value


# --- the three variants ------------------------------------------------------
def request(mode, offset):
    """What `style(width=...)` is given for one axis of the dial."""
    return offset if mode == 'offset' else None if mode == 'wrap' else 1e8


def look(dial):
    """The F9 pane's style, as (blocks around the inspector's call, why there is none)."""
    width, height, across, down, target, follow = dial[:6]
    try:
        if target == 'chip':
            # The chip is called by the inspector: a row of a table names it from out here. Rows do not
            # layer (one winner per property), so a wrap or fill takes no offset after it this way.
            lost = [axis for axis, mode, offset in (('width', across, width), ('height', down, height))
                    if mode != 'offset' and offset]
            return ([style(inside={draw_chip: style(width=request(across, width), height=request(down, height))})],
                    f'an offset after wrap or fill on a view only a table reaches ({", ".join(lost)})' if lost else None)
        blocks = [style(width=request(across, 0), height=request(down, 0))]
        if across != 'offset' or down != 'offset':
            # A nested edit: the request, then the offset from the span that request gets.
            blocks.append(style(width=width, height=height))
        else:
            blocks = [style(width=width, height=height)]
        if follow:
            blocks.insert(0, style(inside={draw_chip: style(width=lambda parent, delta: parent + delta)}))
        return blocks, None
    except TypeError as error:
        return [], str(error)       # the reference build: style() has no width or height


def stock(dial):
    """The stock pane's sizes for the inspector's call, as (keywords, what it cannot say)."""
    width, height, across, down, target, follow = dial[:6]
    if target == 'chip':
        return {}, 'no call here reaches the chip'
    given, missing = {}, []
    if across == 'offset':
        given['width'] = dial[6] + width
    elif across == 'fill':
        given['width'] = dial[8] + width            # the room, worked out by hand
    else:
        given['width'] = None
        if width: missing.append('an offset on a wrapped width')
    if down == 'offset':
        given['height'] = PANEL[1] + height         # the author's 200, repeated here
    elif down == 'fill':
        given['height'] = PANE[1] + height
    else:
        given['height'] = None
        if height: missing.append('an offset on a wrapped height')
    if follow:
        missing.append('the chip following the inspector')
    return given, ', '.join(missing) or None


def found(cache, node, view):
    """The node of `view` under `node`, or None before it was declared."""
    body = view.__gui_definition__[0]
    pending = list(cache.capture_children.get(node, ()))
    while pending:
        child = pending.pop()
        if child in cache.records and cache.records[child][2] is body:
            return child
        pending.extend(cache.capture_children.get(child, ()))
    return None


def readout(cache, node, view, label):
    """One line: what the view asked, the span that gets, what the style made of it, what was drawn."""
    child = found(cache, node, view)
    if child is None:
        return None
    _, _, wide, tall = cache.graph.info(child)['rect']
    line = f'{label}  drawn {wide:g} x {tall:g}'
    seen = getattr(cache, 'spans', {}).get(child)
    limit = detail = None
    if seen:
        said = lambda value: 'wrap' if value is None else 'fill' if value >= 1e6 else f'{value:g}'
        pair = lambda read: ' x '.join('-' if axis is None else read(axis) for axis in seen)
        detail = (f'asked {pair(lambda axis: said(axis.asked))}, span {pair(lambda axis: said(axis.span))}, request '
                  + pair(lambda axis: said(axis.request) + (f'{axis.pad:+g}' if axis.pad else '')))
        limit = next((axis.limit or axis.skipped for axis in seen if axis is not None and (axis.limit or axis.skipped)), None)
        SPAN[label] = [None if axis is None else axis.span for axis in seen]      # (only the F9 pane has one)
    return line, detail, limit


SPAN = {}       # label -> the chip's or inspector's unstyled span in the F9 pane, as last resolved
# F9_TRACE=file: one line per run of a pane (it runs when the dial changes), for evidence of a drag:
# time, pane, the dial, then each view's drawn size and what the resolver saw. Off unless asked for.
TRACE = open(os.environ['F9_TRACE'], 'a', buffering=1) if os.environ.get('F9_TRACE') else None


@gui(height=PANE[1] + READOUT, tint=BACK)
def draw_pane(input_value: tuple, cache=None):
    """One variant: the inspector in its room, then what was asked and drawn."""
    name, dial = input_value
    data = {'title': 'Camera A', 'note': NOTE, 'minimum': dial[7]}
    blocks, missing = [], None
    sizes = {'width': dial[6]}
    if name == 'F9':
        blocks, missing = look(dial)
    elif name == 'stock':
        given, missing = stock(dial)
        sizes.update(given)
    for block in blocks:
        block.push()
    draw_inspector(data, left=0, top=0, **sizes)
    for block in reversed(blocks):
        block.pop()
    # (What was asked and drawn. It needs the widest pane: it is drawn past a narrowed one, and is cut there.)
    imgui.set_cursor_pos((8.0, PANE[1] + 4))
    imgui.text_colored(name, *TEXT)
    for view, label in ((draw_inspector, 'inspector'), (draw_chip, 'chip')):
        line = readout(cache, cache.current, view, label)
        if line is not None:
            imgui.set_cursor_pos_x(8.0)
            imgui.text_colored(line[0], *TEXT)
            if line[1]:
                imgui.set_cursor_pos_x(8.0)
                imgui.text_colored(line[1], *DIM)
            if line[2]:
                imgui.set_cursor_pos_x(8.0)
                imgui.text_colored(f'held by: {line[2]}', *WARN)
    if missing:
        imgui.set_cursor_pos_x(8.0)
        imgui.text_colored(f'cannot say: {missing}', *WARN)
    if TRACE is not None:
        lines = [readout(cache, cache.current, view, label) for view, label in ((draw_inspector, 'inspector'), (draw_chip, 'chip'))]
        TRACE.write(f'{time.perf_counter():.4f}\t{name}\t{dial}\t' + '\t'.join(' | '.join(str(part) for part in line)
                                                                              for line in lines if line) + '\n')
    return False, input_value


GESTURE = {}    # the minimum as the drag began, while a slider is held
PANES = {}      # pane -> the (name, dial) it was last passed


def choice(label, value, choices):
    for one in choices:
        if imgui.radio_button(f'{one}##{label}', value == one):
            value = one
        imgui.same_line()
    imgui.text_colored(label, *DIM)
    return value


@os_window(name='F9 size by available span', app_id='f9-size-trial', width=1400, height=640)
def app():
    imgui.push_item_width(420)
    _, Dial.width = imgui.slider_int('width: pixels added to the span', Dial.width, -200, 300)
    held = imgui.is_item_active()
    _, Dial.height = imgui.slider_int('height', Dial.height, -80, 200)
    held = held or imgui.is_item_active()
    _, Dial.parent = imgui.slider_int('parent: the inspector\'s own width, on its call', Dial.parent, 40, 480)
    _, Dial.room = imgui.slider_int('room: the width of the pane around it', Dial.room, 120, int(PANE[0]))
    imgui.pop_item_width()
    Dial.across = choice('across', Dial.across, REQUESTS)
    Dial.down = choice('down', Dial.down, REQUESTS)
    Dial.target = choice('target', Dial.target, TARGETS)
    _, Dial.follow = imgui.checkbox('chip follows the inspector (parent + delta)', Dial.follow)
    imgui.same_line()
    _, Dial.dangerous = imgui.checkbox('Dangerous: a drag past the chip\'s min_height edits it', Dial.dangerous)
    imgui.same_line()
    if imgui.button('Neutral'):
        Dial.width = Dial.height = 0
        Dial.across = Dial.down = 'offset'
        Dial.parent, Dial.room, Dial.minimum, Dial.follow = 320, int(PANE[0]), 24, False
    # Dangerous mode (docs/GUI_STYLING_TRIALS.md): the first limit of this drag is `min_height`, a number in
    # code. Past it the same drag lowers that number, only as far as the height asked for needs, and gives
    # it back on the way up. The span is what the resolver reported for the chip (`Seen.span`).
    if held and 'minimum' not in GESTURE:
        GESTURE['minimum'] = Dial.minimum
    if not held:
        GESTURE.clear()
    if Dial.dangerous and held and Dial.target == 'chip' and Dial.down == 'offset':
        span = (SPAN.get('chip') or [None, 36.0])[1] or 36.0
        Dial.minimum = int(max(0, min(GESTURE['minimum'], span + Dial.height)))
    imgui.text_colored(f'in code now:  Dial.width = {Dial.width}   Dial.height = {Dial.height}   '
                       f'Dial.minimum = {Dial.minimum}   Dial.parent = {Dial.parent}   Dial.room = {Dial.room}', *EDGE)
    dial = (Dial.width, Dial.height, Dial.across, Dial.down, Dial.target, Dial.follow, Dial.parent, Dial.minimum,
            Dial.room)
    top = imgui.get_cursor_pos_y() + 8.0
    for at, name in enumerate(('plain', 'stock', 'F9')):
        if PANES.get(name, (None, None))[1] != dial:
            PANES[name] = name, dial        # one object while the dial rests: a pane runs when it changes
        draw_pane(PANES[name], name=name, left=8.0 + at * (PANE[0] + 16.0), top=top, width=Dial.room)
