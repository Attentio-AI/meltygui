"""Try the Source side of derivatives on a disposable copy of app and bar."""
import ast
from pathlib import Path

from meltygui import Adam, Expression, Source, columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_any, draw_button, draw_editor, draw_tabs


def app():
    some_value = 200.0
    some_value_two = 0.5
    return bar(some_value, some_value_two)


def bar(scale, gain):
    width = scale * gain * gain
    return width


def bindings(document):
    """In place of automatic discovery, supply the two sites and the pure calculation."""
    first, second, _ = ast.parse(document.text).body[0].body
    scale = Source(document, first.value)
    gain = Source(document, second.value)
    width = Expression(bar, gain=gain, scale=scale)
    fields = dict(width=width, scale=scale, gain=gain, some_value=scale, some_value_two=gain)
    return {'Deepest': Source(fields), 'Adam': Source(fields, optimizer=Adam)}


@save
class Settings:
    strategy = 'Deepest'


@gui(height=52)
def preview(input_value: float, width=None):
    x, y = imgui.get_cursor_screen_pos()
    end = x + max(0, min(width, input_value))
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(x, y, x + width, y + 16, (0.07, 0.09, 0.12), 4)
    draw.add_rect_filled(x, y, end, y + 16, (0.2, 0.7, 0.8), 4)
    imgui.dummy(width, 20)
    imgui.text(f'{input_value:g} px')


@gui
def targets(input_value: str):
    changed, strategy = draw_tabs(input_value, options=('Deepest', 'Adam'), height=None)
    source = choices[strategy]
    preview(source.width)
    if draw_button('100 px', width=None)[0]:
        source.width = 100
    imgui.same_line()
    if draw_button('225 px', width=None)[0]:
        source.width = 225
    imgui.same_line()
    if draw_button('Reset', width=None)[0]:
        source.scale = 200.0
        source.gain = 0.5
    return changed, strategy


if __name__ == '__main__':
    scratch = Path(__file__).resolve().parents[1] / '.venv' / 'width_example.py'
    document = Source(scratch)
    if not document.text:
        document.text = Source(app).text + '\n' + Source(bar).text
    choices = bindings(document)

    @os_window
    def source_bindings():
        controls, code = columns(440, ..., mins=(402, 280))
        with controls:
            actions, properties = rows(132, ..., mins=(125, 120))
            with actions:
                _, Settings.strategy = targets(Settings.strategy)
            with properties:
                draw_any(choices[Settings.strategy])
        with code:
            draw_editor(document, editable=False, fold_defaults=False)
