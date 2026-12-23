"""Independent panes. Enter each where its content is drawn."""
from meltygui import columns, gui, imgui, rows
from column_content import panel
from meltygui.rust import draw_tabs
from point_pair import draw_cloud, draw_motion, helix


COUNTS = (1, 2, 3, 4, 5)
CLOUDS = tuple(helix(i - 3) for i in COUNTS)


@gui(listen=())
def starter():
    sidebar, canvas = columns(220, ..., padding=0)
    with sidebar:
        panel("Sidebar")
    with canvas:
        panel("Canvas")


@gui(listen=())
def spans():
    left, center, right = columns(166, ..., 148, padding=0)
    with left:
        panel("Layers")
    with center:
        canvas, log = rows(..., 124, padding=0)
        with canvas:
            panel("Canvas")
        with log:
            panel("Log")
    with right:
        panel("Properties")


@gui(listen=())
def mixed():
    files, editor, inspector = columns(
        180, ..., 144, mins=(100, 180, 144), maxes=(320, None, 144), padding=0
    )
    with files:
        panel("Files")
    with editor:
        panel("Editor")
    with inspector:
        panel("Inspector")


@gui(listen=())
def dynamic(count=3, draw_state=None):
    tools, body = rows(2, fixed=(36, None), padding=0)
    with tools:
        _, draw_state.count = draw_tabs(count, options=COUNTS, height=32)
    with body:
        for i, col in enumerate(columns(draw_state.count)):
            with col:
                draw_cloud(CLOUDS[i], key=i)


@gui(listen=())
def pair(before: dict, after: dict):
    left, right = columns(2, padding=0)
    with left:
        _, _, a = draw_cloud(before, return_extras=True)
    with right:
        _, _, b = draw_cloud(after, return_extras=True)
    draw_motion(a, b, left=0., top=0.)


@gui(listen=())
def five():
    for i, col in enumerate(columns(5, padding=8)):
        with col:
            imgui.text(str(i))


@gui(listen=())
def nested():
    left, right = columns(220, ..., mins=(100, 160), maxes=(380, None), padding=8)
    with left:
        panel("Sidebar")
    with right:
        header, body = rows(2, fixed=(54, None), mins=(54, 90), padding=8)
        with header:
            panel("Header")
        with body:
            panel("Body")
