"""A custom view beside draw_any of the same dict: hover a control or a row.

    .venv/bin/python examples/links_stages.py

Each tab is one way ordinary code hands a value to a control. Blue joins the same datum, violet
joins a computed value to what it was computed from. `Reused name` shows the limit: a name written
twice in a function is not followed.
"""
from meltygui import columns, gui, imgui, os_window, rows
from meltygui.rust import draw_any, draw_bool, draw_float, draw_tabs

mix = {'master': 1.25, 'left': 1.25, 'right': 1.25, 'mute': False, 'solo': False,
       'voice': {'gain': 0.4, 'pan': -0.2}, 'music': {'gain': 0.4, 'pan': 0.2}}


@gui
def direct(input_value: dict):
    imgui.text('Master, left and right hold the same 1.25')
    a, input_value['master'] = draw_float(input_value['master'])
    b, input_value['left'] = draw_float(input_value['left'])
    c, input_value['right'] = draw_float(input_value['right'])
    imgui.text('Mute and solo are both False')
    d, input_value['mute'] = draw_bool(input_value['mute'])
    e, input_value['solo'] = draw_bool(input_value['solo'])
    imgui.text('Voice gain, two keys down')
    f, input_value['voice']['gain'] = draw_float(input_value['voice']['gain'])
    return a or b or c or d or e or f, input_value


@gui
def variable(input_value: dict):
    imgui.text('gain = input_value["voice"]["gain"]')
    voice = input_value['voice']
    gain = voice['gain']
    changed, voice['gain'] = draw_float(gain)
    return changed, input_value


@gui
def reused(input_value: dict):
    imgui.text('pan is written twice here: not followed')
    pan = input_value['music']['pan']
    changed, pan = draw_float(pan)
    input_value['music']['pan'] = pan
    return changed, input_value


def knob(label, value):
    imgui.text(label)
    return draw_float(value, name=label)


@gui
def function(input_value: dict):
    a, input_value['left'] = knob('Left, through knob(label, value)', input_value['left'])
    b, input_value['right'] = knob('Right, through knob(label, value)', input_value['right'])
    return a or b, input_value


@gui
def loop(input_value: dict):
    imgui.text('for name in ("master", "left", "right")')
    changed = False
    for name in ('master', 'left', 'right'):
        edited, input_value[name] = draw_float(input_value[name], key=name)
        changed = changed or edited
    return changed, input_value


@gui
def computed(input_value: dict):
    imgui.text('master * voice gain')
    draw_float(input_value['master'] * input_value['voice']['gain'], editable=False)
    imgui.text('left + right')
    draw_float(input_value['left'] + input_value['right'], editable=False, name='sum')
    return False, input_value


VIEWS = {'Direct': direct, 'Variable': variable, 'Reused name': reused, 'Function': function, 'Loop': loop,
         'Computed': computed}


@os_window(name='Link stages', app_id='meltygui-link-stages', width=1100, height=560)
def app(tab: str, split: list, draw_state=None):
    with rows(('tabs', 'body'), fixed=(46, None), padding=0) as frame:
        with frame.cell('tabs'):
            _, tab = draw_tabs(tab if tab in VIEWS else 'Direct', options=tuple(VIEWS), left=5, top=5, height=33)
            draw_state.tab = tab
        with frame.cell('body'):
            with columns(('code', 'values'), sizes=split or (520, None), padding=10) as panes:
                with panes.cell('code'):
                    VIEWS[tab](mix, name=tab)
                with panes.cell('values'):
                    draw_any(mix, expand=2)
                split[:] = panes.sizes()
