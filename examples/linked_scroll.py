"""Wheel over either editor or drag the coloured track to jump across an edit."""
from meltygui import Source, gui, imgui, os_window, rows
from meltygui.rust import draw_diff, draw_tabs
from meltygui.view.common.diff_view import COLORS


MODES = ('Revisions', 'New file', 'Two copies')


def sample():
    def section(name, count):
        return ''.join(f'{name}_{i:03} = {i / count:.5f}\n' for i in range(count))

    start = '"""Film response"""\n\n' + section('black', 9)
    middle, tail = section('midtones', 65), section('white', 90)
    before = start + middle + section('legacy', 185) + tail
    after = start + section('shadows', 260) + middle + tail
    return Source(before, 'before.py'), Source(after, 'after.py'), Source('', 'empty.py')


@gui
def overview(pair, event=None, width=0., height=0.):
    link = pair.alignment
    pressed, drag = event.left_mouse_down(), event.left_mouse_drag()
    if link.targets is None:
        return
    a, b = link.panes
    inset = 134 if width > 400 else 12
    span = max(width - inset * 2, 1)
    if pressed or drag:
        target = (event.x - inset) / span * link.end
        link((target - link.place) * a.line_height)

    ink = imgui.get_window_draw_list()
    y = height / 2
    for pane, label, x in ((a, 'Before', 12), (b, 'After', width - 112)):
        line = int(pane.scroll[1] / pane.line_height) + 1
        if inset > 12:
            ink.add_text(x, y - imgui.get_text_line_height() / 2, (.72, .78, .86, 1.), f'{label}  {line}')

    scale = span / max(link.end, 1)
    ink.add_rect_filled(inset, y - 4, inset + span, y + 4, (.16, .2, .26, 1.), 4.)
    for start, length, kind, _, _ in link.blocks:
        if kind != 'equal' and start < link.end:
            x, end = inset + start * scale, inset + min(start + length, link.end) * scale
            ink.add_rect_filled(x, y - 4, max(x + 2, end), y + 4, (*COLORS[kind], .8), 3.)
    x = inset + link.place * scale
    ink.add_circle_filled(x, y, 9, (.02, .04, .08, 1.), 24)
    ink.add_circle_filled(x, y, 6, (1.2, 1.2, 1.2, 1.), 24)


@gui
def revision(old, new):
    track, editors = rows(('track', 'editors'), fixed=(42, None), padding=0)
    with editors:
        _, _, pair = draw_diff(old, new, return_extras=True)
    with track:
        overview(pair, on_scroll=pair.alignment)


if __name__ == '__main__':
    old, new, empty = sample()

    @os_window(name='Linked scrolling', app_id='meltygui-scroll-call', width=1040, height=700)
    def linked_scroll(mode='Revisions', draw_state=None):
        tabs, body = rows(('tabs', 'body'), fixed=(38, None), padding=0)
        with tabs:
            _, draw_state.mode = draw_tabs(mode, options=MODES, height=36)
        with body:
            if mode == 'Two copies':
                for i, pane in enumerate(rows(2, key='copies', padding=0)):
                    with pane:
                        revision(old, new, key=i)
            else:
                revision(empty if mode == 'New file' else old, new, key=mode)
