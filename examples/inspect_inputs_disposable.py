"""Run examples/inspect_inputs.py from a copy in a temp folder.

    .venv/bin/python examples/inspect_inputs_disposable.py

An edit made in the inspection menu is written into the app's source, and `Playback` is kept in a
pickle beside it: the copy takes both, so the example and its pristine twin
(inspect_inputs_pristine/) stay as they were. The folder is printed: read the copy there to see what
was written.

Try, with the right button:
- a channel: its arguments above `Solo` and `Listen to all`. Drag `level` of `Lead`: it is
  `boost(Mix.gain)`, so the shared `Mix.gain` is solved for and `Keys` follows; `Monitor` does not.
  Open `boost(Mix.gain)` for what it is computed from, the helper's own numbers included.
- `Monitor`'s `accent`: a tuple written in the call, edited with the picker.
- the title above the channels: the arguments of `channels(...)`, with its own option.
- the button: no view around it has options, so the menu is the inspection alone.
- after any edit: `Revert` at the bottom writes back what this menu changed.
- a right drag still resizes the window, and a press outside or Escape closes the menu.
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

if __name__ == '__main__':
    folder = Path(tempfile.mkdtemp(prefix='inspect-inputs-'))
    copy = folder / 'inspect_inputs.py'
    shutil.copy(Path(__file__).with_name('inspect_inputs_pristine') / 'inspect_inputs.py', copy)
    print(f'running {copy}: what the menu writes is written there', flush=True)
    os.chdir(folder)
    # The views' saved state (the window's size, open rows) stays with the copy too.
    os.environ['XDG_STATE_HOME'] = str(folder / 'state')
    os.execv(sys.executable, [sys.executable, str(copy)])
