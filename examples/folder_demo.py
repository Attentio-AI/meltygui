"""Drag a quantity or the target. The order and its total follow the same data.

    ~/Desktop/meltygui/.venv/bin/python folder_demo.py
"""
from meltygui import Folder, columns, gui, imgui, os_window, save
from meltygui.rust import draw_any, draw_button, draw_int

PARTS = {
    'Bearings': 6, 'Spacers': 18, 'Motors': 1, 'Belts': 3, 'Pulleys': 8,
    'Washers': 24, 'Springs': 9, 'Gears': 5, 'Switches': 10, 'Fans': 2,
}


@save
class Stock:
    parts = Folder(PARTS)
    target = 10


@Stock.parts.files
def order(parts, target):
    return {name: target - count for name, count in parts.items() if count < target}


@gui
def inventory(input_value: Folder):
    reset, _ = draw_button('Reset stock', width=None)
    if reset:
        input_value.update(PARTS)
    imgui.same_line()
    imgui.text(f'{sum(input_value.values())} in stock')
    changed, _ = draw_any(input_value)
    return changed or reset, input_value


@gui
def restock(input_value: int):
    imgui.text('Restock to')
    imgui.same_line()
    edited, target = draw_int(input_value, width=80)
    missing = order[target]
    imgui.same_line()
    imgui.text(f'Order {sum(missing.values())} units' if missing else 'Fully stocked')
    draw_any(missing, editable=False)
    return edited, target


@os_window
def workshop(split: list):
    with columns(('Stock', 'Order'), sizes=split or None, padding=8, mins=280) as panes:
        with panes.cell('Stock'):
            inventory(Stock.parts)
        with panes.cell('Order'):
            _, Stock.target = restock(Stock.target)
        split[:] = panes.sizes()
