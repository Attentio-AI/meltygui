"""`Readers`: a model's worker wakes the views that read its values (hidden GL window, reserved desktop)."""
import threading

import meltygui_imgui as imgui

from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_readers import Readers


class Model:
    def __init__(self):
        self.readers, self.held = Readers(), 'old'

    @property
    def value(self):
        self.readers.note()
        return self.held

    def swap(self, value):
        self.held = value
        self.readers.wake()


@gui(width=120, height=30)
def leaf(input_value: str):
    imgui.text(input_value)


def test_a_cached_view_runs_again_when_a_worker_swaps_the_value_it_read():
    model, ran = Model(), []

    @gui(width=300, height=200)
    def root(input_value, width=0., height=0.):
        ran.append(model.value)
        leaf(model.value, name='leaf')

    host = Host(root, input_value=None, name='root')
    try:
        host.frame()
        assert ran == ['old'], 'a cached view does not run on a frame nothing asked it for'
        worker = threading.Thread(target=model.swap, args=('new',))
        worker.start()
        worker.join()
        host.frame()
        host.frame()
        assert ran == ['old', 'new'], 'the reader ran once more and passed the new value on'
        assert len(model.readers.found) == 1, 'noted once, however often it reads'
    finally:
        host.close()
    model.swap('late')
    assert not model.readers.found, 'a reader whose host closed is forgotten'


def test_a_swap_made_while_its_reader_runs_runs_it_on_the_next_frame_not_twice_in_this_one():
    model, ran = Model(), []

    @gui(width=300, height=200)
    def root(input_value, width=0., height=0.):
        ran.append(model.value)
        if model.held == 'old':
            model.swap('new')          # as a source landed in the view's own run tells its models
        leaf(model.value, name='leaf')

    host = Host(root, input_value=None, name='root')
    doubles = host.cache.executor.end_frame
    try:
        assert ran == ['old'] and not doubles(), 'once in the frame of the swap'
        host.frame()
        assert ran == ['old', 'new'] and not doubles(), 'and once on the next'
        host.frame()
        assert ran == ['old', 'new'], 'then it rests'
    finally:
        host.close()


def test_invalidating_an_argument_after_drawing_it_updates_the_next_frame_once():
    options, seen = [31, 49], []

    @gui(height=30)
    def reader(input_value, options=()):
        seen.append(options[0])

    @gui
    def root(input_value=None, cache=None):
        reader(49, options=options)
        options[0] = 72
        cache.invalidate(options)

    host = Host(root, width=300, height=100)
    try:
        assert seen == [31] and not host.cache.executor.end_frame()
        host.frame()
        assert seen == [31, 72] and not host.cache.executor.end_frame()
        host.frame()
        assert seen == [31, 72]
    finally:
        host.close()


def test_a_workers_wake_served_after_its_reader_ran_in_the_frame_runs_it_on_the_next_not_twice_in_this_one():
    model, ran = Model(), []

    @gui(width=300, height=200)
    def root(input_value, width=0., height=0.):
        ran.append(model.value)
        if model.held == 'old':
            # A worker's answer lands while the view runs (a file read, a lookup): the frame's next flush finds its wake.
            worker = threading.Thread(target=model.swap, args=('new',))
            worker.start()
            worker.join()
        leaf(model.value, name='leaf')

    host = Host(root, input_value=None, name='root')
    doubles = host.cache.executor.end_frame
    try:
        assert ran == ['old'] and not doubles(), 'once in the frame of the wake'
        host.frame()
        assert ran == ['old', 'new'] and not doubles(), 'and once on the next'
        host.frame()
        assert ran == ['old', 'new'], 'then it rests'
    finally:
        host.close()


def test_a_worker_with_the_callers_context_only_queues_the_wake():
    from concurrent.futures import ThreadPoolExecutor
    from contextvars import copy_context

    model, ran = Model(), []

    @gui(height=30)
    def reader(input_value):
        ran.append(model.value)

    @gui
    def root(input_value=None):
        reader(None)
        if model.held == 'old':
            with ThreadPoolExecutor(1) as pool:
                pool.submit(copy_context().run, model.swap, 'new').result()

    host = Host(root, width=300, height=100)
    try:
        assert ran == ['old']
        host.frame()
        host.frame()
        assert ran == ['old', 'new']
    finally:
        host.close()


def test_reading_outside_a_view_notes_nothing():
    model = Model()
    assert model.value == 'old' and not model.readers.found
    model.swap('new')       # nothing to wake: only a frame is asked for
    assert model.value == 'new'
