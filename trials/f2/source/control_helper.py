"""F2 source control, the shared gap moved: it is now `Look.spacing['rows']['gap']`, read through the plain
helper `gap()`. Nothing else changed and nothing tells Melty about the move. Two buttons share `Look.color`, a third has an equal colour of its own;
two gaps share the moved value, a third has an equal one of its own.

    .venv/bin/python trials/f2/source/run.py helper        # runs a private copy, so edits land in the copy

`draw_editor(source.file)`, `draw_any(source.tree)` and the samples are side by side: edit the tuple or the
number in the text, in the tree, or drag it in the tree, and watch which buttons and gaps follow.
What reads the values, and so what can follow an edit:
- the buttons' colour is a style rule that reads the class (`SHARED`, `ALONE`): the buttons name no style;
- `passed` is given the gaps by its caller, `reads` is the same raw ImGui body reading the class itself.
"""
import meltygui_imgui as imgui

from meltygui import Source, gui, os_window, save, style
from meltygui.rust import draw_any, draw_button, draw_editor


@save(to_code=True)
class Look:
    color = (0.2, 0.45, 0.85)       # buttons One and Two
    other = (0.2, 0.45, 0.85)       # button Three, equal by coincidence
    spacing = {'rows': {'gap': 8}, 'cols': {'gap': 4}}     # rows.gap: the room under A and under B
    lone = 8                        # the room under C, equal by coincidence


source = Source(Look)
SHARED = style(background=lambda: Look.color)
ALONE = style(background=lambda: Look.other)
SEEN = {}                           # what each sample's last run laid out: {(sample, label): (left, top, right, bottom)}


def gap():
    return Look.spacing['rows']['gap']


def stack(who, shared, lone):
    """Four raw ImGui buttons with three gaps: nothing here names a style, a source or a view."""
    SEEN[who, 'runs'] = SEEN.get((who, 'runs'), 0) + 1
    for label, room in (('A', shared), ('B', shared), ('C', lone), ('D', None)):
        imgui.button(f'{label}##{who}', 120, 0)
        SEEN[who, label] = (*imgui.get_item_rect_min(), *imgui.get_item_rect_max())
        if room is not None:
            imgui.dummy(0, room)


@gui
def reads(input_value=None, width=0.0, height=0.0):
    """A retained view that reads the class itself: it runs when something else runs it."""
    stack('reads', gap(), Look.lone)
    return False, input_value


@gui
def passed(input_value=None, shared=0, lone=0, width=0.0, height=0.0):
    """The same body, given the gaps by its caller (the view guide's rule): a new value runs it."""
    stack('passed', shared, lone)
    return False, input_value


def samples(left, top):
    """What the app's root and the headless check both draw."""
    with SHARED:
        draw_button('One', name='one', left=left, top=top, width=90.0)
        draw_button('Two', name='two', left=left + 98, top=top, width=90.0)
    with ALONE:
        draw_button('Three', name='three', left=left + 196, top=top, width=90.0)
    passed(name='passed', left=left, top=top + 48, width=140, height=260, shared=gap(), lone=Look.lone)
    reads(name='reads', left=left + 150, top=top + 48, width=140, height=260)


@os_window(name='F2 source control', width=1200, height=520)
def main(width=None, height=None):
    draw_editor(source.file, name='code', left=0, top=0, width=560, height=height)
    draw_any(source.tree, name='tree', left=568, top=0, width=300, height=height)
    samples(884, 12)

