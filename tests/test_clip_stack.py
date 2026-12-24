"""The clip hierarchy resolved literally: views, raw pushes and panes."""
from contextlib import nullcontext

import pytest

from meltygui import columns, gui, imgui, rows, style
from meltygui.core.styling import clip_stack
from editor_host import Host
from test_layout_styles import fills


class Scene(Host):
    def frame(self, *args, **kwargs):
        result = super().frame(*args, **kwargs)
        assert not self.cache.executor.end_frame()
        return result


def test_every_clip_is_a_level():
    nodes = {}

    @gui
    def layer(input_value, width=0, height=0, cache=None):
        nodes[input_value] = cache.current
        if input_value:
            layer(input_value - 1, left=10, top=10, width=width-20, height=height-20)

    @gui
    def root(input_value):
        with style(clip=input_value) if input_value is not None else nullcontext():
            layer(3)

    host = Scene(root, input_value=None, left=0, top=0, width=320, height=220)
    try:
        graph = host.cache.graph
        for rule, expected in (
            # The filling wrapper is a clip too: delta 0, and it takes a stop.
            (3, (3, 16, 29, 42)), ([3, 0], (3, 13, 23, 33)), ([0, 3], (0, 13, 26, 39)),
            (lambda parent, delta: parent + delta + 3, (3, 16, 29, 42)),
            (lambda parent: parent + 3, (3, 6, 9, 12)), (lambda: 3, (3, 3, 3, 3)),
            ((4, 0, 0, 0), (4, 18, 32, 46)), (-2, (-2, 6, 14, 22)), (None, (0, 10, 20, 30)),
        ):
            host.frame(input_value=rule)
            for i, p in zip((3, 2, 1, 0), expected):
                q = p if rule != (4, 0, 0, 0) else (0, 10, 20, 30)[3-i]
                assert graph.clip_rect(nodes[i]) == (max(0, p), max(0, q), min(320, 320-q), min(220, 220-q)), (rule, i)
            count = host.cache.executor.runs
            host.frame()
            assert host.cache.executor.runs == count
    finally:
        host.close()


def scene(body, **arguments):
    @gui
    def root(input_value, width=0, height=0, cache=None):
        with style(clip=input_value) if input_value is not None else nullcontext():
            body(width, height)
        root.node = cache.current

    host = Scene(root, input_value=None, left=0, top=0, width=360, height=240, **arguments)
    host.capture = lambda: host.cache.captures[root.node]
    return host


def test_raw_push_moves_paint_and_hits_once():
    presses, nodes = [], []

    @gui
    def chip(width=0, height=0, cache=None, event=None):
        nodes.append(cache.current)
        if event.left_mouse_down():
            presses.append("chip")

    def body(width, height):
        draw = imgui.get_window_draw_list()
        imgui.push_clip_rect(30, 40, 230, 140, True)
        draw.add_rect_filled(30, 40, 230, 140, 0xff332211)
        imgui.set_cursor_screen_pos((50, 60))
        if imgui.invisible_button("pad", 100, 40):
            presses.append("pad")
        imgui.push_clip_rect(50, 60, 150, 100, True)
        draw.add_rect_filled(60, 70, 80, 90, 0xff5555ff)
        imgui.pop_clip_rect()
        chip(left=160, top=50, width=70, height=90)
        imgui.pop_clip_rect()

    host = scene(body)
    try:
        graph = host.cache.graph
        for amount in (5, 0, 5):
            host.frame(input_value=amount)
            a = amount
            # The contents move with their clip. Its own scissor crops them.
            assert fills(host.capture(), 0xff332211) == [(30+a, 40+a, 230+a, 140+a)]
            assert fills(host.capture(), 0xff5555ff) == [(60+2*a, 70+2*a, 80+2*a, 90+2*a)]
            # A view inside a raw push is one level under that push, on every side.
            assert graph.clip_rect(nodes[-1]) == (160+2*a, 50+2*a, 230-2*a, 140-2*a)
        rows = clip_stack.tree(host.cache)
        assert [(r.kind, r.depth) for r in rows] == [("raw", 0), ("raw", 1), ("view", 1)]
        assert rows[0].was == (30, 40, 200, 100) and rows[0].now == (35, 45, 190, 90)
        assert rows[1].now == (60, 70, 80, 20)
        assert rows[2].now == (170, 60, 50, 70)
        host.click(152, 102)
        host.click(52, 62)
        assert presses == ["pad"]
        host.click(175, 65)
        assert presses == ["pad", "chip"]
    finally:
        host.close()


@pytest.mark.parametrize("axis", (0, 1))
def test_a_pane_and_the_view_it_holds_are_two_levels(axis):
    nodes = {}
    split = (columns, rows)[axis]

    @gui
    def leaf(input_value, cache=None):
        nodes[input_value] = cache.current

    def body(width, height):
        for i, pane in enumerate(split(2, padding=12, mins=80)):
            with pane:
                leaf(i, key=i)

    host = scene(body)
    try:
        graph = host.cache.graph
        far = (360, 240)
        for m in (None, 8, -4, 0, [5, 0], [0, 5], 30, None):
            host.frame(input_value=m)
            host.frame()
            first, second = ((m, m) if type(m) is int else m) if m is not None else (0, 0)
            inset = 12 + first + second
            # A negative inner level still ends at its pane's scissor on screen: compare placements.
            a, b = ((x, y, x+w, y+h) for x, y, w, h in (graph.rect(nodes[i]) for i in range(2)))
            edge = (a[axis+2] + b[axis]) / 2
            sides = a[axis], edge-a[axis+2], b[axis]-edge, far[axis]-b[axis+2]
            # At 30 both minima no longer fit in a fixed surface: the far side gives way, and comes back below.
            assert sides == (inset,)*4 or (m == 30 and sides[:3] == (inset,)*3), m
            for rect in (a, b):
                assert (rect[1-axis], far[1-axis]-rect[3-axis]) == (inset, inset), m
            # The reservation reaches the solver: no pane is squeezed below its minimum.
            assert min(a[axis+2]-a[axis], b[axis+2]-b[axis]) >= 80-2*12, m
            kinds = [(r.kind, r.depth) for r in clip_stack.tree(host.cache)]
            assert kinds == ([("pane", 0), ("view", 1)] * 2 if m is not None else []), m
    finally:
        host.close()


@pytest.mark.parametrize('split', [columns, rows])
def test_identity_clip_preserves_pane_geometry_under_margin(split):
    nodes = {}

    @gui
    def child(input_value, cache=None):
        nodes[input_value] = cache.current

    @gui
    def root(input_value):
        with style(margin=5), style(clip=input_value):
            for i, pane in enumerate(split(2, padding=4)):
                with pane:
                    child(i, key=i)

    host = Scene(root, input_value=None, left=0, top=0, width=360, height=240)
    try:
        def rects():
            return [host.cache.graph.clip_rect(nodes[i]) for i in range(2)]

        before = rects()
        for rule in (0, lambda parent, delta: parent + delta, None):
            host.frame(input_value=rule)
            assert rects() == before
    finally:
        host.close()


def test_clip_ignores_paint_order_midpoint_and_siblings():
    nodes = {}

    @gui
    def child(input_value, cache=None):
        nodes[input_value] = cache.current

    @gui
    def root(input_value):
        x, paint_first = input_value
        with style(clip=3):
            draw = imgui.get_window_draw_list()
            if paint_first:
                draw.add_rect_filled(x, 40, x+132, 150, 0xff331122)
            child(0, left=x, top=40, width=132, height=110)
            if not paint_first:
                draw.add_rect_filled(x, 40, x+132, 150, 0xff331122)
                child(1, left=x+10, top=40, width=132, height=110)

    host = Scene(root, input_value=(107, False), left=0, top=0, width=480, height=200)
    try:
        for x in (107, 108, 240, 241, 107):
            for paint_first in (True, False):
                host.frame(input_value=(x, paint_first))
                assert host.cache.graph.clip_rect(nodes[0]) == (x+3, 43, x+129, 147)
    finally:
        host.close()


def test_inspector_scrolls_both_outlines_together():
    @gui
    def line():
        pass

    @gui(scroll=True)
    def viewport(draw_state=None):
        with style(clip=3):
            for i in range(6):
                line(key=i, left=10, top=i*50, width=160, height=40)
        return False, draw_state

    host = Scene(viewport, left=0, top=0, width=200, height=120)
    try:
        host.result[1].scroll_offset = (0, 50)
        host.frame()
        row = clip_stack.tree(host.cache)[1]
        assert row.now[1] == 3
        assert row.was[1] == 0
    finally:
        host.close()

def test_class_and_decorator_layers_and_the_listed_pushes(style_rules):
    class Look:
        clip = [3, 12]

    nodes = []

    @style(clip=lambda parent, delta: parent + delta * 2)
    @gui
    def card(input_value, width=0, height=0, cache=None):
        nodes.append(cache.current)
        if input_value:
            imgui.push_clip_rect(0, 0, width, 40, True)
            imgui.pop_clip_rect()

    @gui
    def root(input_value, width=0, height=0):
        with style(Look) if input_value != "plain" else nullcontext():
            card(input_value == "raw", left=10, top=10, width=width-20, height=height-20)

    host = Scene(root, input_value="views", left=0, top=0, width=360, height=240)
    try:
        graph = host.cache.graph
        assert graph.clip_rect(nodes[-1]) == (13, 13, 347, 227)
        for value, pushes in (("raw", 1), ("views", 0), ("raw", 1), ("plain", 0)):
            host.frame(input_value=value)
            host.frame()
            rows = clip_stack.tree(host.cache)
            assert [r.kind for r in rows] == (["view"] + ["raw"] * pushes if value != "plain" else []), value
            if pushes:
                # The second stop adds 12, then the view's own layer doubles the incoming delta:
                # 0 on the three shared sides, 174 from the bottom.
                assert rows[1].shift == (24, 24, 24, 198) and rows[1].now[:3] == (37, 37, 286)
        Look.clip = 0
        host.frame(input_value="views")
        assert graph.clip_rect(nodes[-1]) == (10, 10, 350, 230)
    finally:
        host.close()
