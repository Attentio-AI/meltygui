"""Run tests: the process behind it, Stop, cleanup, and discussing what failed. No sleeps: a
blocked process is woken by its first line of output."""
import os
import signal
import sys
import threading

from codex_chat import runner
from codex_chat.local import failure, failures
from codex_chat.runner import Tests
from codex_chat.stream import Stream

BLOCK = [sys.executable, '-c', "import signal; print('ready', flush=True); signal.pause()"]
OUTPUT = """F.E
=================================== FAILURES ===================================
___________________________________ test_bar ___________________________________
tests/test_beats.py:9: in test_bar
    assert bar_ms(90, 3) == 2001.0
E   assert 2000.0 == 2001.0
___________________________________ test_zero __________________________________
tests/test_beats.py:13: in test_zero
    beat_ms(0)
tempo/beats.py:6: in beat_ms
    return 60_000.0 / bpm
E   ZeroDivisionError: float division by zero
=========================== short test summary info ============================
FAILED tests/test_beats.py::test_bar - assert 2000.0 == 2001.0
FAILED tests/test_beats.py::test_zero - ZeroDivisionError: float division by zero
========================= 2 failed, 1 passed in 0.02s ==========================
"""


def project(tmp_path):
    (tmp_path / 'tune').mkdir()
    (tmp_path / 'tune' / '__init__.py').write_text('def third():\n    return 0.1 + 0.2\n')
    (tmp_path / 'tests').mkdir()
    (tmp_path / 'tests' / 'test_tune.py').write_text(
        'from tune import third\n\n\ndef test_third():\n    assert third() == 0.3\n\n\ndef test_ok():\n    assert 1\n')
    return str(tmp_path)


def test_a_real_run_is_pinned_to_its_root_and_its_failure_is_discussed(tmp_path):
    """One real pytest run (the slow part of this file), of a project inside another, as the
    scratch project sits in the worktree: the outer config and conftest stay out, and paths read
    from the project's own folder."""
    (tmp_path / 'pyproject.toml').write_text('[tool.pytest.ini_options]\naddopts = "-p nonexistent_plugin_zz"\n')
    (tmp_path / 'conftest.py').write_text('raise RuntimeError("the outer conftest ran")\n')
    (tmp_path / 'nested').mkdir()
    root = project(tmp_path / 'nested')
    stream = Stream(Tests(root), [], None)
    stream.run()                        # the worker, here
    output = stream.take()
    assert stream.done and stream.exit == 1 and stream.error is None
    assert 'outer conftest' not in output and 'nonexistent_plugin_zz' not in output
    assert '1 failed, 1 passed' in output and '\ntests/test_tune.py:5: in test_third' in output, 'from the root'
    reply, target = failure('why does test_third fail?', [{'role': 'tool', 'text': output, 'root': root}])
    assert '`test_third` fails at tests/test_tune.py:5' in reply
    assert 'pytest.approx(0.3)' in reply and 'needs `import pytest`' in reply
    assert target.path == os.path.join(root, 'tests', 'test_tune.py') and (target.first, target.last) == (5, 5)
    assert target.text == '    assert third() == 0.3', 'Apply puts the fix on the failing line'


def test_stop_ends_the_process():
    ready = threading.Event()
    stream = Stream(Tests('.', command=BLOCK), [], None, wake=ready.set)
    worker = threading.Thread(target=stream.run)
    worker.start()
    assert ready.wait(10), 'the process said ready'
    stream.stop()
    worker.join(10)
    assert not worker.is_alive() and stream.done
    assert stream.exit == -signal.SIGTERM and stream.take() == 'ready\n'
    assert not runner.RUNNING


def test_exit_kills_what_is_left():
    ready = threading.Event()
    stream = Stream(Tests('.', command=BLOCK), [], None, wake=ready.set)
    worker = threading.Thread(target=stream.run)
    worker.start()
    assert ready.wait(10)
    runner.end()                        # what atexit calls
    worker.join(10)
    assert stream.exit == -signal.SIGKILL


def test_output_rules_shrink_to_fit():
    from codex_chat.layout import layout
    lay = layout('=' * 30 + ' FAILURES ' + '=' * 30 + '\n' + '^' * 40 + '\nE   boom\n', 400.0,
                 lambda text: 8.0 * len(text), 16.0, 16.0, plain=True)
    assert [run for _, _, run, _ in lay.runs] == ['=== FAILURES ===', 'E   boom'], 'no caret line, short rules'
    padded = layout('..' + ' ' * 70 + '[100%]', 400.0, lambda text: 8.0 * len(text), 16.0, 16.0, plain=True)
    assert [run for _, _, run, _ in padded.runs] == ['..  [100%]']


def test_failures_parse_and_diagnose():
    found, summary = failures(OUTPUT)
    assert summary == '2 failed, 1 passed in 0.02s'
    assert [item['name'] for item in found] == ['test_bar', 'test_zero']
    assert found[1]['frames'][1] == ['tempo/beats.py', 6, 'beat_ms', 'return 60_000.0 / bpm']
    history = [{'role': 'tool', 'text': OUTPUT, 'root': None}]
    zero, target = failure('why does test_zero fail', history)
    assert 'through `beat_ms` at tempo/beats.py:6' in zero and 'divides by zero' in zero and target is None
    assert '```' not in zero, 'the failing line is quoted inline: a block would offer Apply'
    bar, _ = failure('what is wrong?', history)
    assert '`test_bar` fails at tests/test_beats.py:9' in bar and 'returns 2000.0 where the test wants 2001.0' in bar
    assert 'Also failing: `test_zero`' in bar
    assert failure('write tests', history) is None, 'a question about something else is not taken over'
    collecting = ('==== ERRORS ====\n____ ERROR collecting tests/test_beats.py ____\n'
                  '/usr/lib/python3.12/importlib/__init__.py:90: in import_module\n    return x\n'
                  'tests/test_beats.py:1: in <module>\n    from tempo import bar_ms, beat_ms\n'
                  "E   ImportError: cannot import name 'beat_ms' from 'tempo.beats'\n==== 1 error in 0.04s ====")
    said, _ = failure('why does it fail', [{'role': 'tool', 'text': collecting, 'root': '/project'}])
    assert said.startswith('`tests/test_beats.py` cannot be imported, at tests/test_beats.py:1, on `from tempo')
    assert '`tempo.beats` has no `beat_ms` any more' in said and 'importlib' not in said
    assert 'Nothing failed' in failure('why?', [{'role': 'tool', 'text': '2 passed in 0.01s'}])[0]
    long = OUTPUT.replace('float division by zero', 'float division by zero ' + 'x/' * 80 + 'end.py')
    assert 'x/end.py' in failure('why does test_zero fail', [{'role': 'tool', 'text': long}])[0], 'said whole'
