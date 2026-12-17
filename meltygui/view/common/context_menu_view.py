"""The menu of `@context_menu` (core/input/context_menu.py): the options of the view that was right
clicked, then those of each view around it, a line between two views' options.

- `draw_context_menu`: the popup. The pointer or the arrows and Enter pick; a press outside or
  Escape closes it (the popup rules, core/input/focus.py).
- An option that is a dict of options is a submenu: the dropdown's list (`options`,
  choice_view.py), opened beside its row. Its keys, its chevron and its width are that view's.
- `call`: runs a picked option, and is where its arguments are found.
- `rows`, `extent`: the layout and the size of the menu.
- `inspect=`: the arguments of the clicked view (core/input/inspection.py). The view registered with
  `inspection_gui` draws them above the options, as a child of the menu: its controls take the
  pointer and the keyboard like any view's, and the menu is as large as it and the options need
  (`wanted`: the body writes it to the `Menu` and has whoever declares the menu do so again, so the
  popup has that size from the next frame on). The options are painted under what it measures in
  the same run (`shown`), so they never lie over its rows.
The levers are the constants below, and the menu's narrowest and widest in choice_view.py. The
colours are `look(tint)` of the value views (value_view.py).
"""
import inspect
import traceback

import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common import choice_view
from meltygui.view.common.choice_view import MORE, options
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box, box_row, look

TINT = SLATE                    # the tint the menu's colours are made from
GAP = 7.0                       # height of the line between two views' options
ROOM = 340.0                    # the width the inspection may take: the registered view wraps inside it


def rows(sections):
    """The menu's rows from the top, as (y, view, label, option), and its height. `sections` is
    [(view, {label: option})], an option a function or a dict of options (a submenu); a GAP
    separates two sections. A row is as high as the font on its background requires."""
    found = []
    y = 0.0
    line = box_row()
    for at, (node, options) in enumerate(sections):
        if at:
            y += GAP
        for label, action in options.items():
            found.append((y, node, label, action))
            y += line
    return found, y


def extent(sections, inspect=None):
    """(width, height) of the menu of `sections`: as wide as its widest section's list. With
    `inspect` it is the size to open at, a row for each argument: the view that draws them is
    measured in its first run (`draw_context_menu`)."""
    _, height = rows(sections)
    width = max((choice_view.extent(options)[0] for _, options in sections), default=0.0)
    if inspect:
        from meltygui.view.common.dict_view import pitch
        width, height = max(width, ROOM), height + GAP * bool(sections) + len(inspect) * pitch()
    return width, height


def row_at(found, y):
    """The index of the row at height `y`; -1 on the line between two sections or outside."""
    line = box_row()
    for at, (top, _, _, _) in enumerate(found):
        if top <= y < top + line:
            return at
    return -1


def call(action, cache, node):
    """Run a picked option for the view `node`. A function that takes nothing is just called. One
    that names parameters is given, by name: `draw_state` (the view's state), `cache`, and whatever
    else the view's state reads under that name, which is every parameter of the view, a value its
    caller passed included. A parameter the view does not have keeps its default, or is an error."""
    try:
        parameters = inspect.signature(action).parameters
    except (TypeError, ValueError):
        return action()                 # a builtin that keeps its signature to itself
    state = cache.states.get(node)      # None for the immediate root
    arguments = {}
    for name, parameter in parameters.items():
        if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
            continue
        if name == 'cache':
            arguments[name] = cache
        elif name == 'draw_state' and state is not None:
            arguments[name] = state
        else:
            try:
                arguments[name] = getattr(state, name)
            except AttributeError:
                if parameter.default is parameter.empty:
                    raise TypeError(f'{action.__name__}() asks for {name!r}, which the view of its menu does not have') from None
    return action(**arguments)


@gui(cursor=mouse_cursor.HAND, no_save=('index', 'inspect', 'wanted', 'shown'))
def draw_context_menu(input_value: list, index=None, inspect=None, wanted=None, shown=None, width=0.0, height=0.0,
                      draw_state=None, cache=None, event=None):
    """The menu of `input_value`, the sections [(view, {label: option})], innermost view first.
    A pick, here or in a submenu, runs its function for its view (`call`), then that view and the
    ones around it run again (the function may have changed what they show), and the menu closes.
    `inspect`: the arguments of the clicked view, drawn above the options by the registered view."""
    found, below = rows(input_value)
    if index is None:               # just opened: `index` is not saved, and nothing is selected yet
        index = -1
    # Where the options begin: under the inspection, as high as it was last measured (`shown`; before
    # that, what the menu's height leaves above the options). The pointer is read against that; the
    # rows are painted under what the inspection measures in this run.
    gap = GAP * bool(found)
    head = 0.0 if inspect is None else max(height - below, 0.0) if shown is None else shown + gap
    chosen = False                  # Enter or a press: the selected row is picked, or its submenu opens
    opened = False                  # Right, or the pointer came to the row: only its submenu opens
    # The keyboard. Asking for the keys is what gives the open menu the keyboard.
    for key, mods in event.keys():
        if not found:
            break
        if key == glfw.KEY_DOWN:
            index = (index + 1) % len(found)
        elif key == glfw.KEY_UP:
            index = (max(index, 0) - 1) % len(found)
        elif key in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER):
            chosen = True
        elif key == glfw.KEY_RIGHT:
            opened = True
    # The pointer: the row it moves over is selected, a press picks it.
    pressed = event.left_mouse_down()
    if pressed or event.mouse_moved():
        over = row_at(found, event.y - head)
        if over != index:
            opened = True
        index = over
    if pressed:
        chosen = True
    draw_state.index = index
    picked = False
    action = None
    owner = 0                       # the view whose option the selected row is
    if index >= 0:
        top, owner, _, option = found[index]
        if isinstance(option, dict):
            # The selected row's submenu, beside it: it returns the function picked in it, at any depth.
            # Another row selected: this call is not made, and it closes.
            across, down = choice_view.extent(option)
            picked, action = options(None, key=index, popup=chosen or opened, choices=option,
                                     left=width, top=head + top, width=across, height=down)
        elif chosen:
            picked = True
            action = option
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    box(draw_list, table, width, height)
    if inspect is not None:
        # The registered view, over the menu's box. As wide as the menu makes it (a view that wraps its
        # width inside a parent it also sizes would shrink with it); its height is its own: read where
        # the graph has it, and ask for a menu that fits (`context_menu.show`).
        from meltygui.core.input import context_menu
        across = max(ROOM, max((choice_view.extent(options)[0] for _, options in input_value), default=0.0))
        context_menu.INSPECT(inspect, name='inspection', left=0.0, top=0.0, width=across)
        graph, me = cache.graph, cache.current
        for node, (given, _) in cache.invocations.items():
            if given is inspect and graph.parent(node) == me:
                shown = draw_state.shown = graph.rect(node)[3]
                head = shown + gap
                draw_state.wanted = (across, head + below)
                menu = cache.imgui_input.menu
                if draw_state.wanted != (width, height) and menu is not None:
                    # It grew or shrank (a branch, an option added): the menu is declared again at this
                    # size, by the view it is a popup of or by the surface. Nothing else runs that view.
                    menu.width, menu.height = draw_state.wanted
                    if menu.node:
                        cache.wake_next(menu.node)
                    elif cache.request_frame:
                        cache.request_frame()
                break
    line = box_row()
    text_y = (line - imgui.core._box_text().y) * 0.5
    last = None
    for at, (y, node, _, _) in enumerate(found):
        y += head
        # A line above each section but the menu's first thing: under an inspection that is every section.
        if node != last and (last is not None or head):
            rule = y - GAP * 0.5
            draw_list.add_rect_filled(PAD, rule, width - PAD, rule + 1.0, table.dim, 0.0)
        last = node
        if at == index:
            draw_list.add_rect_filled(0.0, y, width, y + line, table.select, ROUND)
    more = width - PAD - imgui.core._box_text(MORE).x
    draw_list.push_clip_rect(0.0, 0.0, width - PAD, height, True)
    for y, _, label, option in found:
        draw_list.add_text(PAD, head + y + text_y, table.text, label)
        if isinstance(option, dict):
            draw_list.add_text(more, head + y + text_y, table.dim, MORE)
    draw_list.pop_clip_rect()
    if not picked:
        return
    cache.focus.close()             # the keyboard returns to whoever had it
    try:
        call(action, cache, owner)
    except Exception:
        traceback.print_exc()       # an option that fails is reported, and the app goes on
    # What the option changed in place is shown by the view it belongs to and the views around it.
    while owner:
        cache.invalidate_id(owner)
        owner = cache.graph.parent(owner)
