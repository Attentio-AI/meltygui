"""Compare the running layout with its Python. Drag the horizontal split to see more code."""
from meltygui import Source, gui, os_window, rows
from meltygui.rust import draw_button, draw_editor, draw_tabs, draw_tiles
from meltygui.view.common.tiles_view import place

from column_cases import dynamic, five, mixed, nested, pair, spans, starter
from column_content import tile
from point_pair import helix


CASES = {'Start': starter, 'Spans': spans, 'Mixed': mixed, 'Nested': nested, 'Dynamic': dynamic,
         'Five': five, 'Tiles': place, 'Pair': pair}
TABS = tuple(CASES)
BEFORE, AFTER = helix(0), helix(1.25)
SCOPES = {}
SNIPPETS = {}


@gui
def implementation(input_value: str):
    view = CASES[input_value]
    if view not in SCOPES:
        SCOPES[view] = Source(view)
    text = SCOPES[view].text
    if text:
        if view not in SNIPPETS or SNIPPETS[view].text != text:
            SNIPPETS[view] = Source(text, f'{view.__name__}.py')
        draw_editor(SNIPPETS[view], key=input_value, editable=False, fold_defaults=False,
                    complete=False, widgets=False, line_numbers=False, errors=(), imports=())


@gui
def toolbar(input_value: dict, width=0.):
    button = min(92., width * .3)
    changed, input_value['tab'] = draw_tabs(input_value.get('tab', 'Start'), options=TABS,
                                            width=width-button-6, height=32)
    code = input_value.get('code', True)
    pressed, _ = draw_button('Code ' + ('▾' if code else '▸'), name='code',
                             left=width-button, top=0., width=button, height=32)
    if pressed:
        input_value['code'] = not code
    return changed or pressed, input_value


if __name__ == '__main__':
    @os_window
    def columns_and_rows(tree: dict, settings: dict):
        code = settings.get('code', True)
        if code:
            frame = rows(36, ..., 314, fixed=(36, None, None), mins=(36, 144, 64), padding=0)
        else:
            frame = rows(2, fixed=(36, None), mins=(36, 144), padding=0)
        with frame[0]:
            toolbar(settings)
        view = CASES[settings['tab']]
        with frame[1]:
            if view is pair:
                pair(BEFORE, AFTER)
            elif view is place:
                if not tree:
                    tree['cells'] = [{}, {'cells': [{}, {}]}]
                draw_tiles(tree, views=tile)
            else:
                view()
        if code:
            with frame[2]:
                implementation(settings['tab'])
