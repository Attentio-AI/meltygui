"""draw_chat end to end on a hidden GL window: the worker is driven by the test, never started."""
import os

import pytest

import meltygui.core.windowing.window_constants as glfw
from codex_chat import Attached, draw_chat
from codex_chat import chat_view
from codex_chat.stream import Stream
from conftest import Host

BEATS = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'examples', 'coding_workspace_sample',
                                     'tempo', 'beats.py'))
CONTEXT = Attached(BEATS, 4, 6, 'def beat_ms(bpm: float) -> float:\n    """Milliseconds per beat at `bpm`."""\n'
                                '    return 60_000.0 / bpm')
W, H = 520., 420.


class Scripted:
    """A backend that says `pieces`, one at a time."""
    name = 'scripted'

    def __init__(self, *pieces):
        self.pieces = pieces

    def reply(self, history, attached, stream):
        yield from self.pieces


@pytest.fixture(scope='module', autouse=True)
def sample(tmp_path_factory):
    """A copy of the sample project, loaded: Apply edits it for real, never the shared one."""
    global BEATS, CONTEXT
    import shutil
    from meltygui import Source
    copy = tmp_path_factory.mktemp('sample') / 'project'
    shutil.copytree(os.path.dirname(os.path.dirname(BEATS)), copy, ignore=shutil.ignore_patterns('__pycache__'))
    BEATS = str(copy / 'tempo' / 'beats.py')
    CONTEXT = Attached(BEATS, CONTEXT.first, CONTEXT.last, CONTEXT.text)
    Source(BEATS).file.ready()


@pytest.fixture
def held(monkeypatch):
    """Streams that wait for the test: `held[-1].run()` is the worker's whole life."""
    streams = []

    def start(stream):
        stream.thread = 'held by the test'
        streams.append(stream)
        return stream
    monkeypatch.setattr(Stream, 'start', start)
    return streams


@pytest.fixture
def chat(held):
    opened, applied = [], []

    def on_open(path, line):
        opened.append((path, line))

    def on_apply(context, text):
        from meltygui import Source
        from codex_chat import replace_lines
        applied.append((context, text))
        return replace_lines(Source(context.path).file, context.first, context.last, text)

    thread = []
    host = Host(draw_chat, input_value=thread, context=CONTEXT, on_open=on_open, on_apply=on_apply,
                backend=Scripted('See tempo/beats.py:4.\n', '```python\nx = 1\n```\n'),
                name='chat', left=0., top=0., width=W, height=H, return_extras=True)
    host.thread, host.opened, host.applied, host.held = thread, opened, applied, held
    host.chat = host.result[2].chat
    yield host
    host.close()


def runs(host, frames=3):
    before = host.cache.executor.runs
    for _ in range(frames):
        host.frame()
    return host.cache.executor.runs - before


def box(host):
    """A point inside the message box."""
    lh = chat_view.box_height('')[1]
    return chat_view.PAD + 20., H - chat_view.PAD - lh * .5


def send(host, text):
    host.click(*box(host))
    host.frame(text=text)
    host.frame(keys=[(glfw.KEY_ENTER, 0)])
    host.frame()


def test_empty_thread_is_idle(chat):
    assert chat.thread == [] and runs(chat) == 0, 'nothing runs while nothing happens'


def test_enter_sends_and_the_reply_streams_in(chat):
    send(chat, 'what is this')
    question, answer = chat.thread
    assert question == {'role': 'user', 'text': 'what is this', 'context': CONTEXT.saved()}
    assert answer['role'] == 'assistant' and answer['done'] is False and answer['text'] == ''
    assert chat.result[2].draft == '', 'the box is empty again'
    chat.held[-1].run()                 # the worker, here
    chat.frame()
    chat.frame()
    assert answer['done'] and answer['text'].startswith('See tempo/beats.py:4.')
    assert runs(chat) == 0, 'idle once the reply is in'
    assert not errors(chat)


def test_shift_enter_is_a_new_line(chat):
    chat.click(*box(chat))
    chat.frame(text='one')
    chat.frame(keys=[(glfw.KEY_ENTER, glfw.MOD_SHIFT)])
    chat.frame(text='two')
    chat.frame()
    assert chat.thread == [] and chat.result[2].draft == 'one\ntwo'


def test_stop_keeps_what_came(chat):
    send(chat, 'go')
    stream = chat.held[-1]
    stream.pending.append('half ')
    chat.frame()
    assert chat.chat.stream is stream
    lh = chat_view.box_height('')[1]
    chat.click(W - chat_view.PAD - 10., H - chat_view.PAD - lh * .5)       # Stop
    answer = chat.thread[1]
    assert answer['stopped'] and answer['done'] and answer['text'] == 'half ' and chat.chat.stream is None
    assert stream.stopped.is_set()


def test_links_open_and_apply_reverts(chat):
    send(chat, 'go')
    chat.held[-1].run()
    for _ in range(3):
        chat.frame()
    lay = chat.chat.layouts[1]
    x, y, w, h, target = lay.links[0]
    top = chat_view.PAD + chat.chat.layouts[0].height + 2 * chat_view.INSET + chat_view.GAP
    chat.click(chat_view.PAD + x + 2., top + y + h * .5)
    assert chat.opened == [(BEATS, 4)], 'a relative path found from the attached file'
    code = lay.codes[0]
    label = f'Apply to {CONTEXT.label}'
    chat.click(chat_view.PAD + lay.width - 30., top + code.top + 10.)
    assert chat.applied == [(CONTEXT, 'x = 1')] and chat.thread[1]['applied']['0']['old'] == CONTEXT.text
    chat.frame()
    chat.click(chat_view.PAD + lay.width - 30., top + code.top + 10.)
    back, text = chat.applied[-1]
    assert text == CONTEXT.text and (back.first, back.last) == (4, 4) and 'applied' in chat.thread[1]
    assert chat.thread[1]['applied'] == {}, label
    tall = chat.chat.layouts[1].height
    chat.thread[1]['diffs'] = [0]
    chat.cache.invalidate(chat.thread)
    chat.frame()
    chat.frame()
    assert chat.chat.layouts[1].height == tall + 3 * chat_view.box_height('')[1], 'three gone rows join the block'
    assert not errors(chat)


def test_a_refused_apply_records_nothing(chat):
    refused = []
    chat.arguments['on_apply'] = lambda context, text: refused.append(text) or False
    send(chat, 'go')
    chat.held[-1].run()
    for _ in range(3):
        chat.frame()
    lay = chat.chat.layouts[1]
    top = chat_view.PAD + chat.chat.layouts[0].height + 2 * chat_view.INSET + chat_view.GAP
    chat.click(chat_view.PAD + lay.width - 30., top + lay.codes[0].top + 10.)
    assert refused == ['x = 1'] and not chat.thread[1].get('applied'), 'the lines moved: Apply stays Apply'


def errors(host):
    return [node for node, record in host.cache.records.items() if getattr(record[2], '__name__', '') == '_error']


def test_a_saved_thread_with_a_cut_reply(held):
    thread = [{'role': 'user', 'text': 'q'}, {'role': 'assistant', 'text': 'par', 'done': False}]
    host = Host(draw_chat, input_value=thread, name='restored', left=0., top=0., width=W, height=H)
    try:
        host.frame()
        assert thread[1]['stopped'] and thread[1]['done'], 'a restart ends what was arriving'
        assert runs(host) == 0
    finally:
        host.close()


def test_clear_and_restore(chat):
    send(chat, 'go')
    chat.held[-1].run()
    chat.frame()
    kept = list(chat.thread)
    chat_view.clear_thread(chat.thread, chat.chat)       # the log's menu action
    chat.cache.invalidate(chat.thread)
    chat.frame()
    assert chat.thread == [] and chat.chat.cleared == kept
    lh = chat_view.box_height('')[1]
    chat.click(chat_view.PAD + 20., chat_view.PAD + 2 * lh)
    chat.frame()
    assert chat.thread == kept and chat.chat.layouts.keys() == {0, 1}, 'restored and drawn'
    assert not errors(chat)


def test_a_long_message_opens(held):
    thread = [{'role': 'user', 'text': '\n'.join(f'line {n}' for n in range(100))}]
    host = Host(draw_chat, input_value=thread, name='long', left=0., top=0., width=W, height=H, return_extras=True)
    try:
        chat = host.result[2].chat
        shut = chat.layouts[0]
        x, y, w, h, target = shut.links[-1]
        assert target == ('more',) and chat_view.PAD + chat_view.INSET + y + h < H - 60, 'above the box'
        host.click(chat_view.PAD + chat_view.INSET + x + 4., chat_view.PAD + chat_view.INSET + y + h * .5)
        host.frame()
        assert thread[0]['open'] and chat.layouts[0].height > 3 * shut.height
        assert not errors(host)
    finally:
        host.close()


def test_run_tests_streams_a_tool_message(chat):
    root = os.path.dirname(os.path.dirname(BEATS))
    chat.frame(root=root)
    lh = chat_view.box_height('')[1]
    row = H - chat_view.PAD - lh - 6 - chat_view.ROW * .5
    chat.click(W - chat_view.PAD - chat_view.SEND - 6 - chat_view.TESTS + 10, row)        # Run tests
    run = chat.thread[-1]
    assert run['role'] == 'tool' and run['root'] == root and run['done'] is False
    stream = chat.held[-1]
    assert stream.backend.root == root and chat.chat.stream is stream, 'Send is Stop while it runs'
    stream.pending.append('tests/test_beats.py:5: in test_bar\nE   assert 1 == 2\n')
    stream.exit, stream.done = 1, True
    stream.wake()                       # as the worker does at its end
    chat.frame()
    chat.frame()
    assert run['done'] and run['exit'] == 1 and run['text'].startswith('tests/test_beats.py:5')
    lay = chat.chat.layouts[0]
    x, y, w, h, target = lay.links[0]
    assert target == ('open', 'tests/test_beats.py', 5)
    chat.click(chat_view.PAD + chat_view.INSET + x + 4., chat_view.PAD + chat_view.INSET + y + h * .5)
    assert chat.opened == [(os.path.join(root, 'tests', 'test_beats.py'), 5)], 'found under the run\'s root'
    assert lay.runs[-1][2] == 'Exit 1' and not errors(chat)


def test_a_narrow_block_still_says_revert(chat, monkeypatch):
    labels = []
    button = chat_view.draw_button
    monkeypatch.setattr(chat_view, 'draw_button', lambda label, **rest: labels.append(label) or button(label, **rest))
    send(chat, 'go')
    chat.held[-1].run()
    for _ in range(3):
        chat.frame()
    chat.thread[1]['applied'] = {'0': {'path': BEATS, 'first': 4, 'last': 4, 'old': CONTEXT.text}}
    chat.frame(width=200.)
    chat.frame()
    assert 'Revert' in labels and 'Apply' not in labels, 'an applied block is Revert at any width'


def test_the_label_follows_the_file(held, tmp_path, monkeypatch):
    """Apply, then the lines are put back outside the chat (Ctrl+Z in the editor): Revert turns
    into Apply again, and back when the text returns."""
    from meltygui import Source
    from codex_chat import replace_lines
    path = str(tmp_path / 'notes.py')
    with open(path, 'w') as handle:
        handle.write('a = 1\nb = 2\nc = 3\n')
    file = Source(path).file
    file.ready()
    labels = []
    button = chat_view.draw_button
    monkeypatch.setattr(chat_view, 'draw_button', lambda label, **rest: labels.append(label) or button(label, **rest))

    def put(context, text):
        return replace_lines(Source(context.path).file, context.first, context.last, text)
    context = Attached(path, 2, 2, 'b = 2')
    host = Host(draw_chat, input_value=[], context=context, on_apply=put, backend=Scripted('```python\nb = 20\n```'),
                name='follow', left=0., top=0., width=W, height=H, return_extras=True)
    try:
        send(host, 'go')
        held[-1].run()
        for _ in range(3):
            host.frame()
        chat = host.result[2].chat
        lay = chat.layouts[1]
        top = chat_view.PAD + chat.layouts[0].height + 2 * chat_view.INSET + chat_view.GAP
        host.click(chat_view.PAD + lay.width - 30., top + lay.codes[0].top + 10.)
        assert file.text == 'a = 1\nb = 20\nc = 3\n'
        host.frame()
        block = lambda: [label for label in labels if label in ('Revert', f'Apply to {context.label}')]
        assert block()[-1:] == ['Revert']
        labels.clear()
        replace_lines(file, 2, 2, 'b = 2')                  # the editor's undo, as far as the chat can tell
        for _ in range(3):
            host.frame()
        assert block() == [f'Apply to {context.label}'], 'the file no longer holds it: drawn once, as Apply'
        labels.clear()
        replace_lines(file, 2, 2, 'b = 20')                 # redo
        for _ in range(3):
            host.frame()
        assert block() == ['Revert']
        labels.clear()
        for _ in range(3):
            host.frame()
        assert labels == [], 'nothing runs while the file rests'
        assert not errors(host)
    finally:
        host.close()


def test_drop_the_attachment(chat):
    chat.click(W - chat_view.PAD - 20., H - chat_view.PAD - chat_view.box_height('')[0] - 6 - chat_view.ROW * .5)
    assert chat.chat.dropped is CONTEXT
    send(chat, 'no context')
    assert 'context' not in chat.thread[0]
