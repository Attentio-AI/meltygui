"""The popup of an inspection (core/input/inspection.py): the view registered with
`meltygui.inspection_gui`, handed the inspected view's inputs, and at the pointer the menu of the
click (the inputs open under it: core/input/inspection.py, `GAP`).

This view takes no value: it reads the dict of the inspection it is the popup of, so the only
views of that dict are the registered one and what it calls.
The menu is `draw_context_menu`, as a popup of this one: a press in the inputs closes the menu and
keeps them, a pick closes both (context_menu_view.py).
"""
from meltygui.core.input import context_menu as menus
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.context_menu_view import draw_context_menu



@gui(width=None, height=None)
def inspection_popup(cache=None, event=None):
    menu = cache.imgui_input.menu
    inspection = menu.inspect if menu is not None else None
    if inspection is None or cache.graph.parent(cache.current) != inspection.node:
        return
    inspection.host = cache.current
    menus.INSPECT[0](inspection.inputs)
    if not menu.sections or inspection.menu_done:
        # Asking for the keys keeps the keyboard in the popup when a press leaves a field for a
        # control that takes none (a number, then a colour): a popup the keyboard leaves closes
        # (core/input/focus.py). Not while the menu is up: that one has the keyboard, and would close.
        event.keys()
        return
    # Where `place` put it (core/input/inspection.py), wherever this popup itself was fitted in.
    here, there = cache.position(cache.current), cache.position(inspection.node)
    _, _, state = draw_context_menu(menu.sections, name='context menu', popup=inspection.menu_fresh,
                                    return_extras=True, left=menu.left - (here[0] - there[0]),
                                    top=menu.top - (here[1] - there[1]), width=menu.width, height=menu.height)
    inspection.menu_fresh = False
    if state is None:
        inspection.menu_done = True
        event.keys()
