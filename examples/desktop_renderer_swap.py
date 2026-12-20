"""Toggle Swap renderer and edit the same count inline or in Preview."""
from meltygui import gui, imgui, os_window, style

SIZE = {'width': 300, 'height': 170}
BAR = (.30, .62, .95)


@gui(height=None)
def digits(count: int = 3, name='', runs=0, draw_state=None):
    draw_state.runs = runs + 1
    imgui.text(f'digits   {name}   run {runs + 1}')
    imgui.text(f'Count   {count}')
    if imgui.button('Add one'):
        return True, count + 1


@gui(height=None)
def bars(count: int = 3, name='', runs=0, draw_state=None):
    draw_state.runs = runs + 1
    imgui.text(f'bars   {name}   run {runs + 1}')
    x, y = imgui.get_cursor_screen_pos()
    paint = imgui.get_window_draw_list()
    for at in range(min(count, 18)):
        paint.add_rect_filled(x + at * 14, y, x + at * 14 + 10, y + 24, BAR, 2.)
    imgui.dummy(min(max(count, 1), 18) * 14, 24)
    imgui.text(f'Count   {count}')
    if imgui.button('Remove one'):
        return True, count - 1


SWAP = style(inside={digits: style(view=bars)})
TYPED = style(inside={int: style(view=bars, font_size=4)})
PLAIN = style()


@os_window(name='Desktop renderer swap', app_id='meltygui-desktop-renderer-swap', width=340, height=260)
def app(count=3, swap=False, typed=False, draw_state=None):
    for label, field, value in (('Swap renderer', 'swap', swap), ('Swap by type', 'typed', typed)):
        changed, value = imgui.checkbox(label, value)
        if changed:
            setattr(draw_state, field, value)
    show = imgui.button('Show Preview')
    with TYPED if draw_state.typed else SWAP if draw_state.swap else PLAIN:
        changed, value = digits(count, name='Inline')
        if changed:
            draw_state.count = count = value
        changed, value = digits(count, key='preview', name='Preview', os_window=True,
                                initial=SIZE, open_requested=show)
        if changed:
            draw_state.count = value
