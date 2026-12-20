"""The parts without a window: the offline responder, the worker, the layout and the helpers."""
import json
import os

import pytest

from codex_chat.codex import Codex, prompt, said
from codex_chat.context import Attached, replace_lines, resolve
from codex_chat.layout import CODE, LINK, TEXT, blocks, layout, spans
from codex_chat.local import Local, compose
from codex_chat.stream import Stream

SAMPLE = os.path.join(os.path.dirname(__file__), '..', '..', 'examples', 'coding_workspace_sample')
BEATS = os.path.abspath(os.path.join(SAMPLE, 'tempo', 'beats.py'))


def selection(first, last, path=BEATS):
    with open(path) as handle:
        lines = handle.read().split('\n')
    return Attached(path, first, last, '\n'.join(lines[first - 1:last]))


def measure(text):
    return 7.0 * len(text)          # a monospaced stand-in for the UI font


# --- the responder ---------------------------------------------------------------------------
def test_explains_the_selection_with_citations():
    reply = compose('What does this do?', selection(4, 6))
    assert '`beat_ms(bpm: float) -> float` at tempo/beats.py:4' in reply
    assert 'tempo/beats.py:11' in reply and 'tempo/beats.py:16' in reply, 'its callers, by file:line'
    assert 'tests/test_beats.py:5' in reply
    assert '```python' in reply and 'raise ValueError' in reply, 'a guard for the division'


def test_guard_replaces_exactly_the_selection():
    attached = selection(4, 6)
    reply = compose('what does it do', attached)
    code = [item for item in blocks(reply) if item[0] == 'code'][0][2]
    assert code.split('\n')[0] == 'def beat_ms(bpm: float) -> float:'
    assert code.split('\n')[-1] == '    return 60_000.0 / bpm' and len(code.split('\n')) == 5
    compile(code, 'guard', 'exec')


def test_rename_tests_docs_and_nothing_attached():
    attached = selection(9, 11)
    assert 'def bars_ms(' in compose('rename bar_ms to bars_ms', attached)
    tests = compose('write tests', attached)
    assert 'from tempo.beats import bar_ms' in tests and 'def test_bar_ms():' in tests
    plain = Attached(BEATS, 1, 2, 'def f(x):\n    return x * 2')
    assert '"""Return `x * 2`."""' in compose('add docstrings', plain)
    assert 'Nothing is attached' in compose('hi', None)
    assert 'not a complete Python statement' in compose('?', Attached(BEATS, 5, 5, '    return (60 /'))


# --- the worker ------------------------------------------------------------------------------
def test_stream_runs_and_wakes_once_per_batch():
    woke = []
    stream = Stream(Local(delay=0), [{'role': 'user', 'text': 'explain'}], selection(4, 6), lambda: woke.append(1))
    stream.run()
    text = stream.take()
    assert stream.done and stream.error is None and 'beat_ms' in text
    assert len(woke) == 2, 'the first piece of the batch and the end'
    assert stream.take() == ''


def test_stop_ends_the_reply_between_pieces():
    class Slow:
        name = 'slow'

        def reply(self, history, attached, stream):
            yield 'one '
            stream.stop()
            yield 'two '

    stream = Stream(Slow(), [], None)
    stream.run()
    assert stream.take() == 'one ' and stream.done


def test_a_failing_backend_is_an_error_not_a_crash():
    class Broken:
        name = 'broken'

        def reply(self, history, attached, stream):
            yield 'partial '
            raise RuntimeError('no network here')

    stream = Stream(Broken(), [], None)
    stream.run()
    assert stream.take() == 'partial ' and stream.error == 'RuntimeError: no network here'


def test_codex_adapter_is_parsed_never_run():
    assert said(json.dumps({'msg': {'type': 'agent_message_delta', 'delta': 'Hi'}})) == ('Hi', True)
    assert said(json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': 'All'}})) == ('All', False)
    assert said('not json') == ('', False)
    command = Codex(program='/opt/codex', model='m').command('ask')
    assert command[:3] == ['/opt/codex', 'exec', '--json'] and command[-1] == 'ask' and '--model' in command
    assert 'lines 4-6' in prompt([{'role': 'user', 'text': 'q'}], selection(4, 6))
    nowhere = Codex()
    nowhere.program = None
    with pytest.raises(FileNotFoundError):
        nowhere.command('x')


# --- layout ----------------------------------------------------------------------------------
def test_spans_find_places_and_inline_code():
    found = spans('See `x` at tempo/beats.py:4 and ~/a/b.py:7-9, not 12:30.')
    kinds = [(text, kind) for text, kind, _ in found]
    assert ('x', CODE) in kinds and ('tempo/beats.py:4', LINK) in kinds and ('~/a/b.py:7-9', LINK) in kinds
    assert all(kind != LINK for text, kind in kinds if '12:30' in text)
    assert [target for _, kind, target in found if kind == LINK][0] == ('open', 'tempo/beats.py', 4)


def test_wrapping_keeps_every_character_inside_the_width():
    text = 'word ' * 50 + 'x' * 120 + ' end'
    lay = layout(text, 200.0, measure, 16.0, 18.0)
    assert ''.join(run for _, _, run, _ in lay.runs).replace(' ', '') == text.replace(' ', '')
    assert all(x + measure(run.rstrip()) <= 200.0 for x, _, run, _ in lay.runs)
    assert lay.height == 16.0 * len({y for _, y, _, _ in lay.runs})


def test_a_long_inline_code_span_wraps_inside_the_width():
    inline = ("ImportError: cannot import name 'beat_ms' from 'tempo.beats' "
              "(/home/lukas/Desktop/meltygui-coding-workspace/codex_chat/.melty/sample/tempo/beats.py)")
    lay = layout(f'It says: `{inline}`', 300.0, measure, 16.0, 18.0)
    chips = [(x, run) for x, _, run, kind in lay.runs if kind == CODE]
    assert len(chips) > 2 and all(x + measure(run.rstrip()) <= 300.0 for x, run in chips)
    assert ''.join(run for _, run in chips).replace(' ', '') == inline.replace(' ', '')


def test_fences_long_messages_and_hits():
    text = 'Intro tempo/beats.py:4\n```python\na = 1\nb = 2\n```\nafter'
    lay = layout(text, 400.0, measure, 16.0, 18.0)
    assert len(lay.codes) == 1 and lay.codes[0].text == 'a = 1\nb = 2' and lay.codes[0].closed
    x, y, w, h, target = lay.links[0]
    assert lay.hit(x + 1, y + 1) == ('open', 'tempo/beats.py', 4) and lay.hit(x + w + 50, y + 1) is None
    streaming = layout('```python\nhalf', 400.0, measure, 16.0, 18.0)
    assert not streaming.codes[0].closed
    long = '\n'.join(f'line {n}' for n in range(200))
    shut, opened = layout(long, 400.0, measure, 16.0, 18.0), layout(long, 400.0, measure, 16.0, 18.0, True)
    assert shut.links[-1][4] == ('more',) and shut.runs[-1][2] == 'Show all 200 lines'
    assert opened.runs[-1][2] == 'Show less' and opened.height > 7 * shut.height
    assert layout('', 100.0, measure, 16.0, 18.0).height == 16.0
    assert [kind for *_, kind in layout('plain', 100.0, measure, 16.0, 18.0).runs] == [TEXT]


def test_diff_rows_and_numbers():
    from codex_chat.diff import GONE, NEW, diff
    found = diff('a\nb\nc', 'a\nB\nc\nd\n', 10)
    assert found.text == 'a\nb\nB\nc\nd' and found.numbers == (10, None, 11, 12, 13)
    assert [(line, mark.color) for line, mark in found.marks['diff'].on(0, 99)] == [(1, GONE), (2, NEW), (4, NEW)]
    assert (found.gone, found.new, found.rows) == (1, 2, 5)
    assert diff('a\nb\nc', 'a\nB\nc\nd\n', 10) is found, 'the same objects while the texts are the same'
    rows = lambda index, code: diff('x', code).rows
    plain, merged = (layout('```\ny\n```', 300.0, measure, 16.0, 18.0, rows=r) for r in (None, rows))
    assert merged.codes[0].height == plain.codes[0].height + 18.0


# --- helpers ---------------------------------------------------------------------------------
class Text:
    def __init__(self, text):
        self.text = text

    def splice(self, low, high, new):
        self.text = self.text[:low] + new + self.text[high:]


def test_replace_lines_and_back():
    source = Text('a\nb\nc\nd\n')
    assert replace_lines(source, 2, 3, 'B\nC\nX\n') == 'b\nc'
    assert source.text == 'a\nB\nC\nX\nd\n'
    replace_lines(source, 2, 4, 'b\nc')
    assert source.text == 'a\nb\nc\nd\n'


def test_resolve_walks_up_from_the_roots():
    tests = os.path.join(SAMPLE, 'tests')
    assert resolve('tempo/beats.py', (tests,)) == os.path.abspath(BEATS)
    assert resolve(BEATS, ()) == BEATS and resolve('nowhere/x.py', (tests,)) is None
    assert Attached.of({'path': BEATS, 'first': 4, 'last': 6, 'text': ''}).label == 'beats.py:4-6'
