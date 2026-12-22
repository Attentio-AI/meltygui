"""Run .venv/bin/python examples/window_parity.py and edit either counter."""
from contextlib import nullcontext

from meltygui import gui, imgui, os_window, style
from meltygui.rust import draw_button, draw_int


@gui(height=None)
def field(label, value=0):
    imgui.text(label)
    imgui.text(str(value))


@gui(height=None)
def read(model):
    imgui.text(f"Shared count   {model['count']}")


@gui
def edit(model):
    changed, model['count'] = draw_int(model['count'])
    return changed, model


@gui
def counter(count: int = 8):
    return draw_int(count)


@os_window(name="Window parity", app_id="window-parity", width=360, height=320)
def app(model: dict, spaced: bool = True, draw_state=None):
    model.setdefault('count', 0)
    show, _ = draw_button("Show windows", width=None)
    imgui.same_line()
    if draw_button("Remove margin" if spaced else "Add margin")[0]:
        draw_state.spaced = spaced = not spaced
    window = dict(os_window=True, open_requested=show, initial=dict(width=280, height=150))
    with style(margin=4) if spaced else nullcontext():
        field("Amount", 42)
        field("Amount", 42, name="Amount", **window)
    read(model)
    edit(model, height=30)
    edit(model, name="Edit shared", **window)
    read(model, name="Shared count", **window)
    _, count = counter(name="Local counter", **window)
    imgui.text(f"Local counter   {count if count is not None else '...'}")
