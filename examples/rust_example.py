"""Retained @gui laboratories: layout by default, command replay and owned windows with --retained.

    .venv/bin/python examples/rust_example.py [--retained]
"""
import sys

from meltygui import os_window
from meltygui.examples.retained_gui_demo import draw_retained_demo
from meltygui.examples.retained_layout_demo import draw_layout_demo

RETAINED = '--retained' in sys.argv


@os_window(name='Rust retained @gui' if RETAINED else 'Rust layout laboratory',
           app_id='meltygui-rust-cache' if RETAINED else 'meltygui-rust-layout',
           width=1300 if RETAINED else 1400, height=850 if RETAINED else 1000, use_cache=False, live=True)
def retained_app():
    return draw_retained_demo() if RETAINED else draw_layout_demo()
