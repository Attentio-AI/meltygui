"""The README's Python examples compile, and run to a first frame.

The smoke run opens real windows, so it only runs when asked for, from a
reserved agent desktop (docs/DEVELOPMENT.md):

    MELTY_README_SMOKE=1 .venv/bin/pytest tests/test_readme_examples.py
"""
import os
import pathlib
import re
import subprocess
import sys

import pytest

README = pathlib.Path(__file__).resolve().parents[1] / 'README.md'
SMOKE_TIMEOUT_SECONDS = 12

# Tests copied away from the checkout (tests/torch_matrix.py) have no README beside them.
pytestmark = pytest.mark.skipif(not README.is_file(), reason='no README.md beside the tests')


def readme_blocks():
    if not README.is_file():
        return []
    return re.findall(r'```python\n(.*?)```', README.read_text(), re.S)


def runnable_examples():
    return {f'readme_block_{i}': block for i, block in enumerate(readme_blocks())}


def test_readme_has_a_complete_first_example():
    blocks = readme_blocks()
    assert blocks and re.search(r'@(?:\w+\.)?os_window\b', blocks[0])
    assert re.search(r'^(?:import meltygui\b|from meltygui import )', blocks[0], re.M)


@pytest.mark.parametrize('name', sorted(runnable_examples()))
def test_readme_example_compiles(name):
    compile(runnable_examples()[name], name, 'exec')


@pytest.mark.skipif(not os.environ.get('MELTY_README_SMOKE'),
                    reason='opens windows; set MELTY_README_SMOKE=1 on an agent desktop')
@pytest.mark.parametrize('name', sorted(runnable_examples()))
def test_readme_example_draws_a_first_frame(name, tmp_path):
    script = tmp_path / f'{name}.py'
    script.write_text(runnable_examples()[name] + """
from meltygui import on_error
from meltygui.core.runtime.app import after_first_frame

@on_error
def report(failure):
    print('Local error:', failure.summary, flush=True)

@after_first_frame
def presented():
    print('First frame presented', flush=True)
""")
    env = dict(os.environ, MELTY_BENCH='1')
    # Separate session/save paths: the run never touches a real app's state.
    for variable in ('XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_STATE_HOME'):
        folder = tmp_path / variable.lower()
        folder.mkdir()
        env[variable] = str(folder)
    result = subprocess.run([sys.executable, str(script)], env=env, close_fds=False,
                            capture_output=True, text=True, timeout=SMOKE_TIMEOUT_SECONDS)
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert 'Traceback' not in output, output
    assert 'Local error:' not in output, output
    assert 'First frame presented' in output, output
