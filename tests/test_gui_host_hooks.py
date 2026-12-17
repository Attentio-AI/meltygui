"""Host hooks of the retained graph, without a GPU: caller-bound nodes,
woken callers and failures of views the graph runs on its own."""
import pytest
from meltygui.core.rendering.retained_gui_prototype import RetainedGui


def test_bound_node_runs_only_where_its_caller_declares_it():
    cache = RetainedGui(graphics=False)
    runs = {'child': 0, 'parent': 0}
    nodes = {}

    @cache.gui()
    def child(input_value):
        runs['child'] += 1
        nodes['child'] = cache.current

    @cache.gui()
    def parent(input_value):
        runs['parent'] += 1
        child(None)

    try:
        parent(None)
        graph = cache.graph
        graph.bind(nodes['child'])
        # The graph's own invalidation: reported once, never run by flush.
        cache.invalidate_id(nodes['child'])
        cache.invalidate_id(nodes['child'])
        cache.flush()
        assert runs == {'child': 1, 'parent': 1}
        assert graph.take_woken() == [nodes['child']]
        assert graph.take_woken() == []
        assert nodes['child'] not in graph.dirty_nodes()
        # It is still dirty: the caller's next execution runs it in place.
        cache.invalidate(parent)
        cache.flush()
        assert runs == {'child': 2, 'parent': 2}
        # The host's own invalidation is not reported back to it.
        graph.invalidate_bound(nodes['child'])
        assert graph.take_woken() == []
        cache.invalidate(parent)
        cache.flush()
        assert runs['child'] == 3
    finally:
        cache.close()


def test_returned_edit_from_an_independent_child_wakes_a_bound_caller():
    cache = RetainedGui(graphics=False)
    nodes, fire = {}, {'now': False}

    @cache.gui()
    def child(input_value: int):
        nodes['child'] = cache.current
        if fire['now']:
            fire['now'] = False
            return True, input_value + 1

    @cache.gui()
    def parent(input_value):
        nodes['parent'] = cache.current
        return child(input_value)

    try:
        assert parent(1) == (False, 1)
        cache.graph.bind(nodes['parent'])
        fire['now'] = True
        cache.invalidate_id(nodes['child'])
        cache.flush()
        # The child ran alone; its caller must run to receive the edit, and
        # only its host may run it.
        assert cache.graph.take_woken() == [nodes['parent']]
        assert parent(1) == (True, 2)
    finally:
        cache.close()


def test_failure_of_a_view_the_graph_ran_on_its_own_leaves_flush():
    cache = RetainedGui(graphics=False)
    broken, nodes = {'now': False}, {}

    @cache.gui()
    def fragile(input_value):
        nodes['fragile'] = cache.current
        if broken['now']:
            raise ValueError('body failed')

    @cache.gui()
    def sound(input_value):
        nodes['sound'] = cache.current
        fragile(None)

    try:
        sound(None)
        broken['now'] = True
        cache.invalidate_id(nodes['fragile'])
        with pytest.raises(ValueError, match='body failed'):
            cache.flush()
    finally:
        cache.close()
