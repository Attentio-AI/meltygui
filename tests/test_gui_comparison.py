"""Rendered addresses, stock diff opcodes, and counterexamples to inference by value or position."""
from threading import Event

from editor_host import Host
from meltygui import Source, gui
from meltygui.core.rendering import gui_any
from meltygui.core.rendering.gui_links import band, connections, fields, literal, pages
from meltygui.editor import syntax
from meltygui.model.comparison_model import align, changes
from meltygui.rust import draw_any, draw_editor, draw_int, is_default_for
from meltygui.view.common.dict_view import GAP, draw_collection


def test_alignment_uses_editor_lines_and_keeps_repeated_lines():
    a = 'a\fb\nc = 1\nd\n'
    _, change, _ = align(a, a.replace('1', '2'))
    assert change[1] == 1
    repeated = 'p\n' * 199
    assert [m[0] for m in align(repeated, 'x\n' + repeated)] == ['insert', 'equal']


def test_partitions_include_empty_sides_and_final_newlines():
    for a, b in (('', ''), ('', 'x'), ('x', ''), ('x', 'x\n'), ('x\na\nb\n', 'a\nc\nd\n'),
                 ('α = 12\nx = 1\n', 'α = 13\nx = 1\nextra\n')):
        x = y = 0
        for kind, i, j, k, end in align(a, b):
            assert (i, k) == (x, y)
            assert (kind == 'insert') == (i == j)
            assert (kind == 'delete') == (k == end)
            x, y = j, end
        assert (x, y) == (len(a.splitlines()), len(b.splitlines()))


def test_alignment_follows_both_heads_and_discards_obsolete_results():
    left, right = Source('a\n' * 3300), Source('b\n')
    work, ready = {}, Event()
    try:
        def result():
            ready.clear()
            assert not changes(work, left, right, ready.set)
            assert ready.wait(.8)
            return changes(work, left, right, ready.set)

        assert changes(work, left, right, ready.set) == ()
        left.text = 'b\n'
        assert ready.wait(.8)
        assert result() == [('equal', 0, 1, 0, 1)]
        right.text = 'x\nb\n'
        assert result() == [('insert', 0, 0, 0, 1), ('equal', 0, 1, 1, 2)]
    finally:
        left.close()
        right.close()


def test_nested_equal_literals_are_distinct_across_a_pending_write():
    source = Source('left = {"gain": 12}\nright = {"gain": 12, "bias": 12}\n')
    try:
        root = source.tree
        key = ('right', 'gain')
        assert literal(root, key)[0] == source.text.index('12', source.text.index('right'))
        root['right']['gain'] = 123456
        assert source.text[slice(*literal(root, key))] == '123456'
        assert source.text[slice(*literal(root, ('left', 'gain')))] == '12'
    finally:
        source.close()


def tables(cache):
    return sorted(n for n, entry in cache.records.items() if entry[2] is draw_collection.__wrapped__)


def test_reversed_controls_are_matched_by_path():
    def through(value):
        return value

    @gui
    def reversed_fields(input_value: dict, tagged=False):
        if not tagged:
            draw_int(input_value['height'])
            draw_int(input_value['width'])
            return
        h = input_value['height']
        draw_int(h, key='height')
        draw_int(through(input_value['width']), key='width')
        draw_int(h * input_value['width'], key=('width', 'height'))

    data = dict(width=12, height=12)

    def draw(tagged=False):
        draw_any(data, left=0., top=0., width=340., height=200.)
        reversed_fields(data, tagged=tagged, left=370., top=0., width=340., height=200.)

    host = Host(draw)
    try:
        cache = host.cache
        owner, = tables(cache)
        assert not list(connections(cache, owner))
        host.frame(tagged=True)
        links = [(cache.graph.clip_rect(node)[1], box[1]) for node, box, *_ in connections(cache, owner)]
        assert len(links) == 4
        first, second, third, last = sorted(links, key=lambda pair: pair[1])
        assert first[0] > second[0] and first[1] < second[1]
        assert third[1] == last[1] and third[0] != last[0]
        host.frame()
        before = cache.executor.runs
        host.frame()
        assert cache.executor.runs == before
    finally:
        host.close()


def test_two_dicts_require_the_same_input_and_skip_group_headers():
    data = {'a': {'gain': 12}, 'b': {'gain': 12}}

    def draw(same=True):
        draw_any(data, expand=2, left=0., top=0., width=350., height=200.)
        draw_any(data if same else data.copy(), expand=2, left=400., top=0., width=350., height=200.)

    host = Host(draw)
    try:
        cache = host.cache
        a, b = tables(cache)
        pairs = list(connections(cache, a))
        assert len(pairs) == 2 and not list(connections(cache, b))
        assert all(cache.graph.clip_rect(node)[1] == peer[1] for node, peer, *_ in pairs)
        host.frame(same=False)
        assert not list(connections(cache, a))
    finally:
        host.close()


def test_geometry_is_not_a_key():
    class Tall(int):
        pass

    @is_default_for(Tall)
    @gui(min_height=40)
    def tall(input_value: Tall):
        pass

    data = {x: Tall(12) for x in 'abcd'}
    host = Host(draw_any, input_value=data, left=0., top=0., width=350., height=146.)
    try:
        cache = host.cache
        owner, = tables(cache)
        keys = dict(fields(cache, owner))
        rows = [cache.graph.rect(keys[x,]) for x in data]
        estimates = [int(y // (h + 2 * GAP)) for _, y, _, h in rows]
        assert len(set(estimates)) < len(data)
    finally:
        host.close()
        gui_any.TYPES.pop(Tall)
        gui_any.ROUTES.pop(Tall, None)


def test_graph_reprojects_on_resize_scroll_and_removal():
    syntax.tools()  # Finish loading syntax before the short-lived editor host opens.
    source = Source('A = 12\nB = 12\n' + 'x = 3\n' * 64)

    def draw(split=400., show=True):
        draw_editor(source, left=0., top=0., width=split, height=200., fold_defaults=False)
        if show:
            draw_any(source, left=split, top=0., width=780. - split, height=200.)

    host = Host(draw)
    cache = host.cache

    def boxes():
        return {cache.declarations[n].key.parts: (box, cache.graph.clip_rect(n))
                for owner in tables(cache) for n, box, *_ in connections(cache, owner)}

    try:
        first, field = boxes()['A',]
        host.frame(split=320., resizing=True)
        assert boxes()['A',][1][0] < field[0]
        host.frame(position=(155., 152.), wheel=-4.)
        assert first and boxes()['A',][0] is None
        host.frame(show=False)
        assert not tables(cache) and not boxes()
    finally:
        host.close()
        source.close()


def test_two_real_editors_align_changes_insertions_and_deletions():
    syntax.tools()
    a = Source('old\nsame\nkeep\ndrop\nend\n')
    b = Source('new\nsame\nadd\nkeep\nend\n')

    def draw():
        draw_editor(a, left=0., top=0., width=330., height=210.)
        draw_editor(b, left=410., top=0., width=330., height=210.)

    host = Host(draw)
    try:
        cache = host.cache
        p, = pages(cache, a)
        q, = pages(cache, b)
        spans = {kind: (band(cache.graph, *p, i, j), band(cache.graph, *q, k, end))
                 for kind, i, j, k, end in align(a.text, b.text)}
        assert all(x[2] < y[0] for x, y in spans.values())
        for kind, side in (('insert', 0), ('delete', 1)):
            box = spans[kind][side]
            assert box[3] - box[1] == 2
        assert spans['replace'][0][1] == spans['replace'][1][1]
    finally:
        host.close()
        a.close()
        b.close()
