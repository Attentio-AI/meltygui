"""Reproducible native CPU benchmark: python tests/benchmark_gui_prototype.py.

Headless ImGui, the shared rust_gui_demo bodies, no texture cache or GPU timing.
"""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--rows', default='25,100,300')
    parser.add_argument('--frames', type=int, default=40)
    parser.add_argument('--warm', type=int, default=12)
    parser.add_argument('--json-out', type=Path)
    args = parser.parse_args()
    import meltygui_imgui as imgui
    from conftest import begin_frame, end_frame
    from meltygui.examples.rust_gui_demo import make_views, sample_data
    from functools import partial
    from native_gui_support import native_frame
    from meltygui.core.rendering.gui_prototype import _new_native, _bind_native

    begin_frame()
    end_frame()
    imgui.get_io().ini_file_name = None
    runtime = _new_native()
    native_counts = [0]
    native = make_views(partial(_bind_native, runtime), native_counts)
    print('Headless native benchmark (CPU wall time, cache off)')
    print('rows calls Rust_ms Rust_wrapper_us_per_call')
    results = []
    for rows in map(int, args.rows.split(',')):
        data = sample_data(rows)
        times, wrapper = [], []
        for frame in range(args.warm + args.frames):
            begin_frame()
            imgui.set_next_window_size(1000, 800)
            imgui.begin('comparison')
            native_counts[0] = 0
            with native_frame(runtime, width=420, mouse_pos=(-100, -100)):
                start = perf_counter_ns()
                changed, result = native['draw_collection'](data, name='Values')
                elapsed = (perf_counter_ns() - start) / 1e6
                stats = runtime.stats()
                if frame >= args.warm:
                    wrapper.append(stats['wrapper_us'] / stats['calls'])
            calls = native_counts[0]
            assert calls == 4 * rows + 2, (rows, calls)
            assert not changed and result is data
            imgui.end()
            end_frame()
            if frame >= args.warm:
                times.append(elapsed)
        new = median(times)
        print(f'{rows:4} {calls:5} {new:7.3f} {median(wrapper):10.3f}', flush=True)
        results.append({'rows': rows, 'calls': calls, 'rust_median_ms': new,
                        'rust_p95_ms': sorted(times)[int(.95*(args.frames-1))],
                        'rust_wrapper_us_per_call': median(wrapper), 'samples_ms': times})
    runtime.clear()
    if args.json_out:
        args.json_out.write_text(json.dumps({'frames': args.frames, 'warm': args.warm,
                                            'benchmark': 'native bodies, cache off, headless CPU',
                                            'results': results}, indent=2)+'\n')


if __name__ == '__main__':
    main()
