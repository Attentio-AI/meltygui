"""Styling trial F12, disclosure without a toggle: plain, the current build's closest edit and the candidate, side by side.

    /home/lukas/Desktop/melty-wave1-results/F12/run.sh candidate        # or: reference (the unchanged checkout)

One dial drives every pane (`Trial.mode`, `Trial.levels`, `Trial.target`, the row of controls on top):
- plain: `draw_any(data)`, no style.
- expand=: what the current build can say, the caller's `expand=` default. It is not a style: the caller is edited.
- style: the candidate, `with style(expanded=...)` around the same call. On a build without it the pane says so.
- ImGui: tree nodes and a header in a view's body, one whose bit the code stores (`owned`), under the same style.
- guest: a gauntlet screen (118, 136, 165, 166) hosted twice, plain and under the same style.
The line under each dict is what is saved for it (`Tree.flipped`) and how many rows it shows.

Levers: `MODES` (what the dial can ask), `held` (the style each asks with), the sizes below.
"""
import copy
import os
from pathlib import Path

from meltygui import gui, gui_module, imgui, os_window, save, style
from meltygui.core.styling import relative_style
from meltygui.rust import draw_button, draw_collection, draw_dropdown, draw_int
from meltygui.view.common.dict_view import Tree

CANDIDATE = 'expanded' in relative_style.PROPERTIES     # this build has style(expanded=)
if CANDIDATE:
    from meltygui.core.styling import disclosure

PAD, BAR, NOTE, LABEL = 8.0, 26.0, 40.0, 78.0
TEXT, DIM = (0.92, 0.94, 0.96), (0.60, 0.64, 0.70)
MODES = ('off', 'open', 'closed', 'depth', 'one open', 'one closed')
TARGETS = ('Lens', 'Camera', 'Details', 'Advanced', 'Today', 'Later', 'Characters', 'src')
# The tree whose gauntlet screens are hosted: this file's, or the one a copy of it is run for (run.sh).
SCREENS = Path(os.environ.get('MELTY_TRIAL_TREE') or Path(__file__).resolve().parents[1]) / 'tests' / 'gauntlet' / 'screens'
GUESTS = ('118_settings_typeset', '136_tasks_branches', '165_file_explorer_trees', '166_outliner_trees')
LOOP = '\n\nimport glfw as _glfw\nwhile True:\n    _glfw.poll_events()\n    imgui.new_frame()\n    draw()\n'
SHOT = {'Scene': 'Blue hour',
        'Camera': {'Aperture': 2.8, 'Lens': {'Focus': 1.2, 'Zoom': 2.0, 'Coating': {'Layers': 7}}, 'Tracking': True},
        'Grade': {'Exposure': 0.65, 'Curve': {'Lift': 0.02, 'Gain': 1.1}}}
PANES = ('plain', 'expand', 'style')


@save
class Trial:
    """The dial and what each pane holds, kept between runs beside this file."""
    mode = 'off'
    levels = 1
    target = 'Lens'
    header = 'label'        # the candidate's levers (disclosure.py: OPEN, SUMMARY)
    summary = 'count'
    guest = GUESTS[0]
    data = {name: copy.deepcopy(SHOT) for name in PANES}
    flipped = {name: [] for name in PANES}
    model = {'owned': False, 'hand': False}


TREES = {}
STYLES = {}
HOSTED = {}


def counted_children():
    """Diagnostic, for both sides: the four screens open their panes as `with imgui.begin_child(...)`, which
    ordinary hosting ends twice (an ImGui assertion, on the unchanged build too). The exit goes through the
    shim, as tests/gauntlet/readout.py does it (`counted_children`)."""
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


counted_children()


def held(mode, levels, target):
    """The style a mode asks with, or None: made once for each setting."""
    if mode == 'off' or not CANDIDATE:
        return None
    key = mode, levels if mode == 'depth' else 0, target if mode.startswith('one') else ''
    if key not in STYLES:
        if mode == 'open':
            made = style(expanded=True)
        elif mode == 'closed':
            made = style(expanded=False)
        elif mode == 'depth':
            # Every branch open down to `levels`, shut below, whatever each was left at.
            made = style(expanded=True, inside={(draw_collection,) + (dict,) * (levels + 1): style(expanded=False)})
        else:
            made = style(inside={target: style(expanded=mode == 'one open')})
        STYLES[key] = made
    return STYLES[key]


def default(mode, levels):
    """What the current build has for the same ask: the caller's `expand=`, the levels open by default."""
    return {'open': 99, 'closed': 1, 'depth': levels + 1}.get(mode, 1)


@gui(listen=())
def note(input_value: str, width=0.0, height=0.0):
    draw_list = imgui.get_window_draw_list()
    for at, line in enumerate(input_value.split('\n')):
        draw_list.add_text(PAD, at * imgui.get_text_line_height(), TEXT if not at else DIM, line)


@gui
def controls(input_value: dict, width=0.0, height=0.0):
    """Ordinary ImGui disclosures: `Lens` stores its bit in the model as a guest does, `Camera` is
    ImGui's own to keep, `Details` a header, `Filter` a leaf, and the last an `if` written by hand."""
    model = input_value
    imgui.set_next_item_open(model['owned'])
    model['owned'] = imgui.tree_node('Lens')
    if model['owned']:
        imgui.text('Focus 1.2')
        imgui.text('Zoom 2.0')
        imgui.tree_pop()
    if imgui.tree_node('Camera'):
        imgui.text('Aperture 2.8')
        if imgui.tree_node('Body'):
            imgui.text('Sensor 35 mm')
            imgui.tree_pop()
        imgui.tree_pop()
    opened, _ = imgui.collapsing_header('Details', None)
    if opened:
        imgui.text('Shot 12, take 3')
    if imgui.tree_node('Filter', imgui.TREE_NODE_LEAF | imgui.TREE_NODE_BULLET):
        imgui.tree_pop()
    if imgui.button('Notes (an if by hand)'):
        model['hand'] = not model['hand']
    if model['hand']:
        imgui.text('Nothing tells a style this is a disclosure.')
    imgui.separator()
    kept = getattr(model['owned'], 'kept', None)
    imgui.text_disabled(f"model['owned'] = {model['owned']!r}" + (f'  (its own: {kept})' if kept is not None else ''))
    return False, model


def hosted(name, which):
    """One instance of a gauntlet screen as a view: each has its own STATE."""
    key = name, which
    if key not in HOSTED:
        folder = Path(__file__).resolve().parent / 'style_disclosure_guests'
        folder.mkdir(exist_ok=True)
        path = folder / f'{name}_{which}.py'
        path.write_text((SCREENS / f'{name}.py').read_text() + LOOP)
        HOSTED[key] = gui_module(path, background=False)
    return HOSTED[key]


def under(held, call, *args, **kwargs):
    if held is None:
        return call(*args, **kwargs)
    with held:
        return call(*args, **kwargs)


@os_window(name='F12 disclosure', width=1680, height=980, min_width=900, min_height=500, use_cache=False)
def trial(width=None, height=None, cache=None):
    if not TREES:
        for name in PANES:
            TREES[name] = Tree()
            TREES[name].flipped = [tuple(path) for path in Trial.flipped[name]]
    # The dial.
    x = PAD
    for label, field, choices, wide in (('mode', 'mode', MODES, 130.0), ('one', 'target', TARGETS, 120.0),
                                        ('header', 'header', ('label', 'none'), 90.0),
                                        ('summary', 'summary', ('count', 'keys'), 90.0), ('guest', 'guest', GUESTS, 230.0)):
        note(label, name=f'{field} label', left=x, top=PAD + 4.0, width=LABEL, height=BAR)
        picked, value = draw_dropdown(getattr(Trial, field), name=field, choices=choices, left=x + LABEL, top=PAD, width=wide, height=BAR)
        if picked:
            setattr(Trial, field, value)
        x += LABEL + wide + PAD
    note('levels', name='levels label', left=x, top=PAD + 4.0, width=LABEL, height=BAR)
    moved, levels = draw_int(Trial.levels, name='levels', left=x + LABEL, top=PAD, width=60.0, height=BAR)
    if moved:
        Trial.levels = max(0, min(int(levels), 4))
    reset, _ = draw_button('Reset choices', name='reset', left=x + LABEL + 68.0, top=PAD, width=None, height=BAR)
    if reset:
        for name in PANES:
            TREES[name].flipped, TREES[name].rows = [], None
            cache.invalidate(Trial.data[name])
    if CANDIDATE and (disclosure.OPEN[0], disclosure.SUMMARY[0]) != (Trial.header, Trial.summary):
        disclosure.lever('OPEN', Trial.header)
        disclosure.lever('SUMMARY', Trial.summary)
    forced = held(Trial.mode, Trial.levels, Trial.target)
    # Three dicts on the same ask.
    top = PAD + BAR + PAD
    tall = (height - top) * 0.46
    column = (width - PAD) / 4.0
    titles = {'plain': 'plain: no style', 'expand': f'current build: expand={default(Trial.mode, Trial.levels)} on the call',
              'style': f'candidate: style, mode {Trial.mode}' if CANDIDATE else 'style(expanded=) is not in this build'}
    for at, name in enumerate(PANES):
        left, tree = PAD + at * column, TREES[name]
        arguments = dict(tree=tree, name=name, left=left, top=top + NOTE, width=column - PAD, height=tall - NOTE - PAD)
        if name == 'expand':
            arguments['expand'] = default(Trial.mode, Trial.levels)
        under(forced if name == 'style' else None, draw_collection, Trial.data[name], **arguments)
        saved = [list(path) for path in tree.flipped]
        if saved != Trial.flipped[name]:
            Trial.flipped = {**Trial.flipped, name: saved}
        note(f'{titles[name]}\nsaved {saved or "nothing"}, {tree.rows.count if tree.rows else 0} rows', name=f'{name} note',
             left=left, top=top, width=column - PAD, height=NOTE)
    # Ordinary ImGui controls on the same ask.
    left = PAD + 3 * column
    note('candidate: ImGui tree nodes and a header\nin a view body, same style', name='imgui note', left=left, top=top,
         width=column - PAD, height=NOTE)
    under(forced, controls, Trial.model, name='controls', left=left, top=top + NOTE, width=column - PAD, height=tall - NOTE - PAD)
    # A guest, plain and under the style.
    top += tall
    half = (width - PAD) / 2.0
    for at, which in enumerate(('plain', 'styled')):
        left = PAD + at * half
        note(f'{Trial.guest}, {"plain" if not at else "candidate: under the same style"} (hosted with the begin_child workaround)', name=f'guest note {which}', left=left,
             top=top, width=half - PAD, height=BAR)
        under(forced if at else None, hosted(Trial.guest, which), name=f'guest {Trial.guest} {which}', left=left, top=top + BAR,
              width=half - PAD, height=height - top - BAR - PAD)


if __name__ == '__main__':
    import meltygui
    meltygui.run()
