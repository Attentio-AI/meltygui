"""What `meltygui.inspection_gui` costs (core/input/inspection.py): nothing while no popover is
open, and what opening one costs. Run on a reserved agent desktop, isolated XDG directories:

    .venv/bin/python tests/benchmark_gui_inspection.py [--rows 512] [--frames 400]

The app is one parent with `--rows` child views whose argument goes through a helper. Rows, median
ms of a whole test-host frame (input pass, tree, flush; no present):

- idle: no input, nothing runs. Without an inspector, with one registered, with its popover open.
- parent: the parent's body runs again and declares every child (none of them runs).
  Plain, and traced while one child is inspected (every child call goes through the trace).
- open: the frame of the right release (the views get their bodies: the traced ones are parsed
  and compiled the first time, `cold`), and the frame after it (the traced run, the popover's first).
- close: the frame a press outside closes it in.
"""
import argparse
import importlib.util
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).parent))

APP = '''
import meltygui
from meltygui import gui, imgui, save
from meltygui.rust import draw_any


class Mix:
    gain = 36.0


def boost(gain):
    return gain * 1.5 + 4.0


@gui(width=None, height=None)
def popover(input_value: dict):
    return draw_any(input_value, expand=1, width=None, height=None)


@gui(width=300, height=1)
def row(input_value: int, level: float = 0.0):
    imgui.dummy(10, 1)


@gui(height=None)
def rows(input_value: int):
    for at in range(input_value):
        row(at, level=boost(Mix.gain), key=at)


@gui
def root(count=8):
    rows(count)
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--rows', type=int, default=512)
    parser.add_argument('--frames', type=int, default=400)
    options = parser.parse_args()
    from editor_host import Host
    from meltygui.core.input import context_menu
    import meltygui

    folder = Path(tempfile.mkdtemp(prefix='inspect-bench-'))
    path = folder / 'bench_app.py'
    path.write_text(APP)
    spec = importlib.util.spec_from_file_location('bench_app', path)
    app = sys.modules['bench_app'] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
    host = Host(app.root, width=600, height=options.rows + 40, count=options.rows)
    cache = host.cache
    for _ in range(30):
        host.frame()
    body = app.rows.__gui_definition__[0]
    parent = next(node for node, record in cache.records.items() if record[2] is body)
    children = [node for node in cache.records if cache.graph.parent(node) == parent]
    assert len(children) == options.rows, len(children)

    def timed(run, count):
        found = []
        for _ in range(count):
            start = perf_counter_ns()
            run()
            found.append((perf_counter_ns() - start) / 1e6)
        return median(found)

    def frame(*arguments):
        start = perf_counter_ns()
        host.frame(*arguments)
        return (perf_counter_ns() - start) / 1e6

    def again():
        cache.invalidate_id(parent)
        host.frame()

    def spot(node):
        x, y = cache.position(node)
        return x + 20.0, y + 0.5

    def right_click(at):
        """(ms of the release frame, ms of the frame after it)."""
        host.frame(at)
        host.io.mouse_down[1] = True
        host.frame(at)
        host.io.mouse_down[1] = False
        return frame(at), frame(at)

    def close():
        host.frame((590.0, options.rows + 30.0), True)
        spent = frame((590.0, options.rows + 30.0), False)
        host.frame()
        return spent

    rows = {}
    # Interleaved: without an inspector, with one registered and closed.
    without, registered = [], []
    for _ in range(5):
        context_menu.INSPECT.clear()
        without.append(timed(host.frame, options.frames))
        meltygui.inspection_gui(app.popover)
        registered.append(timed(host.frame, options.frames))
    rows['idle, no inspector'] = median(without)
    rows['idle, inspector registered'] = median(registered)
    plain = []
    for _ in range(5):
        context_menu.INSPECT.clear()
        plain.append(timed(again, options.frames // 8))
        meltygui.inspection_gui(app.popover)
        plain.append(timed(again, options.frames // 8))
    rows[f'parent runs, declares {options.rows} (no inspector / registered)'] = (median(plain[::2]), median(plain[1::2]))
    cold = right_click(spot(children[3]))
    assert cache.imgui_input.menu is not None and cache.imgui_input.menu.inspect.inputs, 'no popover opened'
    rows['open, cold: release frame, next frame'] = cold
    host.frame()
    rows['idle, popover open'] = timed(host.frame, options.frames)
    rows[f'parent runs traced, declares {options.rows}'] = timed(again, options.frames // 8)
    rows['close'] = close()
    assert cache.imgui_input.menu is None
    warm = [right_click(spot(children[5 + at])) + (close(),) for at in range(9)]
    rows['open, warm: release frame, next frame, close'] = tuple(median(column) for column in zip(*warm))
    rows[f'parent runs, declares {options.rows}, after closing'] = timed(again, options.frames // 8)
    for name, value in rows.items():
        shown = ', '.join(f'{item:.3f}' for item in value) if isinstance(value, tuple) else f'{value:.3f}'
        print(f'{name:58} {shown} ms')
    host.close()


if __name__ == '__main__':
    main()
