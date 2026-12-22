"""Hover on either side of the stock split editor. Middle-click a property to jump."""
import os
from pathlib import Path

if __name__ == '__main__':
    home = Path(__file__).resolve().parents[1] / '.essential' / 'trace-properties'
    home.mkdir(parents=True, exist_ok=True)
    for folder in ('CONFIG', 'CACHE', 'STATE', 'DATA'):
        os.environ.setdefault(f'XDG_{folder}_HOME', str(home / folder.lower()))
    os.environ.setdefault('TMPDIR', str(home))

from meltygui import embedded_imports, gui, imgui, os_window
from meltygui.rust import draw_collection, draw_editor
from meltygui.core.rendering.rendered import Scene, observe
from meltygui.view.common.dict_view import end
from meltygui.model.tree_model import Branch


def properties(table, pointer_y):
    """The collection declares its last row even when scrolled. Its height is the painted pitch."""
    extent = table.child(end)
    rows = table.state.tree.rows
    if not extent or not rows:
        return
    pitch = extent.size[1]
    root = table.value.tree
    left, top, right, bottom = table.clip
    origin = table.origin[1] - table.state.scroll_offset[1]
    if pointer_y is None:
        first, count = int((top - origin) // pitch), int((bottom - top) // pitch) + 2
    elif top <= pointer_y < bottom:
        first, count = int((pointer_y - origin) // pitch), 1
    else:
        return
    for row, node, index in rows.window(max(first, 0), count):
        y = origin + row * pitch
        if y >= bottom:
            break
        item = root
        for key in (*node.path, node.keys[index]):
            item = Branch(root.tree, item, key)
        if span := item.span:
            yield span, (left, max(top, y), right, min(bottom, y + pitch))


def match(scene, editor, table, jump):
    x, y = scene.mouse
    left, top, right, bottom = editor.clip
    in_code = left <= x < right and top <= y < bottom
    if not in_code and not table.clip[0] <= x < table.clip[2]:
        return
    pane = editor.state.state.pane
    if not pane or table.value.tree.tree.version != pane.version:
        return
    ed = pane.ed
    dx = editor.origin[0] - pane.scroll[0]
    best = None
    for (line, column, last, stop), field in properties(table, None if in_code else y):
        number = line + 1
        row = pane.row(number)
        if row is None:
            continue
        dy = editor.origin[1] + pane.y(number)
        folded = pane.line(row) != number
        if in_code and (folded or not dy <= y < dy + pane.line_height):
            continue
        if jump and not in_code:
            pane.jump(number, column=column, flash=False)
        if folded or dy < top or dy + pane.line_height > bottom:
            if not in_code:
                edge = max(top, min(dy, bottom - pane.line_height))
                return None, field, (right - 18, edge, number)
            continue
        length = len(ed.doc.line(line))
        start = dx + ed.x(line, column)
        finish = dx + ed.x(line, stop if last == line else length)
        # A dictionary and its fields may share a line. Prefer the smallest span under the pointer.
        rank = max(0., start - x, x - finish), finish - start
        if best is None or rank < best[0]:
            mark = max(left, start), dy, min(right - 6, finish), dy + pane.line_height
            tail = min(right - 6, dx + ed.x(line, length) + 8.)
            best = rank, (mark, field, tail)
    return best and best[1]


def paint(mark, field, tail):
    draw = imgui.get_window_draw_list()
    mint = (.22, .88, .68)
    u, v, s, t = field
    draw.add_rect_filled(u, v + 1, s, t - 1, (*mint, .10), 5.)
    if mark:
        x, y, r, b = mark
        if r > x:
            draw.add_rect_filled(x - 2, y, r + 2, b, (*mint, .12), 4.)
            draw.add_line(x, b - 1, r, b - 1, mint, 2.)
            draw.add_line(r, b - 1, tail, b - 1, (*mint, .52))
        a, p = tail, b - 1
    else:
        a, y, number = tail
        label = f'Line {number}'
        w, h = imgui.calc_text_size(label)
        draw.add_rect_filled(a - w - 16, y, a, y + h + 6, (.025, .092, .084), 5.)
        draw.add_text(a - w - 8, y + 3, mint, label)
        p = y + h / 2 + 3
    c, q = u + 3, (v + t) / 2
    mid = a + (c - a) * .70
    draw.add_bezier_cubic(a, p, mid, p, mid, q, c, q, (*mint, .72), 1.7)
    draw.add_circle_filled(a, p, 3., mint)
    draw.add_circle_filled(c, q, 3., mint)


@gui
def trace(scene: Scene, event=None):
    jump = event.middle_mouse_clicked()
    scene.app()
    if scene.covered:
        return
    for editor in scene.views(draw_editor):
        for table in scene.views(draw_collection):
            if table.value is editor.value:
                pair = match(scene, editor, table, jump)
                if pair:
                    paint(*pair)


if __name__ == '__main__':
    with embedded_imports():
        from gui_editor_tree import app

    @os_window(name='Trace properties', app_id='meltygui-trace-properties', width=1360, height=840, use_cache=False)
    def demo():
        observe(app, trace)
