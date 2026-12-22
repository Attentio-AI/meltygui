"""Render output survives replay and takes the graph's current clips."""
from editor_host import Host
from meltygui import Source, gui
from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.rendering.render_output import Box, Output, visible
from meltygui.core.rendering.retained_gui_prototype import RetainedGui
from meltygui.rust import draw_any, draw_editor, draw_int


def test_replay_projects_old_output_through_new_viewport():
    cache = RetainedGui(graphics=False)

    @cache.gui(width=120, height=80)
    def item(input_value, cache=None):
        cache.publish(object())

    @cache.gui(width=100, height=60, scroll=True)
    def viewport(input_value):
        item(42, left=0, top=10)

    def render():
        with cache.frame():
            viewport(None, left=5, top=7)
            return tuple(visible(cache, 200, 200))

    try:
        parent, before = render()
        runs = cache.executor.runs
        cache.states[parent.node].scroll_offset = (0, 20)
        _, after = render()
        assert before.clip == Box(5, 17, 105, 67)
        assert after.clip == Box(5, 7, 105, 67) and after.origin == (5, -3)
        assert before.output is after.output and runs == cache.executor.runs
        with cache.frame():
            pass
        assert not cache.outputs
    finally:
        cache.close()


def scene(left, right):
    output = Output()

    def frame():
        left()
        right()
        output.draw(_window.get().cache, 800, 600)

    return Host(frame), output


def paths(host):
    return next(host.cache.outputs[n] for n in host.cache.layers if host.cache.records[n][2].__name__ == 'draw_links')


def test_middle_click_opens_the_actual_field_at_the_link():
    data = {'width': 12, 'height': 12}

    @gui
    def dimensions(input_value: dict):
        draw_int(input_value['height'])
        draw_int(input_value['width'])

    host, output = scene(lambda: draw_any(data, left=0, top=100, width=300, height=300),
                         lambda: dimensions(data, left=500, top=100, width=300, height=300))
    try:
        links = {link.label: link for link in paths(host)}
        assert links['height'].a.mid > links['width'].a.mid
        assert links['height'].b.mid < links['width'].b.mid
        target = links['width'].path[6]
        host.frame(target)
        host.io.mouse_down[2] = True
        host.frame(target)
        host.io.mouse_down[2] = False
        host.frame(target)
        assert output.consumer.probe.path == ('width',)
        node = host.cache.focus.stack[-1].node
        x, y, w, h = host.cache.window_rect(node)
        assert x < target[0] < x + w and target[1] < y < target[1] + 25
        host.frame((x + 20, y + 43), True)
        host.frame((x + 60, y + 43), True)
        host.frame((x + 60, y + 43), False)
        assert data['width'] != 12 and data['height'] == 12
    finally:
        host.close()


def test_two_equal_values_on_one_line_and_shift_trace():
    source = Source('A = {"gain": 12, "bias": 12}\n', 'same.py')
    host, output = scene(lambda: draw_editor(source, left=0, top=0, width=390, height=240),
                         lambda: draw_any(source, expand=2, left=400, top=0, width=390, height=240))
    try:
        gain, bias = sorted(paths(host), key=lambda link: link.a.x)
        assert gain.label == 'A.gain' and bias.label == 'A.bias'
        assert gain.a.mid == bias.a.mid and gain.b.mid < bias.b.mid
        assert gain.path[0][1] != bias.a.mid
        host.io.key_shift = True
        host.frame((bias.b.x + 8, bias.b.mid))
        active, stack, _ = output.consumer.trace
        assert active.key == bias.key and stack[-1].path == ('A', 'bias')
        host.io.key_shift = False
        host.frame((10, 160))
        assert output.consumer.trace is None
    finally:
        host.io.key_shift = False
        host.close()
        source.close()


def test_diff_updates_on_resize_edit_and_replay():
    a = Source('x = 12\ny = 12\nz = 12\n', 'a.py')
    b = Source('x = 13\ny = 12\nz = 12\n', 'b.py')
    position = [400]
    host, output = scene(lambda: draw_editor(a, name='a', left=0, top=10, width=360, height=290),
                         lambda: draw_editor(b, name='b', left=position[0], top=10, width=300, height=290))
    try:
        original, = paths(host)
        assert original.label == 'Changed'
        position[0] += 70
        host.frame(resizing=True)
        moved, = paths(host)
        assert moved.b.x == original.b.x + 70 and moved.a == original.a
        host.frame()
        runs = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == runs
        assert all(v.node not in host.cache.layers for v in output.last)
        b.splice(5, 6, '2')
        host.frame()
        assert paths(host) == ()
    finally:
        host.close()
        a.close()
        b.close()
