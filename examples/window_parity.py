"""Run .venv/bin/python examples/window_parity.py and change the amount in either window."""
from meltygui import gui, imgui, os_window, style
from meltygui.rust import draw_button


@gui(height=None)
def amount(obj):
    less, _ = draw_button('Subtract', width=100, height=38)
    imgui.same_line()
    more, _ = draw_button('Add', width=78, height=38)
    imgui.same_line()
    reset, _ = draw_button('Reset', width=86, height=38)
    old = obj.get('amount', 42)
    value = 42 if reset else old + int(more) - int(less)
    if value != old:
        obj['amount'] = value
    imgui.text(f'Amount    {value}')
    return value != old, obj


@gui(height=None)
def field(label, value=0, obj=None):
    imgui.text(f'{label} at start    {value}')
    imgui.text(f'{label} now    {(obj or {}).get("amount", value)}')


@gui
def counter(count: int = 8):
    plus, _ = draw_button('Add one', width=104, height=38)
    imgui.same_line()
    reset, _ = draw_button('Reset', width=86, height=38)
    value = 8 if reset else count + int(plus)
    imgui.text(f'Count    {value}')
    return value != count, value


@os_window(name='Window parity', width=370, height=356, app_id='meltygui-window-parity')
def comparison(model: dict, margin=4, draw_state=None):
    spacing, _ = draw_button('Spacing', width=90, height=32)
    if spacing:
        draw_state.margin = margin = {4: 8, 8: 0, 0: 4}[margin]
    imgui.same_line()
    imgui.text(f'{margin} px')
    imgui.same_line()
    reopen, _ = draw_button('Show windows', width=145, height=32)
    with style(margin=margin):
        amount(model)
        field('Amount', 42, model)
        size = dict(width=340, height=164)
        amount(model, os_window=True, name='Edit amount', initial=size, open_requested=reopen)
        field('Amount', 42, model, os_window=True, name='Read amount', initial=size, open_requested=reopen)
        _, count = counter(os_window=True, name='Local counter', initial=size, open_requested=reopen)
        imgui.text(f'Local counter    {count if count is not None else "..."}')
