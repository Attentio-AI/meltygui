"""Feel relative styling: pick a preset, drag its fields, watch nested views follow.

    .venv/bin/python examples/style_playground.py

Each preset is a class inside `Playground`; its fields are style offsets relative to what the
views wrote (font_size and weight in points and weight steps, background as RGBA added, radius
and margin in pixels). Add a preset by adding a class and naming it in PRESETS. `Layer` is the
second style stacked on top. Everything persists in Playground.pkl beside this file.
"""
from meltygui import columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_bool, draw_button, draw_dropdown, draw_float, draw_str, style_editor

PRESETS = ('Compact', 'Glow', 'Dusk')
TABS = ('Collection', 'Cards')
PANEL = (0.11, 0.13, 0.16, 1.0)       # pane backgrounds
CARD = (0.16, 0.19, 0.24, 1.0)        # card fill: the preset's background is added to this
PICKED = (0.10, 0.18, 0.28, 0.0)      # added to a selected preset or tab button
GAP = 8.0


@save
class Playground:
    preset = 'Compact'
    layered = False
    bypass = False
    tab = 'Collection'

    class Compact:                    # tight and small: less of everything
        font_size = -3
        weight = 0
        background = (-0.04, -0.04, -0.04, 0.0)
        radius = -4
        margin = (-2, -2, -2, -2)

    class Glow:                       # big, bold and luminous: HDR values above 1 are kept
        font_size = 3
        weight = 300
        background = (0.05, 0.35, 0.65, 0.0)
        radius = 10
        margin = (6, 4, 6, 4)

    class Dusk:                       # warm, light and soft
        font_size = 1
        weight = -100
        background = (0.30, 0.05, 0.10, 0.0)
        radius = 4
        margin = (3, 6, 3, 6)

    class Layer:                      # stacked on top of any preset when layered
        font_size = 1
        weight = 0
        background = (0.0, 0.0, 0.0, -0.3)
        radius = 2
        margin = (2, 2, 2, 2)


SAMPLE = {
    'model': {'name': 'encoder', 'layers': 12, 'dropout': 0.1,
              'heads': {'attention': {'count': 8, 'width': 64}, 'mlp': [512, 2048, 512]}},
    'optimizer': {'kind': 'adam', 'lr': 3e-4, 'betas': [0.9, 0.999]},
    'tags': ['vision', 'draft'],
}


def look():
    """The style the preview draws under: the preset, the layer on top, or nothing when bypassed."""
    if Playground.bypass:
        return style(), style()
    second = style(Playground.Layer) if Playground.layered else style()
    return style(getattr(Playground, Playground.preset)), second


def pick(label, current, choices):
    """A row of buttons for one choice; the current one is tinted."""
    for index, choice in enumerate(choices):
        if index:
            imgui.same_line()
        with style(background=PICKED if choice == current else (0, 0, 0, 0)):
            pressed, _ = draw_button(choice, key=(label, choice), width=None)
        if pressed:
            current = choice
    return current


@gui(tint=PANEL, scroll=True)
def inspector(input_value: dict):
    """Edits Playground; returning the shared `look` as changed wakes the preview that reads it."""
    imgui.text('Preset')
    chosen = pick('preset', Playground.preset, PRESETS)
    changed = chosen != Playground.preset
    Playground.preset = chosen
    imgui.dummy(0.0, GAP)
    imgui.text('Second layer')
    imgui.same_line(130)
    a, Playground.layered = draw_bool(Playground.layered, editable=True, width=62)
    imgui.text('Bypass styling')
    imgui.same_line(130)
    b, Playground.bypass = draw_bool(Playground.bypass, editable=True, width=62)
    imgui.dummy(0.0, GAP)
    reset, _ = draw_button('Reset preset', width=None)
    if reset:
        for name, value in DEFAULTS[Playground.preset].items():
            setattr(getattr(Playground, Playground.preset), name, value)
    imgui.dummy(0.0, GAP)
    imgui.text(Playground.preset)
    c, _ = style_editor(getattr(Playground, Playground.preset), key=Playground.preset)  # draw_any over the class fields
    d = False
    if Playground.layered:
        imgui.dummy(0.0, GAP)
        imgui.text('Layer')
        d, _ = style_editor(Playground.Layer, key='layer')
    if changed or a or b or c or d or reset:
        input_value['signature'] = signature()
        return True, input_value
    return False, input_value


@gui(tint=CARD, width=1e8, height=None)
def card(input_value: dict):
    imgui.text(input_value['title'])
    a, input_value['label'] = draw_str(input_value['label'], editable=True)
    b, input_value['amount'] = draw_float(input_value['amount'], editable=True)
    c, input_value['on'] = draw_bool(input_value['on'], editable=True)
    d, input_value['mode'] = draw_dropdown(input_value['mode'], choices=['Fast', 'Even', 'Slow'])
    pressed, _ = draw_button(f'Clicked {input_value["clicks"]}', width=None)
    if pressed:
        input_value['clicks'] += 1
    return a or b or c or d or pressed, input_value


CARDS = [{'title': title, 'label': label, 'amount': amount, 'on': on, 'mode': 'Even', 'clicks': 0}
         for title, label, amount, on in (('Training', 'run 14', 0.25, True),
                                          ('Export', 'weights.pt', 1.5, False),
                                          ('Preview', 'slice z', -0.75, True))]


def signature():
    """Everything the look depends on. Cached views below a style don't rerun when the style
    changes (a framework gap), so the preview keys its views on this to redraw them."""
    fields = lambda cls: [getattr(cls, name) for name in DEFAULTS[cls.__name__]]
    return repr((Playground.preset, Playground.layered, Playground.bypass,
                 fields(getattr(Playground, Playground.preset)), fields(Playground.Layer)))


@gui(tint=PANEL)
def preview(input_value: dict):
    Playground.tab = pick('tab', Playground.tab, TABS)
    imgui.dummy(0.0, GAP)
    base, second = look()
    with base, second:
        if Playground.tab == 'Collection':
            draw_any(SAMPLE, key=f'sample {input_value["signature"]}', expand=3, width=1e8, height=1e8)
        else:
            for index, data in enumerate(CARDS):
                card(data, key=f'{index} {input_value["signature"]}')
                imgui.dummy(0.0, GAP)


# Reset goes back to the values written in the class body, not the saved edits.
def _written():
    import ast, inspect
    tree = ast.parse(inspect.getsource(Playground))
    found = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name in PRESETS + ('Layer',):
            found[node.name] = {item.targets[0].id: ast.literal_eval(item.value)
                                for item in node.body if isinstance(item, ast.Assign)}
    return found


DEFAULTS = _written()


LOOK = {'signature': signature()}    # shared by both panes: the inspector's edits wake the preview


@os_window
def style_playground():
    with columns(('inspector', 'preview'), sizes=[340, 640], padding=GAP) as panes:
        with panes.cell('inspector'):
            inspector(LOOK)
        with panes.cell('preview'):
            preview(LOOK)

