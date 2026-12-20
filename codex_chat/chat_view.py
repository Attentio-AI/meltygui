"""The Codex chat: the thread above a box that sends the next question with the selection.

    from codex_chat import draw_chat
    changed, Workspace.thread = draw_chat(Workspace.thread, context=ctx, on_open=open_at, on_apply=apply)

The thread is the caller's list of plain dicts, edited in place. A reply streams in on a worker
(stream.py) that wakes this view; the box is a `draw_editor` on a str (Enter sends, Shift+Enter
is a new line). Pass the same `on_open` and `on_apply` callables on every run.
"""
import os

from meltygui import Source, context_menu, gui, imgui
from meltygui.rust import draw_button, draw_editor
from meltygui.view.common.editor_view import font as code_font

from codex_chat.context import Attached, resolve
from codex_chat.diff import diff
from codex_chat.layout import CODE, CODE_PAD, FAINT, HEAD, LINK, TEXT, layout
from codex_chat.local import Local
from codex_chat.runner import Tests
from codex_chat.stream import Stream

# Levers: sizes in logical pixels, colours as r, g, b(, a).
PAD = 10.0              # around the thread and the box
GAP = 14.0              # between messages
INSET = 10.0            # inside a question's card
BAR = 8.0               # kept clear for the scroll bar
ROW = 24.0              # the attachment's row above the box
BOX_LINES = 8           # the box grows to this many lines, then scrolls
SEND = 64.0
TESTS = 84.0            # Run tests
ERROR = 4               # a run kind of our own, after layout's four
COLORS = {TEXT: (.90, .92, .95, 1.), CODE: (.80, .86, 1., 1.), LINK: (.48, .72, 1., 1.), FAINT: (.56, .59, .66, 1.),
          ERROR: (1., .56, .50, 1.)}
CARD = (.15, .18, .24, 1.)          # a question
CHIP = (.22, .25, .32, 1.)          # behind `inline code`
BLOCK = (.09, .10, .13, 1.)         # a code block behind its editor
EDGE = (.24, .27, .33, 1.)
UNDERLINE = (.48, .72, 1., .45)
CARET = (.48, .72, 1., .9)
LANGUAGES = {'': 'python', 'py': 'python', 'python': 'python', 'python3': 'python'}
LOCAL = Local()


class Chat:
    """draw_chat's runtime: the reply arriving, what the box sent, the measured messages."""

    def __init__(self):
        self.stream = None              # the Stream of the reply arriving ...
        self.reply = None               # ... and its message
        self.sent = []                  # texts the box submitted, taken by the next run
        self.node = self.cache = None
        self.running = False            # draw_chat's body is running: a submit needs no wake
        self.layouts = {}               # message index -> Layout
        self.widths = {}                # text -> width in the UI font ...
        self.mono_widths = {}           # ... and in the code font (a run's output)
        self.roots = ()                 # folders a reply's `path:line` is looked up in
        self.follow = False             # scroll to the end on the next run of the log
        self.bottom = None              # the log's last end: an offset there follows new text
        self.checked = None             # the thread whose unfinished replies were closed
        self.cleared = None             # the thread before Clear, for Restore
        self.dropped = None             # the context object the person dropped
        self.edited = False             # a menu action changed the thread
        self.submit = self.submitted    # one callable for every run (draw_editor's on_submit)
        self.thread = None              # the thread of the last run, for `moved`
        self.watches = {}               # path -> Watch on a file an applied block is in
        self.held = {}                  # message index -> keys of its applied blocks still in their file
        self.status = ''                # `held` as one str: the log runs again when it changes

    def moved(self):
        """A watched file changed (render thread, outside any view): run the chat only when an
        applied block came or went."""
        held = holding(self.thread or (), self, load=False)
        return fingerprint(held) != self.status

    def retire(self):
        self.stop()
        for watch in self.watches.values():
            watch.close()
        self.watches.clear()

    def submitted(self, text):
        self.sent.append(text)
        if not self.running and self.node is not None:
            self.cache.wake(self.node)

    def wake(self):
        """From the worker: the reply has more."""
        if self.node is not None:
            self.cache.wake(self.node)

    def stop(self):
        """End the reply arriving, keeping what came. Also when the view retires."""
        stream, reply = self.stream, self.reply
        self.stream = self.reply = None
        if stream is not None:
            stream.stop()
            reply['text'] += stream.take()
            reply['done'] = reply['stopped'] = True

    def measure(self, text, widths=None):
        """The width of `text` in the font pushed now (`widths`: that font's cache)."""
        widths = self.widths if widths is None else widths
        width = widths.get(text)
        if width is None:
            if len(widths) > 50_000:
                widths.clear()
            width = widths[text] = imgui.calc_text_size(text)[0]
        return width

    def mono(self, text):
        return self.measure(text, self.mono_widths)


class Watch:
    """One of a file's models (`Source.models`): told of every splice, on any thread. It asks the
    chat's `moved` on the render thread, which runs the chat only when a label would change."""

    def __init__(self, file, chat):
        self.file, self.chat, self.seen = file, chat, file.native.version
        file.models.add(self)

    def feed(self):
        version = self.file.native.version
        if version != self.seen and self.chat.node is not None:
            self.seen = version
            self.chat.cache.wake_if(self.chat.node, self.chat.moved)

    def close(self):
        self.file.models.discard(self)


def holding(thread, chat, load=True):
    """{message index: [keys of its applied blocks whose text its file still holds]}. A file not
    read yet, or a record from before records kept their text, counts as holding. `load`: watch
    and read files that are not yet (in a view's run only: outside one it would wait)."""
    found = {}
    for at, message in enumerate(thread):
        for key, done in (message.get('applied') or {}).items():
            path = done.get('path')
            watch = chat.watches.get(path)
            if watch is None and load and path and os.path.isfile(path):
                file = Source(path).file
                file.ready()
                watch = chat.watches[path] = Watch(file, chat)
            text = done.get('text')
            if watch is None or text is None or not watch.file.loaded:
                found.setdefault(at, []).append(key)
                continue
            lines = text.rstrip('\n').split('\n')
            if watch.file.native.texts(done['first'] - 1, len(lines)) == lines:
                found.setdefault(at, []).append(key)
    return found


def fingerprint(held):
    return ';'.join(f'{at}:{",".join(keys)}' for at, keys in sorted(held.items()))


def consume(thread, chat):
    """Take what the worker sent before drawing. True when the thread changed."""
    stream, reply = chat.stream, chat.reply
    if stream is None:
        if chat.checked is thread:
            return False
        chat.checked, changed = thread, False
        for message in thread:          # a reply or a run cut off by a restart
            if message.get('role') in ('assistant', 'tool') and not message.get('done', True):
                message['done'] = message['stopped'] = True
                changed = True
        return changed
    done = stream.done
    text = stream.take()
    if text:
        reply['text'] += text
    if done:
        if stream.error:
            reply['error'] = stream.error
        if reply.get('role') == 'tool':
            reply['exit'] = stream.exit
        if stream.target is not None:   # the reply's code is for other lines (a failing test's)
            reply['context'] = stream.target.saved()
        reply['done'] = True
        chat.stream = chat.reply = None
    return bool(text) or done


def send(thread, chat, text, attached, backend):
    """Put the question and an empty reply in the thread; the reply's worker starts after drawing."""
    text = text.strip('\n')
    if not text.strip():
        return False
    chat.stop()
    history = [{'role': message['role'], 'text': message['text'], 'root': message.get('root')} for message in thread
               if message.get('text') and message.get('role') in ('user', 'assistant', 'tool')]
    history.append({'role': 'user', 'text': text})
    question = {'role': 'user', 'text': text}
    answer = {'role': 'assistant', 'text': '', 'done': False, 'model': backend.name}
    if attached is not None:
        question['context'] = answer['context'] = attached.saved()
    thread += [question, answer]
    chat.reply, chat.cleared, chat.follow = answer, None, True
    chat.stream = Stream(backend, history, attached, chat.wake)
    return True


def run_tests(thread, chat, root):
    """A tool message that the test run's output streams into; its worker starts after drawing."""
    chat.stop()
    tests = Tests(root)
    run = {'role': 'tool', 'text': '', 'done': False, 'command': tests.label, 'root': tests.root}
    thread.append(run)
    chat.reply, chat.cleared, chat.follow = run, None, True
    chat.stream = Stream(tests, [], None, chat.wake)


@gui(no_save=('context', 'on_open', 'on_apply', 'backend', 'root', 'chat'))
def draw_chat(input_value: list, chat: Chat, draft: str, context=None, on_open=None, on_apply=None, backend=None,
              root=None, width=0., height=0., cache=None, draw_state=None):
    """The thread `input_value` (a list of {'role', 'text', ...} dicts, edited in place) above a
    box that asks the next question. Returns (changed, thread).

    `context`: what the question attaches, an object with `.path`, `.first`, `.last` (file
    lines, 1-based) and `.text`, or None; the person can drop it. `on_open(path, line)`: a
    `path:line` in a message was clicked. `on_apply(context, text)`: a reply's code block goes in
    place of `context`'s lines (Apply, and Revert with the text it replaced); it may return the
    text it replaced, or False when those lines changed (nothing is applied). `backend`: who
    answers, `Local()` (offline, the default) or `codex_chat.codex.Codex()` (opt in). `root`: a
    project folder; Run tests runs `pytest -q` over it and its output joins the thread."""
    node = cache.current
    if chat.node != node:
        chat.node, chat.cache = node, cache
        cache.on_retire(node, chat.retire)
    thread = input_value if input_value is not None else []
    changed = consume(thread, chat) or chat.edited or input_value is None
    chat.edited = False
    chat.thread = thread
    chat.held = holding(thread, chat)
    chat.status = fingerprint(chat.held)
    backend = backend or LOCAL
    attached = None if context is None or context is chat.dropped else Attached.of(context)
    chat.running = True
    try:
        sent, bottom = compose(thread, chat, draft, context, attached, on_open, backend, root, width, height,
                               draw_state)
    finally:
        chat.running = False
    changed |= sent
    edited, _ = log(thread, chat=chat, count=len(thread), size=len(chat.reply['text']) if chat.reply else -1,
                    status=chat.status, on_open=on_open, on_apply=on_apply, name='log', left=0., top=0., width=width,
                    height=bottom)
    if not thread:
        hint = f'Ask about {attached.label}' if attached else 'Select code in the editor, then ask about it'
        imgui.get_window_draw_list().add_text(PAD, PAD, COLORS[FAINT], hint)
        if chat.cleared:        # over the log, which would take its press
            restore, _ = draw_button('Restore the cleared thread', name='restore', width=None, left=PAD,
                                     top=PAD + imgui.get_text_line_height() + 8)
            if restore:
                thread += chat.cleared
                chat.cleared, changed = None, True
                cache.invalidate(thread)        # the log runs again with it
    # Dispatch after drawing: the worker of a question sent in this run.
    if chat.stream is not None and chat.stream.thread is None:
        chat.stream.start()
    return changed or edited, thread


def box_height(draft):
    pushed, _, lh = code_font()
    if pushed:
        imgui.pop_font()
    return min(max(draft.count('\n') + 1, 1), BOX_LINES) * lh, lh


def compose(thread, chat, draft, context, attached, on_open, backend, root, width, height, draw_state):
    """The attachment and Run tests, the box and Send or Stop, along the bottom. Returns (the
    thread changed, the top of the composer)."""
    box, lh = box_height(draft)
    row = context is not None or root is not None
    top = max(height - (2 * PAD + (ROW + 6 if row else 0) + box), 0.)
    dl = imgui.get_window_draw_list()
    dl.add_line(0., top, width, top, EDGE)
    y = top + PAD
    if row:
        right = width - PAD
        if attached is not None:
            shown, _ = draw_button(attached.label, name='chip', width=None, left=PAD, top=y, height=ROW)
            right -= SEND
            drop, _ = draw_button('Drop', name='drop', width=SEND, left=right, top=y, height=ROW)
            right -= 6.
            if shown and on_open is not None and attached.path:
                on_open(attached.path, attached.first)
            if drop:
                chat.dropped = context
        elif context is not None:
            again, _ = draw_button(f'Attach {Attached.of(context).label}', name='attach', width=None, left=PAD,
                                   top=y, height=ROW)
            if again:
                chat.dropped = None
        if root is not None:
            tests, _ = draw_button('Run tests', name='tests', width=TESTS, left=right - TESTS, top=y, height=ROW)
            if tests:
                run_tests(thread, chat, root)
                return True, top
        y += ROW + 6
    edited, text = draw_editor(draft, name='box', on_submit=chat.submit, language=None, line_numbers=False,
                               complete=False, widgets=False, scopes=False, fold_defaults=False,
                               left=PAD, top=y, width=max(width - 3 * PAD - SEND, 40.), height=box)
    if edited:
        draft = draw_state.draft = text
    pressed, _ = draw_button('Stop' if chat.stream is not None else 'Send', name='send', left=width - PAD - SEND,
                             top=y, width=SEND, height=min(box, lh + 8.))
    if pressed:
        if chat.stream is not None:
            chat.stop()
            return True, top
        chat.sent.append(draft)
    if chat.sent:
        text = chat.sent[-1]
        chat.sent.clear()
        if send(thread, chat, text, attached, backend):
            draw_state.draft = ''
            return True, top
    return False, top


# --- the thread ----------------------------------------------------------------------------------
def copy_thread(input_value):
    imgui.set_clipboard_text('\n\n'.join(f'**{message["role"]}**\n\n{message.get("text", "")}'
                                         for message in input_value))


def clear_thread(input_value, chat):
    if not input_value:
        return
    chat.stop()
    chat.cleared = list(input_value)
    input_value.clear()
    chat.layouts.clear()
    chat.edited = True


@context_menu({'Copy the thread': copy_thread, 'Clear the thread': clear_thread})
@gui(scroll=True, no_save=('chat', 'on_open', 'on_apply'))
def log(input_value: list, chat=None, count=0, size=0, status='', on_open=None, on_apply=None, width=0., height=0.,
        scroll_offset=(0., 0.), draw_state=None):
    """Each message at its measured height, following the end while the person is there."""
    lh = imgui.get_text_line_height()
    code_lh = box_height('')[1]
    inner = max(width - 2 * PAD - BAR, 40.)
    roots = tuple(dict.fromkeys(message['root'] if message.get('root') else os.path.dirname(message['context']['path'])
                                for message in reversed(input_value)
                                if message.get('root') or message.get('context', {}).get('path')))
    if roots != chat.roots:
        chat.roots = roots
    y, changed = PAD, False
    for at, message in enumerate(input_value):
        user = message.get('role') in ('user', 'tool')      # on a card
        wide = inner - 2 * INSET if user else inner
        text = message.get('text', '')
        state = (bool(message.get('open')), message.get('stopped', False), message.get('error'),
                 tuple(message.get('diffs', ())), message.get('exit'))
        lay = chat.layouts.get(at)
        if lay is None or not lay.fits(text, wide, state):
            if message.get('role') == 'tool':           # a program's output, in the code font
                pushed = code_font()[0]
                lay = layout(text, wide, chat.mono, code_lh, code_lh, state[0], head(message), plain=True)
                foot(lay, message, code_lh, chat.mono)
                if pushed:
                    imgui.pop_font()
            else:
                lay = layout(text, wide, chat.measure, lh, code_lh, state[0], head(message), diff_rows(message))
                foot(lay, message, lh, chat.measure)
            chat.layouts[at] = lay
            lay.open = state
        tall = lay.height + (2 * INSET if user else 0.)
        edited, _ = message_view(message, lay, roots=chat.roots, on_open=on_open, on_apply=on_apply,
                                 streaming=message is chat.reply, held=','.join(chat.held.get(at, ())), key=at,
                                 left=PAD, top=y, width=inner, height=tall)
        changed |= edited
        y += tall + GAP
    for at in [at for at in chat.layouts if at >= len(input_value)]:
        del chat.layouts[at]
    end(None, name='end', left=0., top=y, width=1., height=PAD)
    bottom = max(y + PAD - height, 0.)
    offset = scroll_offset[1]
    if chat.follow or (chat.bottom is not None and offset >= chat.bottom - 2.):
        if offset != bottom:
            draw_state.scroll_offset = (0., bottom)
    chat.follow, chat.bottom = False, bottom
    return changed, input_value


@gui(listen=())
def end(input_value=None):
    """Nothing: its place gives the log its scroll range."""


def diff_rows(message):
    """The rows of the blocks whose diff is shown, for the layout."""
    attached, shown = Attached.of(message.get('context')), message.get('diffs')
    if attached is None or not shown:
        return None
    return lambda index, code: diff(attached.text, code, attached.first).rows if index in shown else None


def head(message):
    """What a question attached, on a line above it: a link to the lines. A run's command."""
    if message.get('role') == 'tool':
        return ((message.get('command', 'tests'), CODE, None),
                (f' in {os.path.basename(message.get("root") or "") or "the project"}', FAINT, None))
    attached = message.get('context') if message.get('role') == 'user' else None
    if not attached:
        return ()
    found = Attached.of(attached)
    return ((found.label, LINK, ('open', found.path, found.first)),)


def foot(lay, message, lh, measure):
    """A reply's end: why it stopped short."""
    said = ('Stopped', FAINT) if message.get('stopped') else None
    if said is None and message.get('exit'):
        said = (f'Exit {message["exit"]}', ERROR)
    if message.get('error'):
        said = (message['error'], ERROR)
    if said is None:
        return
    y = lay.height + 4.
    lay.runs.append((0., y, said[0], said[1]))
    lay.height = y + lh


# --- one message ---------------------------------------------------------------------------------
def copy_message(input_value):
    imgui.set_clipboard_text(input_value.get('text', ''))


@context_menu({'Copy the message': copy_message})
@gui(no_save=('lay', 'roots', 'on_open', 'on_apply'))
def message_view(input_value: dict, lay=None, roots=(), on_open=None, on_apply=None, streaming=False, held='',
                 width=0., height=0., event=None):
    """One message: its runs and links, and an editor per code block with Copy and Apply."""
    role = input_value.get('role')
    inset = INSET if role in ('user', 'tool') else 0.
    clicked = event.left_mouse_clicked() if lay.links else False
    dl = imgui.get_window_draw_list()
    if inset:
        dl.add_rect_filled(0., 0., width, height, CARD if role == 'user' else BLOCK, 6.)
        if role == 'tool':
            dl.add_rect(0., 0., width, height, EDGE, 6.)
    pushed = role == 'tool' and code_font()[0]         # measured in it (log)
    lh = imgui.get_text_line_height()
    for x, y, text, kind in lay.runs:
        if kind == CODE and text.strip():           # every chip under every line of text
            w = imgui.calc_text_size(text.rstrip())[0]
            dl.add_rect_filled(inset + x - 3., inset + y + 1., inset + x + w + 3., inset + y + lh - 1., CHIP, 3.)
    for x, y, text, kind in lay.runs:
        dl.add_text(inset + x, inset + y, COLORS[kind], text)
    for x, y, w, h, target in lay.links:
        if target[0] == 'open':
            dl.add_line(inset + x, inset + y + h - 1., inset + x + w, inset + y + h - 1., UNDERLINE)
    if streaming:
        x, y = lay.tail
        dl.add_rect_filled(inset + x + 1., inset + y + 2., inset + x + 8., inset + y + lh - 2., CARET, 1.)
    if pushed:
        imgui.pop_font()
    changed = False
    for code in lay.codes:
        changed |= code_block(input_value, code, lay.width, inset, streaming, on_apply, held.split(','))
    if clicked:
        target = lay.hit(event.x - inset, event.y - inset)
        if target == ('more',):
            input_value['open'] = not input_value.get('open')
            changed = True
        elif target is not None and on_open is not None:
            path = resolve(target[1], roots + (os.getcwd(),))
            if path is not None:
                on_open(path, target[2])
    return changed, input_value


def code_block(message, code, width, inset, streaming, on_apply, held=()):
    """A fenced block: its language, Diff, Copy, Apply (or Revert) and a read-only editor."""
    dl = imgui.get_window_draw_list()
    top, left = inset + code.top, inset
    dl.add_rect_filled(left, top, left + width, top + code.height, BLOCK, 5.)
    dl.add_rect(left, top, left + width, top + code.height, EDGE, 5.)
    attached = Attached.of(message.get('context'))
    records, shown = message.get('applied', {}), message.get('diffs', [])
    key, changed = str(code.index), False
    applied = key in records and key in held        # and its file still holds it (`holding`)
    applies = code.closed and on_apply is not None and attached is not None and bool(attached.path)
    showing = applies and code.index in shown
    # The strip's buttons from the right; a narrow block shortens Apply, then drops the language.
    buttons = []
    if applies and not streaming:
        buttons.append(('apply', 'Revert', 'Revert') if applied else           # the short label says it too
                       ('apply', f'Apply to {attached.label}', 'Apply'))
    if code.closed:
        buttons.append(('copy', 'Copy', 'Copy'))
    if applies:
        buttons.append(('diff', 'Code' if showing else 'Diff', 'Code' if showing else 'Diff'))
    language = code.language or 'code'
    room = width - 12. - imgui.calc_text_size(language)[0] - 8.
    spend = lambda labels: sum(imgui.calc_text_size(label)[0] + 20. + 4. for label in labels)
    labels = [long for _, long, _ in buttons]
    if spend(labels) > room:
        labels = [short for _, _, short in buttons]
    if spend(labels) <= room:
        lh = imgui.get_text_line_height()
        dl.add_text(left + 8., top + (HEAD - lh) * .5, COLORS[FAINT], language)
    right = left + width - 4.
    for (name, _, _), label in zip(buttons, labels):
        wide = imgui.calc_text_size(label)[0] + 20.
        right -= wide
        pressed, _ = draw_button(label, key=(name, code.index), left=right, top=top + 2., width=wide, height=HEAD - 4.)
        right -= 4.
        if not pressed:
            continue
        if name == 'copy':
            imgui.set_clipboard_text(code.text)
        elif name == 'apply':
            apply(message, records, key, attached, code.text, on_apply, applied)
            changed = True
        else:
            message['diffs'] = [index for index in shown if index != code.index] + ([] if showing else [code.index])
            changed = True
    text, numbers, marks = code.text, False, None
    if showing:
        found = diff(attached.text, code.text, attached.first)
        text, numbers, marks = found.text, found.numbers, found.marks
    draw_editor(text, key=('code', code.index), editable=False, line_numbers=numbers, marks=marks,
                language=LANGUAGES.get(code.language), complete=False, widgets=False, scopes=False,
                fold_defaults=False, left=left + 8., top=top + HEAD + CODE_PAD, width=max(width - 16., 20.),
                height=code.height - HEAD - 2 * CODE_PAD)
    return changed


def apply(message, records, key, attached, text, on_apply, applied):
    """Apply puts the block in place of the attached lines; Revert puts back what it replaced.
    `on_apply` returning False (the lines are no longer what it was given) changes nothing."""
    if applied:
        done = records[key]
        if on_apply(Attached(done['path'], done['first'], done['last'], text), done['old']) is not False:
            del records[key]
    else:
        replaced = on_apply(attached, text)
        if replaced is False:
            return
        records[key] = {'path': attached.path, 'first': attached.first,
                        'last': attached.first + text.rstrip('\n').count('\n'),
                        'old': replaced if isinstance(replaced, str) else attached.text, 'text': text}
    message['applied'] = records
