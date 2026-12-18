# Input recording and replay

## Record

Start an app with `MELTY_RECORD_INPUT=1` or set the variable to a
`.input.jsonl` path for one launch. `Toggles.InputRecording.record_on_launch`
enables recurring launch recordings. Recording stops on exit.
Set `Toggles.InputRecording.record_typed_text = False` to exclude typed
text. Use a private test document.

The default folder is `~/.cache/meltygui/input_recordings/`. The newest
`Toggles.InputRecording.keep_recordings` files remain. The observer queues
input and a writer thread flushes JSON lines. See the [format and step
compiler](../meltygui/model/input_recording_model.py) and
[launch wiring](../meltygui/core/automation/input_recording_core.py).

## Replay

Inspect the compiled steps without driving a desktop:

```sh
.venv/bin/python -m meltygui.core.automation.input_replay /path/to/recording.input.jsonl
```

Replay against the same starting document and geometry on a reserved
agent desktop. Isolate XDG config, data, cache and state for both runs.
Use the [transport contract](../meltygui/core/automation/input_replay.py)
with `find_window(title)` and `call(tool, **arguments)`.

```python
from meltygui.model.input_recording_model import InputRecording, compile_steps
from meltygui.core.automation.input_replay import replay_steps


async def replay(desktop, path):
    rec = InputRecording.load(path)
    return await replay_steps(desktop, compile_steps(rec.events), rec.windows())
```

## Known limits

Windows are identified by title and resized to the recorded content size.
Expect coordinate-based clicks in `@gui`. Labels can help only if a
control published them. Bare pointer travel and SpaceMouse axes are
absent. Check the final state separately from step completion. Confirm
coordinate mapping on the backend under test.
