"""Exercise the alternate dispatcher through the same public calls as an app."""
from editor_host import Host

from meltygui import style
from meltygui.rust import draw_any, draw_any_nested
from meltygui.view.common.dict_view import GAP, Tree
from meltygui.view.common.value_view import LEAD

ROW = 13. + 2 * (LEAD + GAP)


def test_branch_inset_moves_the_click_and_reverses():
    """Allow any label width or value-column split. The same key must open at its new edge."""
    data = {'Top': {'Middle': {'Inner': {'flag': False}}}, 'Other': {'flag': True}}
    tree = Tree()

    def app(offset):
        with style(margin=[0, (12, 0, 0, 0), (offset, 0, 0, 0), (8, 0, 0, 0)]):
            return draw_any_nested(data, tree=tree, expand=4, left=0, top=0, width=480, height=200)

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


def test_only_nested_layout_compounds_the_last_stop():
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
        assert xs[:4] == [xs[0]] * 4
        assert xs[4:] == [xs[4], xs[4] + 6, xs[4] + 12, xs[4]]
    finally:
        host.close()


def test_wrapped_tree_keeps_the_editor_inside_its_width_limit():
    """Any split is fine if the editor is reachable within the wrapped panel."""
    data = {'Only': {'Editable': True}}

    def app():
        with style(margin=[5, (6, 0, 0, 0)]):
            return draw_any_nested(data, expand=2, left=0, top=0, width=None, height=None,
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


def test_scrolling_retains_the_margins_of_ancestors_and_edits_the_visible_item():
    """A different overscan or row cache is fine. Only the pointed-at value changes."""
    values = [False] * 10000
    data = {'Root': {'List': values}}

    def app():
        with style(margin=[0, (6, 0, 0, 0)]):
            return draw_any_nested(data, expand=3, left=0, top=0, width=480, height=160)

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
