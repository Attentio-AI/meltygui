"""What `inspection_gui` costs: nothing while no menu is open, and what opening one takes.

    .venv/bin/python tests/benchmark_gui_inspection.py --output /tmp/inspection.json
    .venv/bin/python tests/benchmark_gui_inspection.py --redraw --trees 5:4,2:512 --hot --frames 600 --output /tmp/redraw.json

Run on a reserved agent desktop with isolated XDG directories. The app is examples/inspect_inputs.py's
shape, written to a temp folder (a write lands there). Rows, median ms over `--frames` frames:

- idle: frames with the pointer at rest, with and without a registered view (interleaved hosts).
- hover: the pointer moving over the channels (the router's test of `context_menu.WATCH` runs here).
- open cold / warm: the frame of the right button's release for the first menu of the process (the
  file is read, the functions on the path are parsed, the helper is traced) and for later ones.
- watching: frames with the menu open and nothing moving, and one where the inspected view runs.
- write: the frame of one write through the dict (a class field, and a literal with its recompile).

`--redraw` runs tests/benchmark_gui_redraw.py unchanged with a view registered first: the @gui
benchmark with an inspector in the process.
"""
import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter_ns

APP = '''from meltygui import context_menu, gui, imgui
from meltygui.rust import draw_any, draw_button


class Mix:
    gain = 36.0
    monitor = 36.0
    accent = (0.12, 0.66, 0.52)


@gui(width=None, height=None)
def draw_inputs(input_value: dict):
    return draw_any(input_value, expand=1, width=None, height=None)


def boost(gain):
    return gain * 1.5 + 4.0


@context_menu({"Solo": lambda input_value: None})
@gui(height=50)
def channel(input_value: str, level: float = 0.0, accent: tuple = (), width=0.0):
    paint = imgui.get_window_draw_list()
    paint.add_rect_filled(12, 32, 12 + (width - 24) * level / 100, 38, accent, 3)


@context_menu({"Listen to all": lambda: None})
@gui(height=None)
def channels(input_value: str):
    channel("Keys", level=Mix.gain, accent=Mix.accent)
    channel("Lead", level=boost(Mix.gain), accent=Mix.accent)
    channel("Monitor", level=Mix.monitor, accent=(0.96, 0.5, 0.22))


@gui(width=520, height=380)
def mixer(input_value=None):
    channels("solo")
    draw_button("Clear solo", width=150, height=34)


def root(cache):
    from meltygui.core.input import context_menu as menus
    mixer()
    if cache.imgui_input.menu is not None:
        menus.show(cache, 0)
'''


def load(folder, name):
    path = Path(folder) / f'{name}.py'
    path.write_text(APP)
    spec = importlib.util.spec_from_file_location(name, path)
    module = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def timed(host, *arguments, **named):
    start = perf_counter_ns()
    host.frame(*arguments, **named)
    return (perf_counter_ns() - start) / 1e6


def mid(values):
    return round(median(values), 4)


def measure(frames):
    from editor_host import Host
    from meltygui.core.input import context_menu as menus
    folder = tempfile.mkdtemp(prefix='inspection-bench-')
    app = load(folder, 'inspection_bench_app')
    box = []
    host = Host(lambda: box and app.root(box[0].cache))
    box.append(host)
    for _ in range(30):
        host.frame((-100.0, -100.0))
    cache = host.cache
    body = app.channel.__gui_definition__[0]
    lead = [node for node, record in cache.records.items() if record[2] is body][1]
    x, y = cache.position(lead)
    spot = (x + 30.0, y + 20.0)
    rows = {}

    def idle(key):
        rows[key + ' idle'] = mid([timed(host, (-100.0, -100.0)) for _ in range(frames)])
        rows[key + ' hover'] = mid([timed(host, (40.0 + at % 200, 20.0 + at % 90)) for at in range(frames)])

    def right(at):
        host.frame(at)
        host.io.mouse_down[1] = True
        host.frame(at)
        host.io.mouse_down[1] = False
        opened = timed(host, at)                # the release: the click, the path runs again, the menu's first run
        settle = timed(host, at)                # the menu at its measured size
        return opened, settle

    def shut():
        host.frame((-100.0, -100.0), True)
        host.frame((-100.0, -100.0), False)
        host.frame((-100.0, -100.0))
        assert cache.imgui_input.menu is None

    # Without a registered view (as the app is before `inspection_gui`), then with one: three rounds each way.
    plain, registered = [], []
    for _ in range(3):
        menus.INSPECT = None
        idle('without')
        plain.append((rows['without idle'], rows['without hover']))
        menus.INSPECT = app.draw_inputs
        idle('registered')
        registered.append((rows['registered idle'], rows['registered hover']))
    for key, found in (('without', plain), ('registered', registered)):
        rows[key + ' idle'], rows[key + ' hover'] = mid([a for a, _ in found]), mid([b for _, b in found])
    menus.INSPECT = None
    opened, settle = right(spot)
    rows['options only open'], rows['options only settle'] = round(opened, 4), round(settle, 4)
    shut()
    menus.INSPECT = app.draw_inputs
    opened, settle = right(spot)
    rows['open cold'], rows['open cold settle'] = round(opened, 4), round(settle, 4)
    assert list(cache.imgui_input.menu.inspection.shown)[:2] == ['input_value', 'level']
    shut()
    warm = []
    for _ in range(20):
        warm.append(right(spot))
        shut()
    rows['open warm'], rows['open warm settle'] = mid([a for a, _ in warm]), mid([b for _, b in warm])
    plain = []
    menus.INSPECT = None
    for _ in range(20):
        plain.append(right(spot))
        shut()
    rows['options only open warm'] = mid([a for a, _ in plain])
    menus.INSPECT = app.draw_inputs
    right(spot)
    shown = cache.imgui_input.menu.inspection.shown
    rows['watching idle'] = mid([timed(host, spot) for _ in range(frames)])
    taken = []
    for _ in range(50):
        cache.graph.invalidate_node(lead)
        taken.append(timed(host, spot))
    rows['watching, the view runs'] = mid(taken)
    shut()
    plain = []
    for _ in range(50):
        cache.graph.invalidate_node(lead)
        plain.append(timed(host, (-100.0, -100.0)))
    rows['closed, the view runs'] = mid(plain)
    right(spot)
    shown = cache.imgui_input.menu.inspection.shown
    field, literal = [], []
    for at in range(30):
        start = perf_counter_ns()
        shown['level'] = 58.0 + at
        field.append((perf_counter_ns() - start) / 1e6)
        host.frame(spot)
        host.frame(spot)
    rows['write a solved field'] = mid(field)
    shut()
    monitor = [node for node, record in cache.records.items() if record[2] is body][2]
    x, y = cache.position(monitor)
    right((x + 30.0, y + 20.0))
    shown = cache.imgui_input.menu.inspection.shown
    for at in range(30):
        start = perf_counter_ns()
        shown['accent'] = (0.1 + at / 100, 0.2, 0.3)
        literal.append((perf_counter_ns() - start) / 1e6)
        host.frame(spot)
        host.frame(spot)
    rows['write a literal'] = mid(literal)
    host.close()
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--frames', type=int, default=600)
    parser.add_argument('--redraw', action='store_true', help='run benchmark_gui_redraw.py with a view registered')
    parser.add_argument('--output', type=Path, required=True)
    args, rest = parser.parse_known_args()
    sys.path.insert(0, str(Path(__file__).parent))
    if args.redraw:
        from meltygui import gui
        from meltygui.core.input.inspection import inspection_gui
        from meltygui.rust import draw_any

        @gui(width=None, height=None)
        def draw_inputs(input_value: dict):
            return draw_any(input_value, expand=1, width=None, height=None)

        inspection_gui(draw_inputs)
        import benchmark_gui_redraw
        sys.argv = [sys.argv[0], *rest, '--frames', str(args.frames), '--output', str(args.output)]
        return benchmark_gui_redraw.main()
    rows = measure(args.frames)
    for key, value in rows.items():
        print(f'{key:28s} {value:9.4f} ms')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2) + '\n')


if __name__ == '__main__':
    main()
