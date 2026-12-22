"""A style swaps the renderer of an open desktop child, and the child stays in its window.

    .venv/bin/python examples/desktop_renderer_swap.py

Tick `Swap renderer`: the Preview window stays where it is and draws `bars` in place of `digits`,
with the same count, and an edit in either reaches this window. `Old dispatch` runs the swap the
way it ran before the fix, for comparison: the bars draw in this window and Preview closes.
`Swap by type` names no view: every int drawn under the block is swapped and set in a larger
font, the desktop one too.

Levers: `SWAP` and `TYPED` are the two tables. `legacy` is the old `drawer`, kept only for this file.
The session is saved under build/desktop-renderer-swap in this checkout.
"""
import os
import pathlib

os.environ['XDG_STATE_HOME'] = str(pathlib.Path(__file__).resolve().parents[1] / 'build' / 'desktop-renderer-swap')

from meltygui import gui, imgui, os_window, style                       # noqa: E402
from meltygui.core.rendering import gui_prototype                       # noqa: E402
from meltygui.core.styling import relative_style                        # noqa: E402

SIZE = {'width': 300, 'height': 170}
BAR = (.30, .62, .95)


@gui(height=None)
def digits(count: int = 3, name='', runs=0, draw_state=None):
    draw_state.runs = runs + 1
    imgui.text(f'digits   {name}   run {runs + 1}')
    imgui.text(f'Count   {count}')
    if imgui.button('Add one'):
        return True, count + 1


@gui(height=None)
def bars(count: int = 3, name='', runs=0, draw_state=None):
    draw_state.runs = runs + 1
    imgui.text(f'bars   {name}   run {runs + 1}')
    x, y = imgui.get_cursor_pos()
    paint = imgui.get_window_draw_list()
    for at in range(max(count, 0)):
        paint.add_rect_filled(x + at * 14, y, x + at * 14 + 10, y + 24, BAR, 2.)
    imgui.dummy(max(count, 1) * 14, 24)
    if imgui.button('Remove one'):
        return True, count - 1


SWAP = style(inside={digits: style(view=bars)})
TYPED = style(inside={int: style(view=bars, font_size=4)})      # the row's font, once: 4 larger in both windows
PLAIN = style()
new_drawer = relative_style.drawer


def legacy(called, view):
    """`drawer` as it was: the replacement's binding on this surface, past the public call."""
    theirs, ours = getattr(called, '__gui_definition__', None), getattr(view, '__gui_definition__', None)
    window = gui_prototype._window.get()
    if theirs is None or ours is None or window is None:
        return new_drawer(called, view)
    bound = window.bindings.get((called, view, 'legacy'))
    if bound is None:
        options = {name: option for name, option in ours[1].items() if name not in ('use_cache', 'live')}
        options['state_id'] = gui_prototype._renderer_name(theirs[0], theirs[1].get('state_id'))
        bound = window.bindings[called, view, 'legacy'] = window.cache.gui(ours[0], **options)
    return bound, True


@os_window(name='Desktop renderer swap', app_id='meltygui-swap-dispatch-renderer-swap', width=340, height=330)
def app(count=3, swap=False, typed=False, old=False, draw_state=None):
    for label, field, value in (('Swap renderer', 'swap', swap), ('Swap by type', 'typed', typed),
                                ('Old dispatch', 'old', old)):
        changed, value = imgui.checkbox(label, value)
        if changed:
            setattr(draw_state, field, value)
    relative_style.drawer = legacy if draw_state.old else new_drawer
    with TYPED if draw_state.typed else SWAP if draw_state.swap else PLAIN:
        changed, value = digits(count, name='Inline')
        if changed:
            draw_state.count = count = value
        changed, value = digits(count, key='preview', name='Preview', os_window=True, initial=SIZE)
        if changed:
            draw_state.count = value
