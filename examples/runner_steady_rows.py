"""runner.py with steady rows: a finished shot keeps its row at 100% until its whole batch ends.

    .venv/bin/python examples/runner_steady_rows.py

In runner.py a finished shot leaves its batch at once, so the Cancel under the pointer can move to
another shot between aiming and clicking. Here only a failure or a cancel removes a row. Same model,
history and pickle as runner.py; the window keeps a session of its own. The lever is `Farm.keep`.
"""
import runner
from meltygui import os_window

if __name__ == '__main__':
    runner.farm.keep = True
    os_window(min_width=560, min_height=320, name='runner (steady rows)')(runner.runner)
