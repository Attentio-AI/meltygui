"""Render draw_tiles during right-button drags on a reserved desktop.

    .venv/bin/python tests/benchmark_gui_tiles.py --steps 24 --output /tmp/tiles.json
    .venv/bin/python tests/benchmark_gui_tiles.py --entry-points --output /tmp/tiles-apps.json

One step is one submitted frame. Each drag goes out and back without releasing.
The surface acknowledges native bounds synchronously. OpenGL drawing is real,
but display presentation and compositor latency are outside this benchmark.
"""
import argparse
import json
from contextlib import closing, nullcontext
from math import prod
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from types import SimpleNamespace

import glfw
from benchmark_gui_redraw import summary
from conftest import _ensure_gl_context
from OpenGL import GL

from meltygui import gui, imgui
from meltygui.core.melty import Melty
from meltygui.core.rendering.gui_window_prototype import _GuiWindow
from meltygui.core.runtime.toggles import Toggles
from meltygui.rust import draw_tiles
from meltygui.view.common.tiles_view import GAP, MINS

SIZE = (1152, 768)
MARGIN = (128, 96)
SCREEN = tuple(span + 2 * gap for span, gap in zip(SIZE, MARGIN))
BOUNDS = tuple((gap, gap + span) for span, gap in zip(SIZE, MARGIN))

# Split counts alternate axes. Each leaf hosts either the chart panel or Entry Points.
CASES = {
    'local': ((8, 8), (1, 0)),
    'continued': ((8, 8), (1, 0)),
    'right': ((8, 8), (1, 0)),
    'left': ((8, 8), (-1, 0)),
    'top': ((8, 8), (0, -1)),
    'bottom': ((8, 8), (0, 1)),
    'rows': ((8, 8), (0, 1)),
    'diagonal': ((8, 8), (-1, -1)),
    'nested': ((2, 2, 2, 2, 2, 2), (-1, -1)),
    'walls': ((8, 8), (1, 1)),
    'dense': ((16, 16), (1, 1)),
    'jumps': ((16, 16), (1, 1)),
    'four': ((2, 2), (1, 1)),
    'sixteen': ((4, 4), (-1, -1)),
}


def tree(splits):
    if not splits:
        return {}
    return {'cells': [tree(splits[1:]) for _ in range(splits[0])]}


@gui(listen=())
def bars(input_value: int, width=0., height=0.):
    draw = imgui.get_window_draw_list()
    pitch = width / 12
    ink = ((.12, .65, .80), (.16, .78, .50), (.65, .43, .96), (1.3, .52, .17))[input_value % 4]
    for i in range(12):
        fraction = .15 + .8 * ((input_value * 13 + i * 7) % 19) / 18
        draw.add_rect_filled(i * pitch + 1, height * (1 - fraction), (i + 1) * pitch - 1, height - 1, ink)


@gui(listen=())
def chart(input_value: int, width=0., height=0.):
    for i in range(2):
        bars(input_value * 2 + i, key=i, left=i * width / 2, top=0., width=width / 2, height=height)


@gui(listen=())
def panel(input_value: int, width=0., height=0.):
    for i in range(2):
        chart(input_value * 2 + i, key=i, left=0., top=i * height / 2, width=width, height=height / 2)


@gui(listen=(), tint=(.04, .07, .10, 1.))
def tile(input_value: dict):
    panel(input_value['id'])


class Surface:
    """Immediate acknowledgements keep the pointer path independent of compositor timing."""
    def __init__(self, renderer, splits, rows_first, view=tile):
        self.renderer = renderer
        self.view = view
        self.impl = SimpleNamespace()
        self.bounds = BOUNDS
        self.tree = tree(splits)
        self.tree['axis'] = 'y' if rows_first else 'x'
        self.host = _GuiWindow()
        self.cache = self.host.cache

    def request_frame(self):
        pass

    def prototype_snapshot(self):
        return self.bounds, tuple((0, size) for size in SCREEN), 'feed', 1, ((), ())

    def prototype_commit(self, pairs):
        self.bounds = pairs

    def applied_origin(self, axis):
        return self.bounds['xy'.index(axis)][0]

    def frame(self, pointer, down):
        # The absolute sample drives travel even when the near corner of the window moves.
        io = imgui.get_io()
        io.mouse_pos = tuple(p - a for p, (a, _) in zip(pointer, self.bounds))
        io.mouse_down[1] = down
        self.impl.drag_mouse_pos = pointer
        Melty.root_fill = (*(b - a for a, b in self.bounds), 0.)
        before = self.cache.executor.runs
        GL.glFinish()
        start = perf_counter_ns()
        Melty.event_handler.begin_frame()
        imgui.new_frame()
        imgui.set_next_window_position(0, 0)
        imgui.set_next_window_size(*SCREEN)
        imgui.begin('Tiles', flags=imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE |
                    imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_SCROLLBAR | imgui.WINDOW_NO_SAVED_SETTINGS)
        imgui.set_cursor_screen_pos((0., 0.))
        draw = imgui.get_window_draw_list()
        draw.push_clip_rect(0, 0, *SCREEN, False)
        self.host.solve_native(self)
        self.host.draw(self, draw_tiles, {'value': self.tree, 'views': self.view})
        draw.pop_clip_rect()
        imgui.end()
        imgui.render()
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        self.renderer.render(imgui.get_draw_data())
        submitted = perf_counter_ns()
        GL.glFinish()
        finished = perf_counter_ns()
        windows = self.cache.graph.windows()
        assert not windows, [self.cache.invocations[n][0] for n in windows]
        assert not self.cache.doubled, self.cache.doubled
        root, = self.cache.root_ids
        return {'cpu_us': (submitted - start) / 1000, 'finished_us': (finished - start) / 1000,
                'runs': self.cache.executor.runs - before, 'tiles_ran': self.cache.executor.ran_since(root, before)}

    def settle(self, pointer, down):
        # The frame after confirming a size edit can still deliver a hover change to a hosted item.
        self.frame(pointer, down)
        sample = self.frame(pointer, down)
        if self.view is not tile and sample['runs']:
            sample = self.frame(pointer, down)
        assert not sample['runs'], (pointer, sample)
        return sample

    def apps(self, count):
        if self.view is tile:
            return []
        apps = [b.state.app for b in self.cache.bindings.values() if hasattr(b.state, 'app')]
        assert len(apps) == len(set(apps)) == count
        for app in apps:
            assert app.ready and app.namespace['st'].apps, app.error
        return apps

    def cells(self):
        hand, = self.cache.geometry.tiles.values()
        return hand.cells.copy()

    def check_sizes(self, split):
        owner, = self.cache.root_ids
        layout = self.cache.geometry.layouts[owner, 'xy'.index(split['axis']), split['id']]
        assert split['sizes'] == layout.sizes()
        for child in split['cells']:
            if 'cells' in child:
                self.check_sizes(child)

    def close(self):
        self.host.close()


def pixels():
    return bytes(GL.glReadPixels(0, 0, *SCREEN, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE))


def size(rect):
    left, top, right, bottom = rect
    return right - left, bottom - top


def phase(previous, travel, slack, limit):
    """Classify the furthest pressure reached within this frame, including on reversal."""
    extent = [max(abs(a), abs(b)) for a, b in zip(previous, travel)]
    if any(d > end for d, end in zip(extent, limit)):
        return 'opposite'
    if any(d > end - gap for d, end, gap in zip(extent, limit, MARGIN)):
        return 'window'
    if any(d >= free for d, free in zip(extent, slack)):
        return 'collision'
    return 'local'


def check_peak(name, side, direction, bounds, cells):
    contacts = [sum(size(box)[i] + 2 * GAP == MINS[i] for box in cells.values()) for i in range(2)]
    if name == 'walls':
        assert bounds == tuple((0, n) for n in SCREEN), bounds
    elif name in ('local', 'continued'):
        assert contacts == [0, 0] and bounds == BOUNDS
    else:
        for i, sign in enumerate(direction):
            if sign:
                edge = int(sign > 0)
                assert bounds[i][edge] - BOUNDS[i][edge] == sign * MARGIN[i] / 2, (name, bounds)
                assert contacts[i] >= side // 2, (name, contacts)
    return contacts


def measure(renderer, name, steps, view=tile):
    splits, direction = CASES[name]
    side = prod(splits[::2])
    spans = [size // side for size in SIZE]
    press = [gap + size // 2 + (span // 5 if sign < 0 else -span // 4)
             for gap, size, span, sign in zip(MARGIN, SIZE, spans, direction)]
    slack = [span - minimum for span, minimum in zip(spans, MINS)]
    # Each neighbour gives up its slack before the push reaches the window.
    limit = [free * (side // 2) + gap for free, gap in zip(slack, MARGIN)]
    push = [sign * (end - gap // 2) for sign, end, gap in zip(direction, limit, MARGIN)]
    distance = push
    if name in ('local', 'continued'):
        distance = [slack[0] / 2, 0]
    elif name == 'walls':
        # At the far display wall further travel moves the near edge of the active tile.
        distance = [2 * end - free for end, free in zip(limit, slack)]
    jumps = name == 'jumps'
    if not jumps:
        steps = min(steps, int(max(map(abs, distance))))  # every frame moves at least one pixel

    def point(fraction, path=distance):
        return tuple(round(p + d * fraction) for p, d in zip(press, path))

    with closing(Surface(renderer, splits, name == 'rows', view)) as surface:
        frame, geometry = surface.frame, surface.cache.geometry
        # Independent cases can start at the same coordinates. Advance past double-click time.
        io = imgui.get_io()
        io.delta_time = io.mouse_double_click_time + .01
        mount = frame(press, False)
        io.delta_time = 1 / 120
        idle = surface.settle(press, False)
        original = surface.cells()
        assert len(original) == prod(splits)
        views = len(surface.cache.records)
        apps = surface.apps(len(original))
        assert views == 1 + (2 if apps else 8) * len(original), views
        frame(press, True)
        gesture = geometry.gesture
        assert gesture and gesture['button'] == 1
        targets = gesture['targets']
        start = [a + n // 2 for a, n in zip(MARGIN, SIZE)]
        opposite = []
        for axis, graph in enumerate(geometry.axes):
            moving, other, _ = targets[axis]
            assert graph.position(moving) == start[axis], (name, press, axis)
            opposite.append(graph.position(other))
        # Warm the collision and window paths. Only "continued" carries the last
        # size edit straight into the timed moves without a stationary sample.
        initial = None if apps else pixels()
        for fraction in (.25, .5, 1., .5, 0.):
            at = point(fraction, push)
            frame(at, True)
            if fraction == 1. and not apps and surface.bounds != BOUNDS:
                # Any split proportions are valid. Moving the origin must leave
                # the same fills and hit areas as drawing at the new size.
                image, hits = pixels(), surface.cells()
                owner, = surface.cache.root_ids
                surface.cache.invalidate_id(owner)
                frame(at, True)
                assert pixels() == image and surface.cells() == hits, name
        if name != 'continued':
            surface.settle(press, True)
        assert surface.cells() == original and surface.bounds == BOUNDS
        if apps:
            # The first layout settles hosted scrollbars. Hover and fades can still
            # change pixels at identical bounds, so compare the actual app extents.
            initial = pixels()
            extents = [app.extent() for app in apps]
        else:
            assert pixels() == initial
        samples = []
        draws = sum(app.runs for app in apps)
        previous = original
        previous_travel = (0, 0)
        for step in range(1, steps * 2 + 1):
            fraction = step % 2 if jumps else min(step, 2 * steps - step) / steps
            pointer = point(fraction)
            sample = frame(pointer, True)
            assert geometry.gesture is gesture
            travel = [p - a for p, a in zip(pointer, press)]
            for axis, graph in enumerate(geometry.axes):
                moving, other, _ = targets[axis]
                overflow = max(0, travel[axis] - limit[axis])
                assert graph.position(moving) == start[axis] + travel[axis] - overflow, (name, step, travel)
                assert graph.position(other) == opposite[axis] - overflow, (name, step, travel)
            cells = surface.cells()
            resized = sum(size(box) != size(previous[key]) for key, box in cells.items())
            assert resized, (name, step)
            if apps:
                total = sum(app.runs for app in apps)
                sample['app_draws'] = total - draws
                draws = total
            sample.update(travel=travel, resized_tiles=resized, bounds=surface.bounds,
                          phase=phase(previous_travel, travel, slack, limit))
            samples.append(sample)
            previous, previous_travel = cells, travel
            if step == (1 if jumps else steps):
                peak = surface.bounds
                assert pixels() != initial
                contacts = check_peak(name, side, direction, peak, cells)
        assert previous == original and surface.bounds == BOUNDS
        if apps:
            assert [app.extent() for app in apps] == extents
            assert all(app.ready and app.runs == app.namespace['st'].count for app in apps)
            assert all(s['app_draws'] > 0 for s in samples)
        else:
            assert pixels() == initial

        # Release with a last move, so the owner must write new sizes to the tree.
        release = frame(point(.75), False)
        assert geometry.gesture is None
        committed = surface.cells()
        assert committed != original
        surface.check_sizes(surface.tree)
        surface.settle(point(.75), False)
        assert surface.cells() == committed

        cpu = summary([sample['cpu_us'] for sample in samples])
        finished = summary([sample['finished_us'] for sample in samples])
        del cpu['samples_us'], finished['samples_us']
        runs = [s['runs'] for s in samples]
        return {'case': name, 'tiles': len(original), 'views': views, 'splits': splits,
                'axis': surface.tree['axis'], 'press': press, 'frames': len(samples),
                'cpu': cpu, 'finished': finished, 'at_minimum': contacts,
                'over_120hz_budget': sum(s['cpu_us'] > 1e6 / 120 for s in samples),
                'median_runs': median(runs), 'max_runs': max(runs), 'peak_bounds': peak,
                'tree_redraws': sum(s['tiles_ran'] for s in samples),
                'apps': len(apps), 'median_app_draws': median(s.get('app_draws', 0) for s in samples),
                'mount': mount, 'idle': idle, 'release': release, 'samples': samples}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--steps', type=int, default=24, help='frames in each direction')
    parser.add_argument('--cases', nargs='+', choices=CASES, default=list(CASES))
    parser.add_argument('--entry-points', type=Path, nargs='?', const=Path.home() / 'Desktop/entry-points/main.py',
                        help='use the wrapped Entry Points app in every tile, optionally supply main.py')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.steps < 1:
        parser.error('--steps must be positive')
    if args.entry_points:
        from gui_tiles_entry_points import entry_points
        if not args.entry_points.is_file():
            parser.error(f'Entry Points not found at {args.entry_points}. Pass --entry-points /path/to/main.py')
        workload = entry_points(args.entry_points)
    else:
        workload = nullcontext(tile)
    window, renderer = _ensure_gl_context()
    glfw.set_window_size(window, *SCREEN)
    glfw.poll_events()
    assert all(actual >= required for actual, required in zip(glfw.get_framebuffer_size(window), SCREEN))
    GL.glViewport(0, 0, *SCREEN)
    io = imgui.get_io()
    io.display_size = SCREEN
    io.ini_file_name = None
    Toggles.Rust.auto_cache = True
    Toggles.developer_mode = True
    results = []
    try:
        with workload as view:
            for name in args.cases:
                row = measure(renderer, name, args.steps, view)
                results.append(row)
                print(f'{name:9} {row["views"]:4} views  CPU {row["cpu"]["median_ms"]:6.2f} ms  '
                      f'p95 {row["cpu"]["p95_ms"]:6.2f}  finished {row["finished"]["median_ms"]:6.2f}  '
                      f'runs {row["median_runs"]:4.0f}/{row["max_runs"]:4}  '
                      f'tree {row["tree_redraws"]:2}/{len(row["samples"])}'
                      + (f'  app draws {row["median_app_draws"]:4.0f}' if row['apps'] else ''), flush=True)
        report = {'renderer': GL.glGetString(GL.GL_RENDERER).decode(), 'steps': args.steps,
                  'screen': SCREEN, 'initial_bounds': BOUNDS, 'results': results}
        report['workload'] = 'entry_points' if args.entry_points else 'charts'
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + '\n')
    finally:
        renderer.shutdown()
        imgui.destroy_context(imgui.get_current_context())
        glfw.destroy_window(window)
        glfw.terminate()


if __name__ == '__main__':
    main()
