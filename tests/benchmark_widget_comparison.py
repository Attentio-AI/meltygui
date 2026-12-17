"""Run .venv/bin/python tests/benchmark_widget_comparison.py on a reserved desktop.

Compare the same calls in every checkout. A missing view is reported separately
from an idle or duplicate run. Widths are observations, including stock failures.
"""
from inspect import signature

from editor_host import Host

from examples.widget_comparison import BOUNDS, FIELDS, GROUPS, MODES, preview
from meltygui import rust


def measure(view, value, *args):
    def call():
        return view(value, *args, left=10.0, top=10.0, width=None, height=None)

    host = Host(call)
    try:
        host.frame()
        body = view.__gui_definition__[0]
        node, = [key for key, record in host.cache.records.items() if record[2] is body]
        width, height = host.cache.graph.rect(node)[2:]
        print(f"{view.__name__:18} {width:5.0f} x {height:.0f}")
    finally:
        host.close()


def check(group, large):
    host = Host(preview, input_value={}, group=group, large=large, width=800, height=460)
    try:
        executor = host.cache.executor
        duplicates = list(executor.end_frame() or ())
        for frame in range(10):
            if frame == 5:
                before = executor.runs
            host.frame()
            duplicates.extend(executor.end_frame() or ())
        idle = executor.runs - before
        print(f"{group:12} {'large' if large else 'default':8} idle {idle}  duplicates {len(duplicates)}")
        return not duplicates and not idle
    finally:
        host.close()


if __name__ == "__main__":
    for name in ("draw_text", "draw_float_slider", "draw_int_slider", "draw_progress",
                 "draw_radio", "draw_tabs", "draw_list"):
        print(name, "published" if name in rust.VIEWS else "missing")
    for field in (rust.draw_float, rust.draw_int):
        print(field.__name__, "bounded" if BOUNDS.keys() <= signature(field).parameters.keys() else "unbounded")

    measure(rust.draw_button, "Apply")
    for widget, initial in FIELDS.values():
        if widget is rust.draw_dropdown:
            measure(widget, initial, MODES)
        else:
            measure(widget, initial)

    results = [check(group, large) for group in GROUPS for large in (False, True)]
    if not all(results):
        raise SystemExit("Inspect idle and duplicate counts above")
