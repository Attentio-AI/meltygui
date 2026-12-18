"""Only direct caller data participates in retained argument invalidation."""
import gc
import weakref

import pytest

from meltygui.core.rendering.retained_gui_prototype import RetainedGui


@pytest.fixture
def cache():
    retained = RetainedGui(graphics=False)
    try:
        yield retained
    finally:
        retained.close()


def test_invalidation_reaches_only_readers_of_the_same_object(cache):
    options = [31, 49]
    seen = []

    @cache.gui
    def reader(selection, options=()):
        seen.append((selection, options[0]))

    @cache.gui
    def parent():
        reader(1, options, key=1)
        reader(2, options=options, key=2)
        reader(3, options=other, key=3)

    other = options.copy()
    parent()
    seen.clear()
    options[0] = 72
    assert cache.invalidate(options) == 2
    cache.flush()
    assert sorted(seen) == [(1, 72), (2, 72)]
    cache.invalidate(parent)
    cache.flush()
    assert len(seen) == 2


def test_in_place_edit_reaches_another_argument_once(cache):
    records = {'id': 31}
    seen = []

    @cache.gui
    def reader(selection, **data):
        seen.append(data['source']['id'])

    @cache.gui
    def edit(model):
        model['id'] = 72
        return True, model

    reader(None, source=records, another=records)
    edit(records)
    cache.flush()
    assert seen == [31, 72]


def test_only_live_arguments_keep_aliases(cache):
    class Model:
        __hash__ = None

        def __eq__(self, other):
            raise AssertionError('model compared')

    @cache.gui
    def reader(value, data=None, extra=None):
        return False, value

    a, b = Model(), Model()
    old = weakref.ref(a)
    reader(a, a, b)
    assert cache.invalidate(a) == 1
    reader(b, a, a)
    assert cache.invalidate(a) == cache.invalidate(b) == 1
    reader(b, extra=a)
    assert cache.invalidate(a) == 1
    reader(b)
    assert cache.invalidate(a) == 0
    del a
    gc.collect()
    assert old() is None
    reader(None, data=b)
    assert cache.invalidate(b) == 1
    with cache.frame():
        pass
    assert cache.invalidate(b) == 0


def test_explicit_alias_outlasts_arguments_and_metadata_is_ignored(cache):
    model, nested, initial = [], [], {'left': 2}
    offset = (0., 0.)

    @cache.gui
    def reader(value, data=None):
        if data is model:
            cache.associate(model)

    reader(model, data=model)
    reader(None, data=[nested], initial=initial, scroll_offset=offset)
    assert cache.invalidate(model) == 1
    assert cache.invalidate(nested) == cache.invalidate(initial) == cache.invalidate(offset) == 0


def test_pending_edit_keeps_its_input_until_the_caller_answers(cache):
    first, replacement, old, new = [], [], {}, {}

    @cache.gui
    def editor(value, source=None, view_events=None):
        if 'pick' in view_events:
            return True, 'picked'
        return False, value

    editor(first, source=old)
    node, = cache.graph.nodes()
    cache.send(node, 'pick')
    cache.flush()
    assert editor(replacement, source=new) == (True, 'picked')
    assert cache.invalidate(first) == cache.invalidate(new) == 1
    assert cache.invalidate(old) == cache.invalidate(replacement) == 0
    editor(replacement, source=new)
    assert cache.invalidate(first) == 0
    assert cache.invalidate(replacement) == 1
