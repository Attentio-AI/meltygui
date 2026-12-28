"""Search your Hub conversations and open a recorded change to compare its edits."""
from meltygui import Hub, os_window
from meltygui.rust import draw_chat

hub = Hub()


@os_window
def conversations():
    draw_chat(hub)
