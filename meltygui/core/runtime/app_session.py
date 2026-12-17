"""The persisted session of a meltygui app: its view states between runs.

`app._load_session` loads it before the first Surface and `app.run` saves it on
the way out. Each surface's `Melty.vis.root` IS the session: `draw_state_registry`
holds the native view states, `surface_states` each root window's size and
`app_state` the objects an app keeps through `meltygui.persisted(name, factory)`. The file: `$XDG_STATE_HOME/<app_id>/session.pkl` (default
`~/.local/state`) on desktop, or `Library/Application Support/<app_id>/
session.pkl` in the iOS sandbox, one per app id; two instances share it and the
last to exit wins.

load_save_v2 drops `_`-prefixed and `@no_save` fields and GL / tensor handles. A
view state unused for `dlt_count` saves loads as None, and `prune` clears it. A
field an older session holds and AppSession no longer declares (the legacy
`registered_windows`, `render_windows`) loads, is unused, and is not saved again.
"""
from __future__ import annotations

import sys
import time

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.runtime.paths import state_root


class AppSession(DictConversion):
    """What an app persists. The pickler keeps only fields declared here."""

    def __init__(self):
        super().__init__()
        # unique (the id-stack hash, same between runs) -> NativeState
        self.draw_state_registry = {}
        # The app's own persisted objects (app.persisted): name -> DictConversion.
        self.app_state = {}
        # Native root sizes must be restored before their first layout pass.
        self.surface_states = {}


# View state fields never saved: runtime buffers, caches and transient input.
# Add a name here to keep it out of every session; NativeState.save_state skips them too.
EXCLUDED = (
    "search_results", "previous_mouse_x", "previous_mouse_y", "last_mouse_x", "last_mouse_y",
    "root", "ui_stack", "view_state", "tooltip_position", "tooltip_value",
    "start_render_time", "selected_index", "tooltip_height", "total_render_time",
    "selected_box", "cuda_buffer", "buffer", "all_settings", "labels",
    "layer_hashes", "sub_layer_hashes",
)


def session_dir(app_id):
    """Private saved-state directory; see runtime.paths.state_root."""
    return state_root(app_id)


def session_path(app_id):
    return session_dir(app_id) / 'session.pkl'


def load(app_id):
    """The app's saved session, or a fresh one. A file that fails to load is
    moved aside (`session.pkl.broken-<time>`) so the next save does not
    overwrite the evidence and the app still starts."""
    path = session_path(app_id)
    if not path.exists():
        return AppSession()
    import meltygui.core.conversion.load_save_v2 as load_save_v2
    try:
        session = load_save_v2.load(str(path), vis=None, run_on_load=True)
    except Exception as error:
        broken = path.with_name(f'{path.name}.broken-{time.strftime("%Y%m%d-%H%M%S")}')
        try:
            path.replace(broken)
        except OSError:
            broken = None
        print(f'{app_id}: session {path} failed to load ({type(error).__name__}: {error})'
              + (f'; moved to {broken}' if broken else ''), file=sys.stderr)
        return AppSession()
    if not isinstance(session, AppSession):
        print(f'{app_id}: session {path} holds a {type(session).__name__}, starting fresh',
              file=sys.stderr)
        return AppSession()
    prune(session)
    return session


def prune(session):
    """Drop registry slots that are not native view states: a state whose
    countdown ran out loads as None, and a session written by the legacy
    renderer holds its old draw states. Returns the number removed."""
    for name in ('draw_state_registry', 'app_state', 'surface_states'):
        if not isinstance(getattr(session, name, None), dict):
            setattr(session, name, {})
    registry = session.draw_state_registry
    native = sys.modules.get('meltygui.core.rendering._gui_native')
    dead = [key for key, draw_state in registry.items()
            if native is None or not isinstance(draw_state, native.NativeState)]
    for key in dead:
        registry.pop(key)
    return len(dead)


def save(session, app_id):
    """Write the session (atomic: load_save_v2.save). Returns the path, or
    None when the write failed (reported, never raised: it runs on the
    app's exit path)."""
    import meltygui.core.conversion.load_save_v2 as load_save_v2
    path = session_path(app_id)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        prune(session)
        load_save_v2.save(session, str(path), excluded=list(EXCLUDED))
    except Exception as error:
        print(f'{app_id}: session save to {path} failed ({type(error).__name__}: {error})',
              file=sys.stderr)
        return None
    return path
