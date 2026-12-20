"""Run .venv/bin/python examples/window_parity.py and edit the count in either window."""
from meltygui import gui, imgui, os_window, style

model = {'count': 0}
size = {'width': 284, 'height': 152}


@gui(height=None)
def shared(data: dict):
    count = data['count']
    imgui.text(f'Shared count   {count}')
    down = imgui.button('Subtract', 104, 30)
    imgui.same_line()
    up = imgui.button('Add', 104, 30)
    if up or down:
        data['count'] = count + up - down
        return True, data


@gui
def field(label, value=0, data=None, name=''):
    imgui.text(name)
    imgui.text(f'{label}   {value}')
    imgui.text(f'Shared count   {data["count"]}')


@gui
def counter(count: int = 8):
    imgui.text(f'Local count   {count}')
    if imgui.button('Add one', 104, 30):
        return True, count + 1
    if imgui.button('Reset', 104, 30):
        return count != 8, 8


@os_window(name='Window parity', app_id='meltygui-window-parity-demo', width=312, height=226)
def app(spaced=True, reader=True, draw_state=None):
    def closed(surface):
        draw_state.reader = False

    changed, reader = imgui.checkbox('Shared reader', reader)
    if changed:
        draw_state.reader = reader
    changed, spaced = imgui.checkbox('Extra spacing', spaced)
    if changed:
        draw_state.spaced = spaced
    with style(margin=4 if spaced else 1):
        shared(model)
        shared(model, name='Shared editor', os_window=True, initial=size)
        if reader:
            field('Amount', 42, data=model, name='Shared reader', os_window=True,
                  initial=size, on_close=closed)
        _, local = counter(name='Local counter', os_window=True, initial=size)
        if local is not None:
            imgui.text(f'Local count   {local}')
