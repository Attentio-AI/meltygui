"""Private A2 inputs. The launcher makes a writable copy for each layout."""
from meltygui import save


@save(to_code=True)
class Look:
    color = (0.07, 0.32, 0.46)
    independent = (0.07, 0.32, 0.46)
    gap = 8.0
    separate = 8.0
    scale = 1.0
    k = 1.0


def shared():
    return Look.gap


def stack():
    import meltygui_imgui as imgui
    imgui.button("April", 210, 32)
    imgui.dummy(1, max(0.0, shared() * Look.scale))
    imgui.button("May", 210, 32)
    imgui.dummy(1, max(0.0, shared() * Look.scale))
    imgui.button("June", 210, 32)
    imgui.dummy(1, Look.separate)
    imgui.button("July", 210, 32)
