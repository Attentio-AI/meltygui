from meltygui import columns, gui, imgui, os_window, save

from meltygui.rust import draw_button, draw_str

@gui(height=None)
def draw_search_box(input_value: str):
    """One line of search text with a Clear button. Returns (changed, query) on every keystroke."""
    clear, _ = draw_button('Clear', width=None, name='clear')
    imgui.same_line()
    _, query = draw_str(input_value, name='query')
    if clear:
        query = ''
    return query != input_value, query
