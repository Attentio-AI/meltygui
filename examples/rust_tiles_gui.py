"""Resizable rows and columns, directly in an OS window and in a Melty window."""
from meltygui import columns, gui, imgui, os_window, rows


@gui
def table_cell(label='', draw_state=None):
    imgui.text(label)
    imgui.text(f'{draw_state.width:.0f} x {draw_state.height:.0f}')


@gui
def table_grid():
    tints = {'A': (.16, .23, .29), 'B': (.18, .27, .24), 'C': (.28, .22, .18)}
    for name, column in zip(tints, columns(tints, mins=110)):
        with column:
            grid = rows((1, 2, 3), key=f'rows-{name}', mins=60, padding=6)
            for number, row in enumerate(grid, 1):
                with row:
                    table_cell(key=(name, number), label=f'{name}{number}', tint=tints[name])


@gui
def instructions(label=''):
    imgui.text(label)
    imgui.text('Drag dividers or right-drag a pane.')
    imgui.text('Double right-drag for top left.')


@gui(min_width=350, min_height=270, tint=(.10, .13, .16, 1.))
def table(label=''):
    heading, grid = rows(2, fixed=(76, None), mins=(76, 180), padding=6)
    with heading:
        instructions(label=label)
    with grid:
        table_grid()


@os_window(name="example main", width=1400, height=1000)
def example_app():
    with rows(1, padding=0)[0]:
        table(label='OS window table', key='native-table')
    table(label='Nested window table', key='nested-table', melty_window=True,
          initial={'left': 420, 'top': 240, 'width': 700, 'height': 460})
