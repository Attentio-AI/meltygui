"""Collections preserve their hierarchy through the public dispatchers."""
from dataclasses import dataclass
from typing import NamedTuple

import pytest
from editor_host import Host

from meltygui import gui, imgui, style
from meltygui.rust import draw_any, draw_any_nested
from meltygui.view.common.dict_view import GAP, Tree
from meltygui.view.common.value_view import LEAD

ROW = 13. + 2 * (LEAD + GAP)


class Point(NamedTuple):
    x: int
    y: int


@dataclass(frozen=True)
class Camera:
    position: Point
    enabled: bool = False


@pytest.mark.parametrize('height', [128, None])
def test_replace_open_branch_move_and_restore(height):
    """Allow any row spacing. A moved toggle and its vacated spot must edit their current owner."""
    cameras = {'other': Camera(Point(1, 2)), 'A/B': Camera(Point(1, 2))}
    original = cameras['other']
    tree = Tree()
    tree.flipped = [('other', 'position')]

    @gui(height=height)
    def pad(input_value: Point, event, width, editable=True):
        imgui.dummy(width, 128)
        clicked = editable and event.left_mouse_down()
        return clicked, Point(input_value.x + int(clicked), input_value.y)

    def app(use):
        with style(inside={(dict, 'A/B', Point): style(view=pad)} if use else {}):
            return draw_any(cameras, expand=3, tree=tree, left=0, top=0, width=410, height=350)

    def toggle():
        node = host.field('draw_bool', 'A/B', 'enabled')
        x, y = host.cache.graph.origin(node)
        return x + 9, y + 7

    host = Host(app, use=False)
    try:
        old = toggle()
        host.frame(use=True)
        host.frame()
        moved = toggle()
        assert moved[1] > old[1]
        host.click(*old)
        host.frame()
        assert cameras['A/B'] == Camera(Point(2, 2))
        host.click(*moved)
        host.frame()
        assert cameras['A/B'].enabled
        host.frame(use=False)
        host.frame()
        assert toggle() == old
        host.click(*moved)
        host.frame()
        assert cameras['A/B'] == Camera(Point(2, 2), True)
        host.click(*old)
        host.frame()
        assert cameras['A/B'] == Camera(Point(2, 2)) and cameras['other'] is original
        assert tree.flipped == [('other', 'position')]
        runs = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == runs
    finally:
        host.close()


@pytest.mark.parametrize('draw', [draw_any, draw_any_nested])
@pytest.mark.parametrize('initial', [0., 68.])
def test_clipped_replacement_and_collapsed_state(draw, initial):
    """The editor may extend past either edge. A press on the visible part still belongs to it."""
    tree = Tree()
    tree.flipped = [('position',)]
    data = Camera(Point(3, 4))

    @gui(height=164)
    def pad(input_value: Point, event):
        pressed = event.left_mouse_down()
        return pressed, Point(input_value.x, input_value.y + int(pressed))

    def app(input_value, use, offset):
        with style(inside={(Camera, 'position'): style(view=pad)} if use else {}):
            return draw(input_value, tree=tree, expand=2, scroll_offset=(0., offset),
                        left=0, top=0, width=360, height=90)

    host = Host(app, input_value=data, use=True, offset=initial)
    try:
        host.frame(offset=68.)
        host.frame()
        host.click(220, 60)
        host.frame()
        assert host.arguments['input_value'] == Camera(Point(3, 5))
        host.frame(use=False, offset=0.)
        host.frame()
        assert tree.rows.count == 2 and tree.flipped == [('position',)]
    finally:
        host.close()


def test_an_adapter_can_forward_the_key_to_a_different_editor():
    """A caller may use any widget for x. Its value receives a fresh selection."""
    from meltygui.rust import draw_bool

    def checkbox(point, **kwargs):
        changed, checked = draw_bool(bool(point.x), **kwargs)
        return changed, Point(int(checked), point.y)

    data = {'point': Point(0, 7)}

    def app():
        with style(inside={Point: style(view=checkbox)}):
            return draw_any(data, left=0, top=0, width=400, height=120)

    host = Host(app)
    try:
        x, y = host.cache.graph.origin(host.field('draw_bool', 'point'))
        host.click(x + 8, y + 6)
        host.frame()
        assert data['point'] == Point(1, 7)
    finally:
        host.close()


def test_branch_inset_moves_the_click_and_reverses():
    """Allow any label width or value-column split. The same key must open at its new edge."""
    data = {'Top': {'Middle': {'Inner': {'flag': False}}}, 'Other': {'flag': True}}
    tree = Tree()

    def app(offset):
        with style(margin=[0, (12, 0, 0, 0), (offset, 0, 0, 0), (8, 0, 0, 0)]):
            return draw_any(data, tree=tree, expand=4, left=0, top=0, width=480, height=200)

    host = Host(app, offset=0)
    try:
        def branches():
            return sorted((host.cache.graph.origin(n)[1], host.cache.graph.origin(n)[0])
                          for n, (_, _, fn) in host.cache.records.items() if fn.__name__ == 'branch')

        (_, outer), (_, middle), (y, inner), (_, other) = branches()
        assert outer == other == middle and inner == middle + 8
        path = ('Top', 'Middle', 'Inner')
        for offset, old in ((90, inner), (0, inner + 90)):
            host.frame(offset=offset)
            host.frame()
            assert [x for _, x in branches()] == [outer, middle + offset, inner + offset, outer]
            host.click(old + 2, y + ROW / 2)
            host.frame()
            assert tree.flipped == []
            for expected in ([path], []):
                host.click(inner + offset + 2, y + ROW / 2)
                host.frame()
                assert tree.flipped == expected
    finally:
        host.close()


def test_default_and_explicit_nested_layout_compound_the_last_stop():
    """Keep the same relative steps with any base padding or value column."""
    data = {'root': False, 'Child': {'middle': False, 'Child': {'inner': False}}, 'end': False}

    def app():
        with style(margin=[5, (6, 0, 0, 0)]):
            draw_any(data, expand=3, left=0, top=0, width=380, height=200)
            draw_any_nested(data, expand=3, left=0, top=220, width=380, height=200)

    host = Host(app)
    try:
        positions = sorted((y, x) for n, (_, _, fn) in host.cache.records.items() if fn.__name__ == 'draw_bool'
                           for x, y in [host.cache.graph.origin(n)])
        xs = [x for _, x in positions]
        assert len(xs) == 8
        for root, middle, inner, end in (xs[:4], xs[4:]):
            assert (middle - root, inner - middle, end - root) == (6, 6, 0)
    finally:
        host.close()


def test_class_keeps_its_wrapped_height_and_nested_rows():
    """A different height is fine as long as both values fit without filling the window."""
    class Settings:
        enabled = True
        options = (False,)

    def app():
        with style(margin=[5, (6, 0, 0, 0)]):
            return draw_any(Settings, expand=2, left=0, top=0, width=340)

    host = Host(app)
    try:
        host.frame()
        cache = host.cache
        root, = cache.root_ids
        height = cache.graph.rect(root)[3]
        first, second = sorted((y, x) for n, (_, _, fn) in cache.records.items() if fn.__name__ == 'draw_bool'
                               for x, y in [cache.graph.origin(n)])
        assert second[1] == first[1] + 6
        assert second[0] + 8 <= cache.graph.origin(root)[1] + height < host.io.display_size[1]
    finally:
        host.close()


def test_margin_rule_is_fresh_when_a_tree_changes_its_style():
    """Any initial inset works. Resolve each level against its parent on the current draw."""
    data = {'Outer': False, 'Nest': {'Inner': True}, 'Last': False}
    step = 3

    def margin(parent, delta):
        return parent + delta + (step, 0, 0, 0)

    def app():
        with style(margin=margin):
            return draw_any(data, expand=2, width=460, height=200, left=0, top=0)

    host = Host(app)
    try:
        for step in (3, 8, 3):
            host.frame()
            host.frame()
            positions = sorted((y, x) for n, (_, _, fn) in host.cache.records.items() if fn.__name__ == 'draw_bool'
                               for x, y in [host.cache.graph.origin(n)])
            (_, outer), (_, inner), (_, last) = positions
            assert outer == last
            assert inner - outer == step * 3
    finally:
        host.close()


def test_wrapped_tree_keeps_the_editor_inside_its_width_limit():
    """Any split is fine if the editor is reachable within the wrapped panel."""
    data = {'Only': {'Editable': True}}

    def app():
        with style(margin=[5, (6, 0, 0, 0)]):
            return draw_any(data, expand=2, left=0, top=0, width=None, height=None,
                                   min_width=210, max_width=300, min_height=90)

    host = Host(app)
    try:
        host.frame()
        root, = host.cache.root_ids
        left, _, width, height = host.cache.graph.rect(root)
        assert 210 <= width <= 300 and height >= 90
        field, = (n for n, (_, _, fn) in host.cache.records.items() if fn.__name__ == 'draw_bool')
        x, y = host.cache.graph.origin(field)
        assert left <= x < x + 8 < left + width
        host.click(x + 8, y + 6)
        host.frame()
        assert not data['Only']['Editable']
    finally:
        host.close()


def test_deeper_top_stop_cannot_lay_a_field_over_its_sibling():
    """Any non-overlapping row placement works if each toggle edits its own value."""
    data = {'head': {'child': False}, 'tail': True}

    def app():
        with style(margin=[0, (6, 0, 0, 0), (6, ROW, 0, 0)]):
            return draw_any(data, expand=2, left=0, top=0, width=360, height=150)

    host = Host(app)
    try:
        child = host.field('draw_bool', 'head', 'child')
        tail = host.field('draw_bool', 'tail')
        graph = host.cache.graph
        x, y = graph.origin(child)
        assert y + graph.rect(child)[3] <= graph.origin(tail)[1]
        host.click(x + 8, y + 6)
        host.frame()
        assert data == {'head': {'child': True}, 'tail': True}
    finally:
        host.close()


def test_scrolling_retains_the_margins_of_ancestors_and_edits_the_visible_item():
    """A different overscan or row cache is fine. Only the pointed-at value changes."""
    values = [False] * 10000
    data = {'Root': {'List': values}}

    def app():
        with style(margin=[0, (6, 0, 0, 0)]):
            return draw_any(data, expand=3, left=0, top=0, width=480, height=160)

    host = Host(app)
    try:
        def first_field():
            return min((y, x) for n, (_, _, fn) in host.cache.records.items() if fn.__name__ == 'draw_bool'
                       for x, y in [host.cache.graph.origin(n)] if 0 <= y < 160 - ROW)

        y, x = first_field()
        host.frame(position=(300, 90), wheel=-35.)
        host.frame()
        y, moved = first_field()
        assert moved == x
        root, = host.cache.root_ids
        scroll = host.cache.graph.state(root).scroll_offset[1]
        index = int((y + ROW / 2 + scroll) // ROW) - 2
        assert index > 20 and len(host.cache.records) < 50
        host.click(x + 8, y + ROW / 2)
        host.frame()
        assert values[index] and sum(values) == 1
    finally:
        host.close()
