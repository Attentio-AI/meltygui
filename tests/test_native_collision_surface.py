"""A right drag through a real, OS-decorated @os_window with fixed native bounds.

The divider of `columns` follows the hand to its limits and back while the OS
window ("walls": no native adjustment) neither moves nor resizes. The model
alone did not catch Surface skipping its collision lifecycle without custom
chrome (every macOS window).
"""
import json
import os
import subprocess
import sys
import textwrap

import pytest


APP = textwrap.dedent('''\
    import json
    import sys
    from pathlib import Path

    import meltygui
    from meltygui import columns, imgui, os_window, window_api as glfw
    from meltygui.core.windowing.backends.imgui_renderer import WindowRenderer
    from meltygui.core.input.input_handler import set_button_probe
    from meltygui.core.input.pynput_backend import GlfwQueueBackend
    from meltygui.core.runtime.toggles import Toggles
    from meltygui.core.windowing import os_frame, titlebar, wayland_move
    from meltygui.core.windowing.surface import Surface

    result_path = Path(sys.argv[1])
    Toggles.Melty.enhanced_titlebar = False
    Toggles.Melty.wayland_show_frame = True
    Toggles.Melty.push_os_window_edges = True
    if sys.platform == 'darwin':
        from meltygui.core.windowing import melty_windows
        melty_windows.PATH = str(result_path.with_suffix('.absent-socket'))
    else:
        titlebar.backend_supported = lambda: False
        titlebar.can_adjust_window_edges = lambda window: False
    # The hand moves in absolute surface coordinates only, as on an agent seat.
    wayland_move.relative_motion_available = lambda: False

    window_hint = glfw.window_hint
    glfw.window_hint = lambda hint, value: window_hint(hint, False if hint == glfw.VISIBLE else value)
    glfw.show_window = lambda window: None
    glfw.focus_window = lambda window: None

    # Hand travel from the press, held two frames each: past a's minimum (120), back,
    # past a's maximum (500) or b's minimum (200) in a narrower window, back to the start.
    PRESS, TRAVELS = (250., 400.), [0., -500., -500., -100., 0., 900., 900., 0.]
    hand = {'pos': [-100., -100.], 'down': False}
    layouts, observed, run = [], [], {'step': -1, 'hold': 0, 'box': None}

    # The hand replaces the stock poll's pointer sample; Melty's own input adapter
    # (SplitOverlayRenderer.process_inputs) then publishes it, the drag position included.
    poll = WindowRenderer.process_inputs
    def inject(self):
        poll(self)
        io = imgui.get_io()
        if tuple(io.mouse_pos) != tuple(hand['pos']) and glfw.is_native_window(self.window):
            self.window.cursor_motion_generation += 1  # a new wl_pointer.motion, as ios_input feeds it
        io.mouse_pos = hand['pos']
        io.mouse_down[1] = hand['down']
        set_button_probe(lambda name: hand['down'] if name == 'right_mouse' else None)
    WindowRenderer.process_inputs = inject
    GlfwQueueBackend.button_really_down = lambda self, name: hand['down'] if name == 'right_mouse' else None

    def finish(window, **result):
        result_path.write_text(json.dumps(dict(result, frames=observed)))
        glfw.set_window_should_close(window, True)

    frame = Surface.frame
    def advance(self):
        frame(self)
        if self.closed:
            return
        self.request_frame()
        if self.frames < 3 or not layouts:
            return
        window, step = self.window, run['step']
        box = (*glfw.get_window_pos(window), *glfw.get_window_size(window))
        try:
            assert not self.chrome and os_frame.mode() == 'walls'
            if step < 0:                               # placed: the OS box held a frame; press on
                if box != run['box']:                  # cell a, right of its band
                    run['box'] = box
                    return
                run['step'] = 0
                hand.update(pos=list(PRESS), down=True)
                return
            run['hold'] += 1
            if run['hold'] < 2:
                return
            run['hold'] = 0
            travel = TRAVELS[step] if step < len(TRAVELS) else 0.
            sizes = layouts[-1].sizes()                # live: a divider drag reruns no owner body
            # a within 120..500, b at least 200 of the fixed width the OS window has
            expected = max(120., min(500., sum(sizes) - 200., 300. + travel))
            observed.append({'travel': travel, 'divider': sizes[0], 'box': box})
            assert abs(sizes[0] - expected) < 1., (step, sizes, expected)
            assert box == run['box'], (box, run['box'])
            for axis in ('x', 'y'):                    # a native frame drag cannot move the walls either
                os_frame.queue_drag(axis, 1, 100.)
            if step == len(TRAVELS):                   # released: the divider stays
                return finish(window, passed=True)
            run['step'] = step + 1
            if run['step'] == len(TRAVELS):
                hand['down'] = False
            else:
                hand['pos'] = [PRESS[0] + TRAVELS[run['step']], PRESS[1]]
        except Exception as error:
            finish(window, passed=False, error=repr(error))
    Surface.frame = advance

    @os_window(name='Collision fallback check', app_id='collision-fallback-test', width=800, height=800)
    def check(split: list):
        with columns(('a', 'b'), sizes=split or (300., None), mins=(120., 200.),
                     maxes=(500., None), padding=0) as layout:
            for key in ('a', 'b'):
                with layout.cell(key):
                    imgui.text('Local edges resize inside a fixed native frame.')
        layouts.append(layout)
        split[:] = layout.sizes()

    meltygui.run()
''')


@pytest.mark.skipif(sys.platform != 'darwin' and not (
    os.environ.get('WAYLAND_DISPLAY') or os.environ.get('DISPLAY')),
    reason='needs a display for hidden native GL contexts')
def test_os_decorated_surface_keeps_its_bounds_while_a_divider_drags_and_reverses(tmp_path):
    script = tmp_path / 'collision_app.py'
    script.write_text(APP)
    result_path = tmp_path / 'result.json'
    env = dict(os.environ, XDG_STATE_HOME=str(tmp_path / 'state'),
               XDG_CACHE_HOME=str(tmp_path / 'cache'), XDG_CONFIG_HOME=str(tmp_path / 'config'),
               XDG_DATA_HOME=str(tmp_path / 'data'), MELTY_FILE_META=str(tmp_path / 'file_meta.pkl'))
    env.pop('MELTY_BENCH', None)
    process = subprocess.run([sys.executable, str(script), str(result_path)], env=env,
                             close_fds=False, capture_output=True, text=True, timeout=45)
    assert process.returncode == 0, process.stdout + process.stderr
    assert result_path.exists(), process.stdout + process.stderr
    result = json.loads(result_path.read_text())
    assert result['passed'], result
    assert len(result['frames']) == 9
