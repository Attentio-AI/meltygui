"""Host Entry Points' Tasks view in each tile without starting its desktop services."""
import os
from contextlib import contextmanager
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

from meltygui import effect, gui, gui_module, style

# Run the app's own draw() against a repeatable scan result. One copy of the
# normal startup would launch several threads and a scanner for every tile.
DRIVER = """
def offline(*args):
    pass


st.system = SimpleNamespace(watch=offline)
st.chats = SimpleNamespace(groups={}, stale=set(), watch=offline, track=offline, fetch=offline)
st.prefs.update(tab='all', tab_shown=['tasks'], tab_open={'all': ['Atlas']}, overrides={})
names = ('Atlas', 'Brush', 'Canvas', 'Display', 'Engine', 'Fonts', 'Gallery')
if _studio:
    names += tuple(f'Project {i:02d}' for i in range(40))
    st.prefs['tab_long'] = ['all']
apply(json.dumps({'projects': [
    {'path': str(HERE / name), 'where': name, 'icon': '', 'tint': None,
     'tasks': [{'name': task, 'cmd': ''} for task in ('Preview', 'Build', 'Test')]}
    for name in names]}))
# A full-size gear and its padding consume 54 px, more than the narrowest tile.
st.scale = 1. if _studio else .5
fonts(st.scale)
style()
while True:
    glfw.wait_events()
    imgui.new_frame()
    st.frame = time.monotonic()
    st.count += 1
    rightclick()
    draw()
    imgui.render()
"""


@contextmanager
def offline_app(path, *, studio=False):
    """Stage a private app for gui_module, keeping the real module and all its local imports."""
    body, marker, _ = path.read_text().rpartition('\ndef main():')
    if not marker:
        raise ValueError(f'Cannot find the Entry Points startup in {path}')
    with TemporaryDirectory(prefix='tiles-entry-points-') as directory:
        root = Path(directory)
        for source in path.parent.glob('*.py'):
            if source != path and not source.name.startswith('test_'):
                copyfile(source, root / source.name)
        main = root / 'main.py'
        main.write_text(body + f'\n_studio = {studio!r}\n' + DRIVER)
        with patch.dict(os.environ, XDG_STATE_HOME=str(root / 'state'), XDG_CACHE_HOME=str(root / 'cache'),
                        XDG_CONFIG_HOME=str(root / 'config')):
            yield gui_module(main, height=None, background=False, live=False)


@contextmanager
def entry_points(path):
    with offline_app(path) as guest:
        # The styled app from tile-view/entry_point_wrapped_minimal.py.
        shadow = effect("""
            float distance = shape(p - vec2(0.0, 8.0));
            float alpha = 1.0 - smoothstep(-16.0, 16.0, distance);
            return vec4(0.0, 0.0, 0.0, 0.55 * alpha);
        """, reach=384.101960583331)
        look = style(font_size=-3, outline=0, margin=(5, 0, 1, 1), background=(.0356987847222222,) * 3,
                     radius=.609732, effect=shadow, hierarchy=False)

        @gui(listen=())
        def wrapped(input_value: dict):
            with look:
                guest(name='app')

        yield wrapped
