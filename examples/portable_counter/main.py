"""A counter that runs unchanged on the desktop and in the iOS host: plain ImGui in a @glfw_window.

    .venv/bin/python examples/portable_counter/main.py
"""
import sys
from pathlib import Path

from meltygui import glfw_window, imgui, save

# Levers: logical pixels.
PAD = 12.0
BUTTON = 56.0       # the + button, square: a comfortable touch target

# Where the count is kept: beside this file on the desktop. A fresh iOS install keeps its sources
# in the read-only bundle, so there it goes in the app's own container.
STORE = Path.home() / 'Library/Application Support/melty-portable-counter/Counter.pkl' if sys.platform == 'ios' else None


@save(STORE)
class Counter:
    count = 0


@glfw_window(name='Portable counter', app_id='melty-portable-counter')
def main():
    left, top = imgui.get_cursor_screen_pos()
    imgui.set_cursor_screen_pos((left + PAD, top + PAD))
    if imgui.button('+', BUTTON, BUTTON):
        Counter.count += 1
    imgui.same_line(spacing=PAD)
    imgui.text(f'{Counter.count}')
