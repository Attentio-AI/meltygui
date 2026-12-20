"""Chips for a list of names: press a chip to remove it, the button refills the list.

    .venv/bin/python examples/chips_demo.py
"""
from meltygui import os_window
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.chips_view import draw_chips

NAMES = ('run-001', 'run-002', 'baseline', 'lr-sweep-3e-4', 'warmup-long', 'ablation-no-norm', 'final')
shortlist = list(NAMES)


@os_window(name='Chips', app_id='meltygui-chips-demo', width=420, height=240, use_cache=False)
def chips_app(cache=None):
    draw_chips(shortlist)
    pressed, _ = draw_button('Refill', width=None)
    if pressed:
        shortlist[:] = NAMES
        cache.invalidate(shortlist)     # changed in place, outside the view that shows it

