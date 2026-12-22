"""Run examples/reading_together.py with a per-frame log, for a person or an agent driving it.

    .venv/bin/python tests/probe_reading_together.py [log.jsonl] [--apart] [--long]

One JSON line per frame, written where the frame is presented: the wheel, the reading position,
and for each editor its scroll, whether that is where the position put it, how often its body
has run, and whether the rows it declared cover what is on screen. Microseconds: `cost` is all
of `together`, `read` the reading position alone, `write` moving the panes, `knot` the button's
view call (the first question to the graph after the panes moved). A frame with no
line is a frame that did not happen: idle shows as silence.

`--long` swaps the sample for a 3 000 line pair. A number written to `<log>.jolt` is added to the next frame's wheel steps, all in that one
frame: `echo -100 > log.jsonl.jolt` is a hundred steps down at once.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "examples"))

import scroll_sample  # noqa: E402

if "--long" in sys.argv:
    def long():
        """3 000 lines with a 400 line insertion, a 300 line deletion and a small change every 97 lines."""
        old = [f"value_{at:04} = {at * 7 % 1000}" if at % 40 else f"\ndef block_{at:04}(x):\n    return x + {at}\n"
               for at in range(3000)]
        old = "\n".join(old).split("\n")
        new = [line.replace("=", "= 1 +", 1) if at % 97 == 5 else line for at, line in enumerate(old)]
        new[600:600] = [f"inserted_{at:03} = {at}" for at in range(400)]
        del new[2200:2500]
        return "\n".join(old) + "\n", "\n".join(new) + "\n"
    scroll_sample.revisions = long

import reading_together as demo  # noqa: E402
from edit_path import offsets  # noqa: E402
from meltygui import imgui  # noqa: E402

target = next((word for word in sys.argv[1:] if not word.startswith("--")), "/tmp/reading-together-probe.jsonl")
log, jolt = open(target, "w", buffering=1), Path(target + ".jolt")
inner, reading, scroll = demo.together, demo.reading, demo.Side.scroll
inner_frame, inner_knot = reading.frame, demo.draw_button
frame = {"number": 0, "read": 0, "write": 0}
reading.tied = "--apart" not in sys.argv       # start untied: what the editors do by themselves


def read(*arguments, **named):
    start = time.perf_counter()
    try:
        return inner_frame(*arguments, **named)
    finally:
        frame["read"] = round((time.perf_counter() - start) * 1e6)


def write(side, offset):
    start = time.perf_counter()
    scroll.fset(side, offset)
    frame["write"] += round((time.perf_counter() - start) * 1e6)


def knot(*arguments, **named):
    start = time.perf_counter()
    try:
        return inner_knot(*arguments, **named)
    finally:
        frame["knot"] = round((time.perf_counter() - start) * 1e6)


def process(cache):
    inner_process = cache.imgui_input.process

    def jolted(io, resizing=False):
        if jolt.exists():
            io.mouse_wheel += float(jolt.read_text())
            jolt.unlink()
        return inner_process(io, resizing)
    return jolted


def presented(cache, present):
    def line(origin):
        sides = {ed.source: demo.Side(cache, node, ed) for node, ed in cache.editors.items() if ed.pane is not None}
        panes = [sides[source] for source in frame["sources"] if source in sides]
        aims = [pane.scroll for pane in panes]
        if reading.tied and reading.focuses and len(panes) == 2:
            for pane, focus in zip(panes, reading.focuses):
                pane.focus = focus
            aims = offsets(demo.route(panes[0].ed.doc, panes[0].ed.doc.version, panes[1].ed.doc, panes[1].ed.doc.version),
                           panes, reading.progress)
        row = dict(frame=frame["number"], at=round(time.perf_counter(), 4), wheel=frame["wheel"], cost=frame["cost"],
                   read=frame["read"], write=frame["write"], knot=frame.get("knot", 0), progress=round(reading.progress, 3), tied=reading.tied,
                   panes=[])
        for pane, aim in zip(panes, aims):
            ed = pane.ed
            low, high = int(pane.scroll // ed.lh), int((pane.scroll + pane.height) // ed.lh)
            row["panes"].append(dict(scroll=pane.scroll, aimed=aim == pane.scroll, height=pane.height,
                                     runs=cache.graph.info(pane.node)["executions"], version=ed.doc.version,
                                     covered=ed.held[0] <= low and min(high, ed.rows.count - 1) <= ed.held[1]))
        log.write(json.dumps(row) + "\n")
        return present(origin)
    return line


def together(cache, reading, old, new):
    if getattr(cache, "probed", None) is None:
        cache.probed = True
        cache.present = presented(cache, cache.present)
        cache.imgui_input.process = process(cache)
    frame.update(number=frame["number"] + 1, wheel=imgui.get_io().mouse_wheel, sources=(old, new), read=0, write=0)
    start = time.perf_counter()
    inner(cache, reading, old, new)
    frame["cost"] = round((time.perf_counter() - start) * 1e6)


demo.together, reading.frame, demo.Side.scroll = together, read, property(scroll.fget, write)
demo.draw_button = knot
