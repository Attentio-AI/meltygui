"""Drag the number, then click Set 200. The field and its caller should agree.
Each button below edits an omitted parameter. Check the count without clicking again.
"""
from meltygui import gui, imgui, os_window
from meltygui.rust import draw_button, draw_int


@gui(width=470, height=70)
def counters(page: int = 1, limit: int = 10, draw_state=None):
    imgui.text(f'Page  {page}         Limit  {limit}')
    imgui.set_cursor_pos_y(30)
    returned, _ = draw_button('Return page + 1', width=154, height=34)
    imgui.same_line()
    if draw_button('Write page + 1', width=153, height=34)[0]:
        draw_state.page = page + 1
    imgui.same_line()
    if draw_button('Write limit + 1', width=153, height=34)[0]:
        draw_state.limit = limit + 1
    if returned:
        return True, page + 1


@os_window(name='Live results', app_id='meltygui-live-result', width=498, height=184)
def live(number: int = 5, draw_state=None):
    if draw_button('Set 200', left=14, top=12, width=104, height=34)[0]:
        number = 200
    imgui.same_line()
    _, draw_state.number = draw_int(number, width=122, height=34)
    imgui.same_line(spacing=18)
    imgui.set_cursor_pos_y(imgui.get_cursor_pos_y() + 7)
    imgui.text(f'Caller  {draw_state.number}')
    counters(left=14, top=74)
