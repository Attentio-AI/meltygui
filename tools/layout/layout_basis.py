"""Run .venv/bin/python tools/layout/layout_basis.py to inspect automatic layout inputs."""
from layout_derivatives import row

from meltygui import imgui
from meltygui.core.styling.layout_basis import trace


def pair(a, b):
    with imgui.begin_group():
        imgui.dummy(40, a)
        imgui.same_line()
        imgui.dummy(40, b)
    imgui.dummy(100, 12)


def label(width, icon, threshold):
    remaining = width - icon
    if remaining > threshold:
        imgui.dummy(remaining, 24)


def card(padding, margin):
    imgui.dummy(100, padding + margin + 48)


def show(name, probe, bounds, measures=None):
    print(f"\n{name}   inputs {', '.join(probe.inputs)}")
    report = probe.explore(bounds, measures)
    for step in report.steps:
        point = " ".join(f"{k}={step.values[k]:g}" for k in bounds)
        print(f"  {point:16} geometry {len(step.geometry)}  with decisions {len(step.basis)}"
              f"  unknown {step.unknown}  nonlinear {step.nonsmooth}")
    last = report.steps[-1]
    print("  Representatives", ", ".join(last.basis) or "none")
    print("  Singular values", " ".join(f"{v:.4g}" for v in last.singular_values))
    for point in report.recapture:
        print("  Needs another submission", point)


def main():
    context = imgui.create_context()
    io = imgui.get_io()
    io.ini_file_name = None
    io.display_size = (640, 480)
    io.fonts.get_tex_data_as_rgba32()
    imgui.new_frame()
    imgui.begin("Layout")
    capture = imgui.DrawCapture("inputs")

    def record(draw, *args):
        capture.begin_view(360, 280, 0, 0, draw.__name__.encode())
        imgui.core._show_hierarchy(capture, True)
        try:
            return trace(draw, *args)
        finally:
            capture.end_view(True)

    try:
        siblings = record(pair, 96, 40)
        hidden = record(label, 80, 12, 100)
        duplicate = record(card, 8, 4)
        chat = record(row, .5, 80)
    finally:
        capture.close()
        imgui.end()
        imgui.render()
        imgui.destroy_context(context)

    show("Wrapping group", siblings, {"a": (0, 160)}, {"height": ((2, 1), (2, 3))})
    show("Hidden label", hidden, {"width": (60, 160)})
    show("Shared spacing", duplicate, {})
    show("Entry Points row", chat, {"part": (0, 1)})


if __name__ == "__main__":
    main()
