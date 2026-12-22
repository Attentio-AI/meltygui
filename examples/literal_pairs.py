"""Trace each literal to its control. Hover a trace to isolate the pair, click it to select the literal.

    .venv/bin/python examples/literal_pairs.py [file.py]

Edits go to a disposable copy. The default file holds the same keys and numbers twice.
"""
if __name__ == "__main__":
    import os
    from pathlib import Path

    for kind in ("CACHE", "CONFIG", "DATA", "STATE"):
        home = Path(__file__).resolve().parents[1] / ".essential" / "literals" / kind
        os.environ.setdefault(f"XDG_{kind}_HOME", str(home))

from colorsys import hsv_to_rgb

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.editor.marks import Mark, Marks
from meltygui.model.tree_model import EMPTY, Code
from meltygui.rust import draw_any, draw_editor
from meltygui.state.editor_state import EditorState
from meltygui.view.common.dict_view import GAP, Tree, nests

if __package__:
    from .color_pairs import subjects
else:
    from color_pairs import subjects

REACH = 8.      # pixels around a trace that belong to it
STUB = 14.      # length of a trace whose other end is folded or scrolled away
STEPS = 20


def literals(branch):
    """(key path, branch, key, span) of every literal that gets a control, in text order."""
    native = branch.tree.source.native
    for key, value in branch.items():
        if nests(value, key):
            yield from literals(branch.kids[key])
        elif value is not EMPTY and not isinstance(value, Code):
            entry, _ = native.tree_find(branch.at(), key)
            yield branch.path + (key,), branch, key, native.tree_span(entry)[:4]


class Links:
    """The literals of one source by key path. `refresh` follows its landed readings."""

    def __init__(self, source):
        self.source, self.active, self.made = source, None, None
        self.found, self.colors, self.marks = {}, {}, None
        self.code = self.rows = self.view = None

    def stamp(self):
        """What the stock views show now. They keep scrolls and folds to themselves, so compare this every frame."""
        if self.view is None:
            return ""
        pane = self.code.pane
        return repr((self.made, pane.scroll, pane.rows, pane.line_height, self.view.scroll_offset, self.rows.flipped))

    def refresh(self):
        top = self.source.tree
        if self.made != (top.tree.stamp, self.active):
            self.made = top.tree.stamp, self.active
            self.found = {path: rest for path, *rest in literals(top)}
            self.colors = {path: hsv_to_rgb(.08 + i * .618 % 1, .6, 1.1) for i, path in enumerate(self.found)}
            self.marks = {"pairs": Marks([
                (line, Mark("box" if path == self.active else "under", low, high if last == line else low + 1,
                            self.colors[path]))
                for path, (_, _, (line, low, last, high)) in self.found.items()], top.tree.version)}


def literal_ports(links, pane, height):
    """{key path: y} in the editor. Literals sharing a line fan out in column order."""
    lines = {}
    for path, (_, _, span) in links.found.items():
        lines.setdefault(span[0] + 1, []).append(path)
    for line, paths in lines.items():
        row = pane.row(line)
        if row is None or pane.line(row) != line:
            continue        # folded away
        for i, path in enumerate(paths, 1):
            y = pane.y(line) + pane.line_height * i / (len(paths) + 1)
            if 0 <= y <= height:
                yield path, y


def control_ports(peer, rows, cache, height):
    """{key path: y} of the inspector's controls in sight. Their row leads to the path they were declared under."""
    for child, _, top, _, tall in cache.graph.visible_children(peer):
        if cache.records[child][2].__name__ in ("branch", "end") or not 0 <= top + tall / 2 <= height:
            continue
        given = cache.invocations[child][1]
        row = round((given["top"] - GAP) / (given["height"] + 2 * GAP))
        for _, node, index in rows.rows.window(row, 1):
            yield node.path + (node.keys[index],), top + tall / 2


@gui
def traces(input_value, links, stamp="", width=0., height=0., cache=None, event=None):
    """Returns the pair under the pointer. A new `stamp` says that a neighbor scrolled, folded or was read."""
    code, rows, left, right = links.code, links.rows, {}, {}
    for peer in subjects(links.source, cache):
        given = cache.invocations[peer][1]
        y = cache.position(peer, relative_to=cache.current)[1]
        if given.get("state") is code:
            left = {path: y + at for path, at in literal_ports(links, code.pane, height)}
        elif given.get("tree") is rows:
            right = {path: y + at for path, at in control_ports(peer, rows, cache, height)}

    def trace(path, u):
        return left[path] + (right[path] - left[path]) * u * u * (3 - 2 * u)

    both = [path for path in links.found if path in left and path in right]
    active = None
    event.mouse_moved()     # run for every move, to follow the pointer
    if event.is_hovered():
        u, near = max(0., min(1., event.x / max(width, 1.))), REACH
        for path in both:
            slope = (right[path] - left[path]) * 6 * u * (1 - u) / max(width, 1.)
            away = abs(event.y - trace(path, u)) / (1 + slope * slope) ** .5
            if away < near:
                active, near = path, away
    # Away from a trace the gutter is the window's to be dragged by.
    event.reach(0., event.y - REACH, width if active else 0., event.y + REACH)
    if event.left_mouse_clicked() and active:
        branch, key, _ = links.found[active]
        _, low, high = branch.tree.spot(branch, key)
        code.pane.select(high, low)
        code.pane.focus()

    draw = imgui.get_window_draw_list()
    for path in sorted(links.found, key=lambda path: path == active):
        color = (*links.colors[path], 1. if active in (None, path) else .18)
        if path in left and path in right:
            points = [(width * n / STEPS, trace(path, n / STEPS)) for n in range(STEPS + 1)]
            for (x, y), (x2, y2) in zip(points, points[1:]):
                draw.add_line(x, y, x2, y2, color, 3.5 if path == active else 1.5)
        elif path in left:
            draw.add_line(0., left[path], STUB, left[path], color, 1.5)
            draw.add_circle(STUB + 3., left[path], 3., color)
        elif path in right:
            draw.add_line(width - STUB, right[path], width, right[path], color, 1.5)
            draw.add_circle(width - STUB - 3., right[path], 3., color)
    if active:
        line, column = links.found[active][2][:2]
        text = f"{'.'.join(map(str, active))}\n{line + 1}:{column + 1}"
        size = imgui.calc_text_size(text)
        x = max(2., (width - size.x) / 2)
        # Clear of its own trace: below its lower end, or above the upper one at the window's edge.
        top, bottom = sorted((left[active], right[active]))
        y = bottom + 10. if bottom + size.y + 14. < height else max(2., top - size.y - 10.)
        draw.add_rect_filled(x - 5., y - 3., x + size.x + 5., y + size.y + 3., (0., 0., 0., .85), 4.)
        draw.add_text(x, y, links.colors[active], text)
    return active != input_value, active


@gui
def literal_pairs(links, code: EditorState, rows: Tree, split: list, stamp=""):
    """Pass `stamp=links.stamp()` from a body that runs every frame."""
    links.code, links.rows = code, rows
    links.refresh()
    with columns(("code", "traces", "controls"), sizes=split or (6, 1, 3), mins=(260, 80, 220), padding=0) as panes:
        with panes.cell("code"):
            draw_editor(links.source, state=code, marks=links.marks)
        with panes.cell("controls"):
            _, _, links.view = draw_any(links.source, tree=rows, expand=3, return_extras=True)
        with panes.cell("traces"):
            _, links.active = traces(links.active, links, stamp=links.stamp())
        split[:] = panes.sizes()


if __name__ == "__main__":
    import shutil
    import sys
    import tempfile

    sample = Path(sys.argv[1] if len(sys.argv) > 1 else
                  Path(__file__).resolve().parents[1] / ".essential" / "transfer" / "twin_keys.py")
    scratch = Path(tempfile.mkdtemp(prefix="melty-literal-pairs-")) / sample.name
    shutil.copyfile(sample, scratch)
    links = Links(Source(scratch))

    @os_window(name="Literal pairs", app_id="meltygui-literal-pairs", width=1100, height=560, use_cache=False)
    def app():
        literal_pairs(links, stamp=links.stamp())
