"""Check a stock presentation in a floating call with two sibling palettes."""
from meltygui import gui, os_window
from examples.color_pairs import INK, PAPER, blend, palette


@os_window(name="Floating proof", width=840, height=540, app_id="melty-test-float-pair")
def compare():
    palette(INK, name="ink", width=140., height=450., left=10., top=10.)
    palette(PAPER, name="paper", width=140., height=450., left=690., top=10.)
    blend(INK, PAPER, name="Mix", melty_window=True, movable=True, resizable=True,
          initial=dict(left=168., top=10., width=486., height=456.))
