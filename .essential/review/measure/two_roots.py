"""Two new views using only the public state that response reads."""
from examples.local_response import response, text
from meltygui import LiveDict, gui, imgui, os_window


def square(x):
    return tuple(v*v for v in x)


@gui(no_save=('marks',))
def inputs(input_value: tuple, marks: LiveDict, width, height, event):
    event.mouse_moved()
    points = [(width-24, height*.25), (width-24, height*.75)]
    for i, (x, y) in enumerate(points):
        text(x-50, y, str(input_value[i]))
    marks["plot"] = points, int(event.y > height/2) if event.is_hovered() else None


@gui(no_save=('marks',))
def outputs(input_value: tuple, marks: LiveDict, width, height, event):
    event.mouse_moved()
    points = [(24, height*.75), (24, height*.25)]
    for i, (x, y) in enumerate(points):
        text(x+50, y, str(input_value[i]))
    marks["plot"] = points, int(event.y < height/2) if event.is_hovered() else None


@os_window(name="Two roots", width=735, height=272, app_id="meltygui-square-interrogation")
def root():
    response((-2., 2.), square, inputs, outputs)
