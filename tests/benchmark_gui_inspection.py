"""What `meltygui.inspection_gui` costs: .venv/bin/python tests/benchmark_gui_inspection.py

One parent with 512 children under the hidden test host (a reserved desktop, isolated XDG
folders). Every row is timed with no view registered and with one, frame-interleaved, so the
difference is the registration's:

    idle        nothing changes: the frame of an app at rest
    pointer     the pointer moves over the children every frame
    redraw      every view is invalidated every frame (the 512 view worst case)

and with the view registered, what a right click costs:

    open        the frame of the release: the click's reading of the code and the first run of the
                menu and the pane (`click` alone is the reading: `Inputs` of the views on the way out)
    read        every key of the open inputs read once
    solve       a derived number written (the tape, the splice of the field, the live class)
    literal     a literal of the call written (the splice, the `def` compiled and swapped)

CPU submission time under the host, median ms. `--json-out` keeps the numbers.
"""
import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter_ns

APP = '''
import meltygui
from meltygui import gui, imgui, save
from meltygui.rust import draw_any

COUNT = 512


@save(to_code=True)
class Look:
    gain = 36.0


@gui(width=None, height=None)
def popover(input_value: dict):
    return draw_any(input_value, expand=1, width=None, height=None)


def boost(gain):
    return gain * 1.5 + 4.0


@gui(height=1)
def cell(input_value: int, level: float = 0.0, shade: float = 0.5, width=0.0):
    imgui.get_window_draw_list().add_rect_filled(0, 0, width * level / 100, 1, (shade, shade, shade))


@gui(height=COUNT)
def panel(input_value: int, width=0.0):
    for at in range(input_value):
        cell(at, key=at, level=boost(Look.gain), shade=0.25, left=0.0, top=float(at), width=width)


@gui
def root():
    panel(COUNT)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frames', type=int, default=400)
    parser.add_argument('--opens', type=int, default=60)
    parser.add_argument('--json-out', type=Path)
    args = parser.parse_args()
    from editor_host import Host
    from meltygui.core.input import context_menu as menus
    from meltygui.core.input import inspection
    from meltygui.model.inputs_model import Inputs
    from meltygui.model.source_file_model import flush
    import meltygui.core.windowing.window_constants as glfw

    folder = Path(tempfile.mkdtemp(prefix='inspection-bench-'))
    path = folder / 'inspection_bench_app.py'
    path.write_text(APP)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = sys.modules[path.stem] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    host = [None]

    def app():
        module.root()
        if host[0] is not None and host[0].cache.imgui_input.menu is not None:
            menus.show(host[0].cache, 0)

    host[0] = made = Host(app)
    cache = made.cache
    for _ in range(4):
        made.frame()
    assert len(cache.records) == module.COUNT + 2, len(cache.records)
    results = {'views': len(cache.records)}

    def timed(step):
        start = perf_counter_ns()
        step()
        return (perf_counter_ns() - start) / 1e6

    def register(on):
        inspection.inspection_gui(module.popover if on else None)

    def everything():
        for node in cache.records:
            cache.graph.invalidate_node(node)

    rows = {
        'idle': lambda at: made.frame((300.0, 100.0)),
        'pointer': lambda at: made.frame((300.0, 20.0 + at * 3 % 400)),
        'redraw': lambda at: (everything(), made.frame((300.0, 100.0))),
    }
    print(f'{len(cache.records)} views, median ms a frame (no view registered / registered)')
    for name, step in rows.items():
        times = {False: [], True: []}
        for flip in (0, 1):                 # each on the even and on the odd frames: the order is no part of it
            for at in range(args.frames + 40):
                on = (at + flip) % 2 == 1
                register(on)
                took = timed(lambda: step(at))
                if at >= 40:
                    times[on].append(took)
        results[name] = {'off': median(times[False]), 'on': median(times[True])}
        print(f'{name:8} {results[name]["off"]:.4f} / {results[name]["on"]:.4f}')

    register(True)
    at = (300.0, 200.0)
    hit = cache.imgui_input.hit(at)
    made.frame(at)
    opens, clicks, firsts, closes = [], [], [], []
    for _ in range(args.opens):
        clicks.append(timed(lambda: Inputs(cache, hit)) + timed(lambda: Inputs(cache, cache.graph.parent(hit))))
        made.io.mouse_down[1] = True
        made.frame(at)
        made.io.mouse_down[1] = False
        opens.append(timed(lambda: made.frame(at)))          # the release: click, then the menu and the pane run
        firsts.append(timed(lambda: made.frame(at)))
        assert cache.imgui_input.menu is not None
        closes.append(timed(lambda: made.frame(at, keys=[(glfw.KEY_ESCAPE, 0), (glfw.KEY_ESCAPE, 0)])))
        made.frame(at)
        made.frame(at)
        assert cache.imgui_input.menu is None
    results['open'] = {'click': median(clicks), 'release frame': median(opens), 'next frame': median(firsts),
                       'close frame': median(closes)}
    print('open     ' + ', '.join(f'{name} {value:.4f}' for name, value in results['open'].items()))

    inputs = Inputs(cache, hit)
    reads, solves, literals = [], [], []
    for at in range(args.opens):
        reads.append(timed(lambda: [inputs[key] for key in inputs]))
        solves.append(timed(lambda: inputs.__setitem__('level', 58.0 + at % 7)))
        literals.append(timed(lambda: inputs.__setitem__('shade', 0.25 + (at % 5) * 0.0625)))
    flush()
    results['read'] = median(reads)
    results['solve'] = median(solves)
    results['literal'] = median(literals)
    print(f'read     {results["read"]:.4f} ({len(inputs)} keys: {list(inputs)})')
    print(f'solve    {results["solve"]:.4f}')
    print(f'literal  {results["literal"]:.4f}')
    register(False)
    made.close()
    if args.json_out:
        args.json_out.write_text(json.dumps(results, indent=1))


if __name__ == '__main__':
    main()
