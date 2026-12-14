"""Infer a margin or a size change on the same panel as layout_calls.py."""
from layout_calls import panel

from meltygui import imgui
from meltygui.core.styling.layout_basis import prepare


def main():
    plan = prepare(panel, visual=True)
    rows = [{"id": name, "part": 1.} for name in "abc"]
    ctx = imgui.create_context()
    io = imgui.get_io()
    io.ini_file_name = None
    io.display_size = (640, 480)
    io.fonts.get_tex_data_as_rgba32()
    imgui.new_frame()
    imgui.begin("Inverse layout")
    capture = imgui.DrawCapture("panel")
    try:
        capture.begin_view(360, 350, 0, 0, b"panel")
        imgui.core._show_hierarchy(capture, True)
        try:
            probe = plan(rows)
        finally:
            capture.end_view(True)
    finally:
        capture.close()
        imgui.end()
        imgui.render()
        imgui.destroy_context(ctx)

    _, *faces = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"]
    print("Row    Requested change       Row-local offset before zoom")
    for row, target in zip(rows, faces, strict=True):
        for prop, amount in (("bottom", 15), ("height", 10)):
            solution = probe.solve(target, **{prop: amount})
            result = "no verified match"
            if solution:
                result = ", ".join(f"{k} {v:+g}" for k, v in solution.changes.items())
            print(f"{row['id']:7}{prop} {amount:+g} px          {result}")


if __name__ == "__main__":
    main()
