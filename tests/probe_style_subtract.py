"""R1 observations. Run from the framework root on a reserved seat."""
from contextlib import nullcontext
import json
import sys

from editor_host import Host
from meltygui import gui, imgui, style
from meltygui.core.styling import relative_style


def widths():
    runs = []

    @gui(height=None)
    def panel(input_value: str):
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (12, 12))
        imgui.button("Mark", 72, 28)
        p = imgui.get_item_rect_max()
        imgui.same_line()
        imgui.button("Move", 72, 28)
        x = imgui.get_item_rect_min().x
        imgui.text_wrapped(input_value)
        rect = imgui.get_item_rect_size()
        runs.append((x - p.x, imgui.get_item_rect_min().y - p.y, *rect))
        imgui.pop_style_var()

    def clear(parent, delta):
        return (parent + delta) * (1, 1, 0, 0)

    def root(width, case):
        def scaled(parent, delta):
            return (parent + delta) * (case, case, 1, 1)
        with style(margin=clear) if isinstance(case, int) else nullcontext():
            with style(margin=scaled) if isinstance(case, int) else variants[case]:
                panel("Please add a note. The next line wraps to fit the available space.", width=width)

    variants = {"plain": nullcontext(), "empty": style(), "zero": style(margin=0),
                "skip": style(margin=lambda: None)}
    host = Host(root, width=400, case="plain")
    try:
        def sample(width, case):
            host.frame(width=width, case=case)
            assert not host.cache.executor.end_frame()
            return runs[-1]

        height = sample(400, "plain")[-1]
        cross = next(w for w in range(399, 179, -1) if sample(w, "plain")[-1] > height)
        for case in (*variants, 1, 2, 3, -1):
            for width in (400, cross+1, cross, cross-1, 190, cross-1, cross, cross+1, 400):
                start = len(runs)
                rect = sample(width, case)
                count = len(runs) - start
                now = len(runs)
                host.frame()
                print("wrap", case, width, rect, "bodies", count, "idle", len(runs) - now)
        print("analysis loaded in ordinary panel", "meltygui.core.styling.layout_basis" in sys.modules)
    finally:
        host.close()


def compare(mode):
    from test_layout_styles import ROWS, feed, scope_of, extent, paint
    from meltygui.core.styling.layout_style import Layout

    normal = Layout.draw

    def native(self, scope, fn, args):
        return fn(**args)

    @gui(height=None)
    def measured(input_value: tuple):
        total = sum(extent(row) for row in input_value)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 180, total+10, 0xff334455)
        for row in input_value:
            paint(row)
        return True, (total, imgui.get_cursor_screen_pos())

    def app(rows, gap):
        with style(margin=[0, 0, (0, 0, 0, gap)]):
            return measured(rows, name="cards", width=190)

    if mode == "native":
        Layout.draw = native
    host = Host(app, rows=ROWS, gap=12)
    try:
        node, scope = scope_of(host, measured.__gui_definition__[0])
        for rows, gap in ((ROWS, 12), (ROWS, -5), (ROWS, 12), (ROWS[::-1], 12), ((), 12)):
            host.frame(rows=rows, gap=gap)
            host.frame()
            print(mode, "returned", gap, len(rows), host.result[1], host.cache.graph.rect(node),
                  "placement", bool(scope.layout and scope.layout.applied))
    finally:
        host.close()

    def gap(kind, depth):
        return (0, 0, 0, 16 if depth else 0) if kind == "box" else None
    view = style(margin=gap)(gui(height=None)(feed))
    host = Host(lambda: view(ROWS, name="rows", width=190, top=0, left=0))
    try:
        node, _ = scope_of(host, feed)
        for y in (54, 88):
            host.frame(position=(36, y), down=True)
            hit = host.frame(position=(36, y), down=False)
            print(mode, "hit", y, hit[0], "height", host.cache.graph.rect(node)[3])
    finally:
        host.close()
        Layout.draw = normal


def sources():
    from meltygui.core.styling.layout_basis import trace

    class Look:
        gap = 12

    class Proof:
        gap = 12

    def spacing():
        return Look.gap

    def draw():
        imgui.dummy(40, Look.gap)
        imgui.dummy(40, spacing())
        imgui.dummy(40, Proof.gap)

    def root():
        probe = trace(draw)
        print("inputs", json.dumps(probe.inputs))
        for name in probe.inputs:
            print(name, [(r.kind, r.values) for r in probe.tape.at(**{name: 24}).records])

    host = Host(root)
    host.close()


if __name__ == "__main__":
    relative_style.STYLES["probe"] = dict(relative_style.NOTHING)
    widths()
    compare("joint")
    compare("native")
    sources()
