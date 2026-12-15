"""Structure at the parent (styling trial F10): hide a row, fold others, touch no view.

    cp examples/style_structure_trial.py /tmp/f10/ && .venv/bin/python /tmp/f10/style_structure_trial.py

Three panes over the same data: as written, the closest edit the stock build has (an `inside`
row that swaps a hidden editor for nothing), and the candidate, `style(hide=..., branches=...)`.
Each pane draws two Camera inspectors with the same labels, four named sibling calls in the flow
and the same four placed by hand. The views know nothing of any of it.

The levers on the right are `Structure`, a `@save(to_code=True)` class: what is typed or dragged
there is the description in force, and on close it is written into this file where it stands.
- `hide`, `branches`: names, typed. A name that is no child of a parent says nothing there.
- `sweep`: drag it. That many names of `ORDER` are hidden in every parent, rows and calls alike.
- `numbers`: every number of every parent is one branch, by type: a row added later joins.
- `second`: the second inspector is under the description too (off: only the first).

On the stock build this file runs with the third pane as written: it has no `hide`.
Run it from a copy in a folder of its own: `Shot.pkl` and the edits to `Structure` land beside it.
"""
from meltygui import gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_float

CANDIDATE = 'hide' in (style.__init__.__kwdefaults__ or {})     # the build has style(hide=, branches=)
ORDER = ('Scene', 'Tracking', 'Aperture', 'Distance', 'Exposure', 'Gain')      # what `sweep` hides, in this order
HEAD, PAD, LEVERS = 26.0, 10.0, 330.0       # a pane's title, the room between panes, the width of the levers
INK, DIM = (0.92, 0.94, 0.96), (0.62, 0.66, 0.72)
NONE = style()                              # as written
MADE = {}                                   # pane -> (what its description was written as, its style): one style while it stands


def camera():
    return {'Scene': 'Blue hour', 'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
            'Grade': {'Exposure': 0.65}}


@save
class Shot:
    """The data every pane shows: two inspectors with the same labels, and the values of the named calls."""
    first = camera()
    second = camera()
    knobs = {'Exposure': 0.65, 'Aperture': 2.8, 'Focus': 4.25, 'Gain': 1.0}


@save(to_code=True)
class Structure:
    """The description the candidate pane is under. Edit it here or in the running app."""
    hide = ['Exposure', '']
    branches = {'Lens': ['Aperture', 'Focus', '']}
    sweep = 0
    numbers = False
    second = False


@gui(listen=())
def label(input_value: str, dim=False, width=0.0, height=0.0):
    imgui.get_window_draw_list().add_text(2.0, (height - imgui.get_text_line_height()) * 0.5, DIM if dim else INK, input_value)


@gui(listen=(), height=0.0)
def nothing(input_value: object = None):
    """What the stock build can put in place of a hidden editor: a view that draws nothing."""
    return False, input_value


@gui(height=None)
def knob(input_value: float, label='', width=0.0, height=0.0):
    """A label and its number: one named call of the panels below."""
    line = imgui.get_text_line_height() + 8.0
    imgui.get_window_draw_list().add_text(2.0, 4.0, INK, label)
    imgui.dummy(0.0, line)
    return draw_float(input_value, name='value', left=96.0, top=2.0, width=max(width - 96.0, 1.0), height=line - 4.0)


@gui
def knobs(input_value: dict, hand=False, width=0.0, height=0.0):
    """Four named sibling calls, as an app writes them: in the flow, or each placed by hand."""
    changed = False
    for at, name in enumerate(input_value):
        where = {'left': 0.0, 'top': at * 34.0 + 24.0, 'width': width} if hand else {}
        edited, input_value[name] = knob(input_value[name], name=name, label=name, **where)
        changed = changed or edited
    return changed, input_value


def described():
    """The candidate's style, from `Structure` as it stands now."""
    hide = [name for name in Structure.hide if name] + list(ORDER[:max(int(Structure.sweep), 0)])
    branches = {label: [name for name in names if name] for label, names in Structure.branches.items() if label}
    if Structure.numbers:
        branches['Numbers'] = (int, float)
    key = tuple(hide), tuple((label, tuple(names)) for label, names in branches.items())
    if MADE.get('candidate', (None,))[0] != key:
        MADE['candidate'] = key, style(hide=hide, branches=branches)
    return MADE['candidate'][1]


def closest():
    """The nearest the stock build comes: the editor of each hidden name swapped for nothing. Its
    label, its row and its room stay, and nothing folds."""
    hide = tuple(name for name in Structure.hide if name) + ORDER[:max(int(Structure.sweep), 0)]
    if MADE.get('stock', (None,))[0] != hide:
        MADE['stock'] = hide, style(inside={name: style(view=nothing) for name in hide})
    return MADE['stock'][1]


def pane(at, title, look, second, left, wide, height, cache):
    """One pane: the two inspectors, the calls in the flow and the calls placed by hand."""
    label(title, name=f'title {at}', left=left, top=0.0, width=wide, height=HEAD)
    tall = max((height - HEAD - 2 * 150.0 - 4 * PAD) / 2, 60.0)
    top, changed = HEAD, False
    for name, value, on in (('first', Shot.first, True), ('second', Shot.second, second)):
        with look if on else NONE:
            edited, _ = draw_any(value, name=f'{name} {at}', expand=3, left=left, top=top, width=wide, height=tall)
        if edited:
            cache.invalidate(value)
        top += tall + PAD
    for name, hand in (('flow', False), ('hand', True)):
        with look:
            edited, _ = knobs(Shot.knobs, name=f'{name} {at}', hand=hand, left=left, top=top, width=wide, height=150.0)
        if edited:
            cache.invalidate(Shot.knobs)
        top += 150.0 + PAD


@os_window(name='Structure at the parent (F10)', app_id='w1-f10-structure', width=1560, height=900, use_cache=False)
def trial(width=None, height=None, cache=None):
    wide = (width - LEVERS - 4 * PAD) / 3
    panes = (('As written', NONE, False),
             ('Stock closest: inside={name: style(view=nothing)}', closest(), Structure.second),
             ('Candidate: style(hide=..., branches=...)' if CANDIDATE else 'Candidate: not in this build',
              described() if CANDIDATE else NONE, Structure.second))
    for at, (title, look, second) in enumerate(panes):
        pane(at, title, look, second, PAD + at * (wide + PAD), wide, height, cache)
    left, top = width - LEVERS, HEAD
    label('Structure (written into this file on close)', name='levers', left=left, top=0.0, width=LEVERS, height=HEAD)
    for name in ('hide', 'branches'):
        label(name, name=f'{name} label', dim=True, left=left, top=top, width=LEVERS, height=20.0)
        draw_any(getattr(Structure, name), name=name, expand=3, left=left, top=top + 20.0, width=LEVERS - PAD, height=110.0)
        top += 136.0
    for name in ('sweep', 'numbers', 'second'):
        label(name, name=f'{name} label', dim=True, left=left, top=top, width=90.0, height=24.0)
        edited, value = draw_any(getattr(Structure, name), name=name, left=left + 90.0, top=top, width=LEVERS - 90.0 - PAD, height=24.0)
        if edited:
            setattr(Structure, name, value)
        top += 30.0

