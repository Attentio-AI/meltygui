"""Additional workloads for benchmark_gui_redraw.py --extended. Times are CPU microseconds."""
import cProfile
from contextlib import ExitStack, closing
from struct import pack
from time import perf_counter_ns

import numpy as np
from benchmark_gui_overhead import Scene, digest, tree
from benchmark_gui_scrolling import scene as list_scene
from meltygui.core.rendering._gui_native import RetainedGraph, TextureCache
from OpenGL import GL
from test_retained_gui_gpu import pixels

from meltygui import gui, imgui


def integer_scene(reuse):
    """Draw the same 2:512 pixels with all child inputs outside Python's small integer cache."""
    scene = Scene(0, 'gui_redraw', 0, True)
    inputs = range(1001, 1513)
    if reuse:
        inputs = tuple(inputs)

    @gui(use_cache=True, scroll=True)
    def view(input_value: int, left=0., top=0., width=128., height=512., key=None):
        value = digest(input_value - 1000 if input_value else 0, 0)
        scene.count += 1
        scene.checksum += value
        imgui.get_window_draw_list().add_rect_filled(0., 0., 8., min(2., height), 0xff000000 | (value & 0xffffff))
        if not input_value:
            for at, child in enumerate(inputs):
                view(child, key=at + 1, left=0., top=float(at), width=128., height=1.)
        return False, input_value

    scene.view = view
    return scene


def cpu_tree(count, parent, warm, frames):
    with closing(Scene(tree(2, count, False), 'gui_hot' if parent else 'gui_redraw', 0, False)) as scene:
        scene.frame()
        root, = scene.host.cache.root_ids
        full = count + 1, (count + 1) * (count + 2) // 2
        assert (scene.count, scene.checksum) == full
        values = []
        for _ in range(warm + frames):
            start = perf_counter_ns()
            if parent:
                scene.host.cache.invalidate_id(root)
            scene.frame()
            values.append((perf_counter_ns() - start) / 1000)
            assert (scene.count, scene.checksum) == ((1, 1) if parent else full)
        return values[warm:]


def parent_redraws(count, warm, frames):
    """Keep the keys fresh in both cases. Alternate which input pattern runs first."""
    with ExitStack() as stack:
        cases = []
        reference = None
        for kind in (('fresh', 'reused') if count == 10000 else ('fresh',)):
            cache, _, calls = list_scene(count, 1, True, 600, 400, reuse=kind == 'reused')
            stack.callback(cache.close)
            root, = cache.root_ids
            assert len(cache.graph.info(root)['children']) == count
            image = pixels(cache.gpu.texture(root), 600, 400)
            if reference is None:
                reference = image
                assert reference.any()
            else:
                assert np.array_equal(image, reference)
            cases.append((kind, cache, root, calls, []))
        for frame in range(warm + frames):
            for _, cache, root, calls, values in (reversed(cases) if frame % 2 else cases):
                GL.glFinish()
                rows, parents = calls
                start = perf_counter_ns()
                cache.invalidate_id(root)
                cache.flush()
                values.append((perf_counter_ns() - start) / 1000)
                assert calls == [rows, parents + 1]
        for kind, cache, root, _, values in cases:
            assert np.array_equal(pixels(cache.gpu.texture(root), 600, 400), reference)
            yield f'list_{count}_parent_{kind}', values[warm:]


def scrolling(count, warm, frames):
    cache, state, calls = list_scene(count, 1, True, 600, 400)
    with closing(cache):
        root, = cache.root_ids
        images = {}
        for offset in (200, 0):
            state.scroll_offset = (0, offset)
            cache.flush()
            images[offset] = pixels(cache.gpu.texture(root), 600, 400)
        assert not np.array_equal(images[200], images[0])
        before = calls.copy()
        scroll, dirty = [], []
        for frame in range(warm + frames):
            GL.glFinish()
            offset = 0 if frame % 2 else 200
            start = perf_counter_ns()
            state.scroll_offset = (0, offset)
            cache.flush()
            scroll.append((perf_counter_ns() - start) / 1000)
        assert np.array_equal(pixels(cache.gpu.texture(root), 600, 400), images[offset])
        # A flush can query the dirty set more than once. Profile a separate pass.
        profiler = cProfile.Profile()
        for _ in range(frames):
            offset = 200 - offset
            with profiler:
                state.scroll_offset = (0, offset)
                cache.flush()
            dirty.append(sum(row.inlinetime for row in profiler.getstats()
                             if isinstance(row.code, str) and "'dirty_nodes'" in row.code) * 1e6)
            profiler.clear()
        assert calls == before
        yield f'list_{count}_cached_scroll', scroll[warm:]
        yield f'list_{count}_dirty_nodes', dirty


def commits(warm, frames):
    """Stage declarations outside the timer. Restore the missing child before the next round."""
    graph = RetainedGraph()
    root = graph.declare(0, 1, 'root', None, {}, (0, 0, 600, 400), False, scrollable=True)
    order = list(range(10000))
    rects = [(0, i * 20, 600, 20) for i in order]

    def commit(keys):
        graph.begin(root)
        children = [graph.declare(root, 2, i, None, {}, rects[i], False) for i in keys]
        start = perf_counter_ns()
        graph.commit(root, (False, None), False)
        elapsed = (perf_counter_ns() - start) / 1000
        assert graph.info(root)['children'] == children
        return elapsed

    commit(order)
    same, reverse, remove = [], [], []
    for _ in range(warm + frames):
        same.append(commit(order))
        order.reverse()
        reverse.append(commit(order))
        remove.append(commit(order[:-1]))
        assert len(graph.take_retired()) == 1
        commit(order)
    yield 'commit_10000_unchanged', same[warm:]
    yield 'commit_10000_reverse', reverse[warm:]
    yield 'commit_10000_remove_one', remove[warm:]


def replay(columns, rows, warm, frames):
    """Tile the target with 16,384 quads. Each inline packet draws one solid rectangle."""
    width, height = 512 // columns, 512 // rows
    quads = width * height // 16
    indices = b''.join(pack('6I', i, i + 1, i + 2, i, i + 2, i + 3) for i in range(0, 4 * quads, 4))
    expected = np.empty((512, 512, 4), dtype=np.uint8)
    with closing(TextureCache()) as cache:
        target = cache.target(1, 512, 512)
        cache.begin_packet(1)
        children = []
        for i in range(columns * rows):
            x, y = i % columns * width, i // columns * height
            color = (255, 64 + i % 3 * 32, 4, 255)
            expected[y:y + height, x:x + width] = color
            vertices = b''.join(pack('4f4B', u + dx, v + dy, .5, .5, *color)
                                for v in range(0, height, 4) for u in range(0, width, 4)
                                for dx, dy in ((0, 0), (4, 0), (4, 4), (0, 4)))
            child = i + 2
            cache.reference(child, width, height)
            cache.begin_packet(child)
            cache.add_packet(child, vertices, indices, [(0, 6 * quads, (0, 0, width, height), 0, 0)])
            children.append((child, x, y, width, height))
        cache.children(1, children)
        values = []
        for frame in range(warm + frames):
            GL.glFinish()
            start = perf_counter_ns()
            cache.render(1)
            values.append((perf_counter_ns() - start) / 1000)
            if frame in (0, warm + frames - 1):
                assert np.array_equal(pixels(target, 512, 512)[::-1], expected)
        return values[warm:]


def workloads(warm, frames):
    for count, parent in ((512, True), (512, False), (2048, True)):
        label = 'parent' if parent else 'redraw'
        yield f'cpu_{count}_{label}', cpu_tree(count, parent, warm, frames)
    yield 'replay_512x128', replay(16, 32, warm, frames)
    yield 'replay_8x8192', replay(4, 2, warm, frames)
    yield from parent_redraws(512, warm, frames)
    for count in (100, 1000):
        yield from scrolling(count, warm, frames)
    warm, frames = min(warm, 6), min(frames, 40)
    yield from parent_redraws(10000, warm, frames)
    yield from scrolling(10000, warm, frames)
    yield from commits(warm, frames)
