"""Source: a text and the facts derived from it, as plain values.

    source = Source(text, path, version)
    source.splice(low, high, new)             # every edit, in characters: by an editor session or by anyone else
    source.ask(term, rows=rows)               # facts for the text as it is now
    if source.land():                         # on a later frame
        rows.land(source.native, changes, first, last)
        source.hits, source.defs

The text and the reading live in Rust (native/source; build it with
`tools/build_source.py`). An edit costs its own chunk of lines whatever the
file size; facts are read on a thread that never holds the interpreter lock,
not even to say they wait: it wakes each session's view through a handle
of the frame loop (`waker`: `RetainedCache.waker(node)`). Landing them costs
nothing per fact: they stay in Rust and cross where they are read. The fold
ranges go to the asking session's `Rows` (editor/rows.py), which keeps them
on their lines; `hits` is a `Hits` that hands out the lines asked for; `defs`
converts the whole table when first read. `version` is the caller's stamp of the text
the landed facts were read from: bring them forward over the edits made
since (`Document.since`). `stamp` rises whenever facts arrive.
The source owns the text, its version (`head`) and the log of the last
splices (`since`). Anyone may splice it. Every editor session on it
(`sessions`: editor/editor.py) follows the splices it did not make, is woken
for them and for every reading, and gets its own fold ranges and search hits
out of one reading. Breakpoint keys, lint settings and live names are the
source's: every session sees the same. Background models (`models`) are told
of every splice and every landed reading (`tell`): they follow the text by
these events, never by a call from a frame.

`source.tree` is the code as a mapping of keys and values that is read and
written like a dict, and drawn by `draw_any` (model/tree_model.py).

    source = Source(Toggles)                  # anything that is no text: the code of a class, a function or a module
    source = Source('~/desktop/file.py')      # a str alone that names a file: that file

is the code of that thing: the file it is written in, read, written and
followed on disk with nothing more to call (model/source_scope_model.py is
that interface, model/source_file_model.py the io under it).

Facts: fold ranges, `defs` (is class, name, line, last line, indent, parent
index), the bindings of every scope, the names used and the calls made
(`names`, `bound`, `bindings`, `references`, `calls`, asked by line) and `hits` (line, column, end column) of `term`; `read` returns the
whole tables as plain values at once. To add one: collect it in `Facts::read`
(facts.rs), give the native `Source` a method that returns it (lib.rs) and
this class a `fact` property.
"""
import builtins
from bisect import bisect_left
import sys
import weakref
from collections import namedtuple
from typing import TYPE_CHECKING

from meltygui.core.rendering.keyed import keyed_as
from meltygui.core.rendering.gui_links import KeyDiff, Relation, Run, changed_runs, relation, stands_for

if TYPE_CHECKING:
    from meltygui.model.tree_model import Branch, Keys

try:
    from meltygui.model import _source_native
    from meltygui.model._source_native import Source as Native, Rows, runs, LINES   # noqa: F401  (`Rows`: see editor/rows.py)
except ImportError as error:
    raise ImportError('The Rust `Source` extension is not built. Installing the checkout builds it '
                      '(`uv pip install -e .`); `python tools/build_source.py` builds it in place.') from error

# What every module sees without binding it: never an undefined name.
_source_native.known(dir(builtins) + ['__file__', '__name__', '__doc__', '__package__', '__spec__', '__loader__', '__builtins__',
                                      '__debug__', '__path__', '__class__', '__annotations__', '__dict__', '__module__', '__qualname__'])
# The names `runs` colours as builtins are this interpreter's.
_source_native.builtins([name for name in dir(builtins) if not name.startswith('_') and name not in ('True', 'False', 'None')])


# What one edit did, in lines and columns: the text from (line, column) over
# `gone` line breaks to column `old` became text over `came` line breaks
# ending at column `new`. Everything that follows edits reads only this.
Splice = namedtuple('Splice', 'line column gone old came new')
# Lever: splices kept for sessions and results that are behind the text.
LOG = 512
# Lever: a str passed alone is looked at as a path only up to this length (`Source.__new__`).
LONGEST = 4096


class _SourceMapping:
    """Source and Scope share their branch's keys and edits."""
    __slots__ = ()

    def __getitem__(self, key):
        return self.tree[key]

    def __setitem__(self, key, value):
        self.tree[key] = value

    def __bool__(self):
        # A source is present even while loading or empty. Only len() needs its tree.
        return True

    def __len__(self):
        return len(self.tree)

    def __contains__(self, key):
        return key in self.tree

    def __iter__(self):
        return iter(self.tree)

    def keys(self) -> 'Keys':
        return self.tree.keys()

    def values(self):
        return self.tree.values()

    def items(self):
        return self.tree.items()

    def get(self, key, default=None):
        return self.tree.get(key, default)


keyed_as(_SourceMapping, keys=_SourceMapping.keys, put=_SourceMapping.__setitem__, count=len)


class Source(_SourceMapping):
    """Edit code as text or by key. Draw it with draw_editor(source) or draw_any(source).

    Source(text, path) keeps a private buffer. Source(path), Source(cls) and
    Source(function) give a Scope on disk. Both support source['gain'] = 0.75
    and expose the same editable keys through source.tree.
    """
    # A text nobody may change: a version of the code that is not the file (model/source_version_model.py).
    fixed = False

    @staticmethod
    def _layout(text, *, partial=False):
        """Byte spans for a single layout definition, without opening an editor session."""
        return Native._layout(text, True) if partial else Native._layout(text)

    def __new__(cls, text='', path=None, version=0, **how):
        """`Source(text, path)` is a text of its own. Anything else passed first (a class, a
        function, a module, a `Path`) gives the code of that thing: a `Scope` on the file it is
        written in (model/source_scope_model.py), which takes `how`. A str passed alone that
        names a file is that file (`named` there: `Source('~/desktop/file.py')`); with a
        `path` or a `version` a str is always a text."""
        if cls is not Source or text is None:
            return object.__new__(cls)
        if isinstance(text, str):
            if path is not None or version or not text or len(text) > LONGEST:
                return object.__new__(cls)
            from meltygui.model.source_scope_model import named
            text = named(text)
            if text is None:
                return object.__new__(cls)
        from meltygui.model.source_scope_model import Scope
        return Scope(text, **how)

    def __init__(self, text='', path=None, version=0):
        self.path = path
        self.native = Native(text, version)
        self.wake = None           # called when what readings depend on changed (`live`, `signatures`), besides every session's
        self.waker = None          # (handle, token) the reading thread wakes when facts wait, besides every session's (`ask`)
        # The editor sessions on this text. Each has `term`, `rows`, `keys`, `wake` and `waker`; the source holds none of them alive.
        self.sessions = weakref.WeakSet()
        # The background models on this text (model/editor_model.py, model/spell_model.py): `feed()` of each is called
        # when the text or the landed reading moved on, so none needs a caller's frame to hear of it.
        self.models = weakref.WeakSet()
        # The last splices as (version after, Splice, offset, characters gone, characters come, who made it), from version `base` on.
        self.log, self.base = [], version
        self.version = -1          # of the landed facts
        self.term = ''             # what `hits` are the occurrences of
        self.stamp = 0             # rises with every arrival
        self.lint = False          # readings also look for undefined names and misfitting calls (`problems`)
        self.stale = False         # what the readings depend on changed (`live`): the writer asks again
        self.site_keys = None           # source site keys whose lines readings find (`placed`, `site`), besides every session's
        self.found = {}            # the landed fact tables read so far, by name
        self.grown = None          # the `Tree` behind `tree` (model/tree_model.py), once someone read it
        self.inline = False        # the reading last asked for was read by its asker (`now`): the thread woke nobody for it

    @property
    def text(self):
        """The whole text as one string: a copy, for where all of it is needed.
        Set it and what differs is spliced (`put`)."""
        return self.native.text()

    @text.setter
    def text(self, text):
        self.put(text)

    def put(self, text, by=None):
        """Make the text `text`: what differs between the two, compared from both ends in
        Rust, is one `splice`. Returns it, or None when the text says so already."""
        found = self.native.differ(text)
        return None if found is None else self.splice(*found, by=by)

    @property
    def tree(self) -> 'Branch':
        """The code as a mapping of keys and values, read and written like a
        dict (model/tree_model.py): `source.tree['Knobs']['gain'] = 0.75`
        splices the text. `draw_any(source.tree)` draws it. The same object
        while its keys are the same; from the first time it is asked for,
        every reading of the source grows the tree too."""
        grown = self.grown
        if grown is None:
            from meltygui.model.tree_model import Tree, INLINE
            grown = self.grown = Tree(self)
            self.models.add(grown)
            if self.native.size <= INLINE:
                grown.read()
            else:
                grown.ask()
        grown.sync()
        return grown.top

    # The version the text is at: it rises with every splice.
    head = property(lambda self: self.native.version)

    def splice(self, low, high, new, version=None, by=None):
        """Put `new` in place of characters `low .. high`: the one way the
        text changes, for anyone. `by`: the session that makes the edit
        (code that is no editor passes none). Every other session on the
        source is woken and follows (`since`): rows, marks, caret. An edit
        from outside is no undo step, so the steps kept for this text are
        moved over it (editor/history.py). Returns the `Splice`."""
        gone = min(high, self.native.size) - low
        change = Splice(*self.native.splice(low, high, new, version))
        self.record(change, low, gone, len(new), by)
        return change

    def record(self, change, low, gone, came, by=None):
        """The text was spliced, here or by its file (model/source_file_model.py): `gone`
        characters from `low` became `came`. Log it and tell everyone who follows the text."""
        self.log.append((self.native.version, change, low, gone, came, by))
        if len(self.log) > LOG * 2:
            self.base = self.log[LOG - 1][0]
            del self.log[:LOG]
        if by is None and 'meltygui.editor.history' in sys.modules:
            sys.modules['meltygui.editor.history'].rebase(self, low, low + gone, came)
        for session in self.each():
            if session is not by and session.wake is not None:
                session.wake()
        self.tell()

    def tell(self):
        """The text or the landed reading moved on: the models on it hear of it (any thread)."""
        if self.models:
            for model in self.each(self.models):
                model.feed()

    def since(self, version):
        """The log entries of the splices made after `version`, oldest
        first, or None when they are no longer kept."""
        if version < self.base:
            return None
        log, at = self.log, len(self.log)
        while at and log[at - 1][0] > version:
            at -= 1
        return log[at:]

    def each(self, found=None):
        """The sessions on the source, or the members of another of its weak sets (a copy: another thread may ask)."""
        while True:
            try:
                return list(self.sessions if found is None else found)
            except RuntimeError:
                pass

    def jump(self, line, column=0):
        """Every editor on the text puts its caret on file line `line` at `column` (from 0), opens the
        folds over it, brings it into sight, flashes it and takes the keyboard: where a caller shows a
        place Ctrl+B found in another file (`draw_editor(on_open=)`). With no editor on it, nothing."""
        for session in self.each():
            session.handle.jump(line, column=column)
            session.handle.focus()

    def ask(self, term='', rest=0., now=False, rows=None):
        """Read the facts of the text as it is now, and the occurrences of
        `term`. `rest`: seconds to wait for a newer request first (typing).
        `now`: read here instead of on the thread (small texts). `rows`: the
        asking session's `Rows`. One reading serves every session on the
        source: each finds its own fold ranges and its own term's hits in
        it, and the keys of all of them are placed."""
        from meltygui.core.runtime.toggles import Toggles
        sessions = self.each()
        keys = [self.site_keys] + [session.keys for session in sessions]
        keys = None if all(found is None for found in keys) else list({key for found in keys for key in found or ()})
        others = [(session.term, session.rows) for session in sessions if session.rows is not rows]
        # The reading thread holds no interpreter: it wakes by handle (`RetainedCache.waker`), never by calling Python.
        wakers = [found for found in [self.waker] + [session.waker for session in sessions] if found is not None]
        grown = self.grown
        if grown is not None:
            # The tree is grown with the reading, and the views that read it are woken for it.
            wakers.extend(grown.waking())
        self.inline = now
        self.native.ask(wakers, term, Toggles.TextEditor.block_fold_ranges, rest, rows, now, self.lint, keys, others, grown is not None)
        if now:
            # Read already: the sessions that did not ask find it on their next run.
            for session in sessions:
                if session.rows is not rows and session.wake is not None:
                    session.wake()

    def woke(self):
        """What the readings depend on changed (`live`, `signatures`: from
        any Python thread): every session on the source is told, and
        whoever holds `wake`. (A reading that waits is told through the
        `waker`s instead: its thread never runs Python.)"""
        for wake in [self.wake] + [session.wake for session in self.each()]:
            if wake is not None:
                wake()

    def land(self):
        """Take what was read. Returns True when facts arrived."""
        found = self.native.land()
        if found is None:
            return False
        self.version, self.term = found
        self.found = {}
        self.stamp += 1
        self.tell()
        return True

    def fact(self, name):
        """A landed fact table, converted when it is first read."""
        if name not in self.found:
            self.found[name] = getattr(self.native, name)()
        return self.found[name]

    defs = property(lambda self: self.fact('defs'))
    hits = property(lambda self: self.fact('hits'))

    # Facts asked by line, as of the landed reading (`version`). Lines are the ones of that text.
    def names(self, line, indent=0, prefix=''):
        """Completion candidates on `line` (indented `indent`) as (name, kind):
        the names bound in the scopes around it, innermost first ('param',
        'local', 'var', 'function', 'class', 'module'), then other names
        written near it ('name'). Only names holding `prefix`, case blind."""
        return self.native.names(line, indent, prefix)

    def bound(self, name, line, indent=0):
        """(kind, line) of the binding `name` resolves to from `line`, or None."""
        return self.native.bound(name, line, indent)

    def references(self, first, last):
        """The names used on lines `first .. last`: (line, column, dotted
        chain, the statement binds it). Not what a `def`, `class`, parameter,
        import, `except`, `global` or keyword argument only names."""
        return self.native.references(first, last)

    def calls(self, first, last):
        """The calls of dotted chains on lines `first .. last`: (line, column,
        chain, positional arguments or -1 when the call closes out of reach,
        keyword names, has a `*` argument, has a `**` argument)."""
        return self.native.calls(first, last)

    def statements(self, first, last):
        """The statements that start on lines `first .. last`: (first line,
        last line). A compound statement is its header."""
        return self.native.statements(first, last)

    def parameters(self, line):
        """The parameters of the function whose `def` is on `line`: (name,
        line, column, where its default value is as (line, column, last
        line, end column) or None)."""
        return self.native.parameters(line)

    def bindings(self, first, last):
        """The bindings on lines `first .. last`: (line, column, name, kind,
        index in `defs` of the scope it is bound in or -1 for the module).
        Kinds: def, class, param, assign, import, for, with, except, comp,
        global, nonlocal."""
        return self.native.bindings(first, last)

    def live(self, names):
        """Tell the source the names its running module has (plain data: the
        keys of the module's namespace). A name among them is not undefined.
        Push them whenever they may have changed (an import, a hotswap),
        from wherever that is noticed (any thread): never asked for by a
        frame. The source's writer is woken to have the text read again."""
        self.native.live(list(names))
        self.stale = True
        self.woke()

    def signatures(self, specs):
        """Tell the source the signatures of what its calls reach in the
        running process: {chain: rows, or None when it is not to be judged}
        for the chains of `callees` (plain data; `editor_model.signature`
        makes the rows). Pushed like `live`, from any thread: never asked
        for by a frame."""
        self.native.signatures(specs)
        self.stale = True
        self.woke()

    def spans(self, first, last):
        """Where the code of lines `first .. last` stands: (line, column it
        starts at, column it ends at, (start, end) of the right-hand side
        when the line assigns outside brackets, else None). What the
        live-value overlays draw over (`live_view_views._code_end_col`,
        `_rhs_span`); lines without code are left out."""
        return self.native.spans(first, last)

    def label(self, line, label):
        """(column, end column) of the name `label` on `line` (of a dotted
        label: its last part), or None: what a live value's box goes around
        (`live_view_views._label_box_span`)."""
        return self.native.label(line, label)

    def closes(self, first, last):
        """(line, column, last line, end column) of the calls that start on
        lines `first .. last`: the span of a `live_view(..)` call token."""
        return self.native.closes(first, last)

    # The statement table: (line, column, last line, end column, kind, key path) of every statement and
    # compound header, the source sites of `melty_scan.SourceSiteIndex` (what a breakpoint is kept by).
    # The whole text is gone over when it is first read: ask for it off the render thread.
    sites = property(lambda self: self.fact('sites'))

    def site(self, line):
        """[(first line, key path)] of the source sites that cover `line`, in
        source order: what a breakpoint on that line is kept by, never the
        line. Empty until a reading asked for with `site_keys` set has landed."""
        return [(first, tuple(key)) for first, key in self.native.site(line)]

    # [(key path, first line or None)] of `site_keys` in the landed reading: where each breakpoint stands.
    placed = property(lambda self: [(tuple(key), line) for key, line in self.fact('placed')])

    def lookup(self, line, column):
        """What the name at `column` of `line` leads to, among the symbols
        this text defines: (True, uses) on a definition's name, (False,
        [definition]) on a use; places are (line, column, characters). None
        elsewhere. Lines are the landed reading's (`Editor.back` / `forth`)."""
        return self.native.lookup(line, column)

    # The symbol table as plain rows (entries, imports, star imports): `native/source/src/facts.rs`, `table`.
    table = property(lambda self: self.fact('table'))
    undefined = property(lambda self: self.fact('undefined'))
    # What cannot be Python, as far as the reader is sure: (line, CPython's message) for brackets and an open triple-quoted string.
    flaws = property(lambda self: self.fact('flaws'))
    # The chains called whose signatures `signatures` has not given yet.
    callees = property(lambda self: self.fact('callees'))
    miscalls = property(lambda self: self.fact('miscalls'))

    @property
    def misfits(self):
        """[(file line, message)] of the landed reading's calls that do not
        fit what they call (`miscalls`; facts.rs and call.rs, which err on
        silence): a definition in this text, or what `signatures` told of
        the running process. A literal of the wrong type is told only while
        `Toggles.TextEditor.lint_literal_types`."""
        from meltygui.core.runtime.toggles import Toggles
        typed = Toggles.TextEditor.lint_literal_types
        return [(line + 1, message) for line, _, message in self.miscalls if typed or '() expected ' not in message]

    @property
    def problems(self):
        """[(file line, message)] of the landed reading's sure syntax errors
        (`flaws`), undefined names and misfitting calls (`lint` must be on
        for the last two): what `draw_editor` takes as
        `errors`. Every rule errs on silence (facts.rs, `undefined`): a name
        the running module has, or one that only stands in an annotation, is
        no error."""
        if 'problems' not in self.found:
            names = [(line + 1, f"name '{name}' is not defined") for line, _, name, live, noted in self.undefined if not live and not noted]
            flaws = [(line + 1, message) for line, message in self.flaws]
            self.found['problems'] = sorted(flaws + names + self.misfits, key=lambda found: found[0])
        return self.found['problems']

    def read(self, term=''):
        """(version, folds, defs, hits) of the text as it is now, as plain
        values, read on the calling thread: for callers outside a frame."""
        from meltygui.core.runtime.toggles import Toggles
        return self.native.read(term, Toggles.TextEditor.block_fold_ranges)

    def settle(self):
        """Have everything asked for read now, and wait for it (tests)."""
        self.native.settle()

    def close(self):
        """End the reading thread. The next `ask` starts one again."""
        self.native.close()


# --- links (core/rendering/gui_links.py) ---------------------------------------
@stands_for(_SourceMapping)
def code(value):
    """What a view of a Source shows: its branch of the tree once someone reads the tree, else its text."""
    file = getattr(value, 'file', value)
    grown = file.grown
    return file if grown is None else grown.under(getattr(value, 'key_path', ()))


def text_of(value):
    """The Source whose text `value` is a part of (a Source, a Scope, a Branch of a tree), or None."""
    if isinstance(value, _SourceMapping):
        return getattr(value, 'file', value)
    tree = getattr(value, 'tree', None)
    found = getattr(tree, 'source', None)
    return found if isinstance(found, Source) else None


def respan(spans, old, new, side):
    """The runs between `new[0]` and `new[1]` after one of the two lists of lines changed (`side`),
    from the runs before it: [(kind, low, high, low2, high2)] as `changed_runs` gives them. The
    runs before the edit stand, the ones after it move by the lines it added, and only the
    stretch between those is compared again. So a typed character costs the lines around it."""
    was, now = old[side], new[side]
    head, most = 0, min(len(was), len(now))
    while head < most and was[head] == now[head]:
        head += 1
    tail = 0
    while tail < most - head and was[len(was) - 1 - tail] == now[len(now) - 1 - tail]:
        tail += 1
    end, grew = len(was) - tail, len(now) - len(was)        # was[head:end] is what the edit replaced
    low, high = 1 + 2 * side, 2 + 2 * side                  # where a run holds this side's lines
    first, last = 0, len(spans)
    while first < last and spans[first][high] < head:       # (a line that is the same lies between)
        first += 1
    while last > first and spans[last - 1][low] > end:
        last -= 1
    before, after = spans[:first], spans[last:]
    start = (before[-1][2], before[-1][4]) if before else (0, 0)
    stop = [after[0][1], after[0][3]] if after else [len(old[0]), len(old[1])]
    stop[side] += grew
    between = [(kind, i + start[0], j + start[0], k + start[1], l + start[1])
               for kind, i, j, k, l in changed_runs(new[0][start[0]:stop[0]], new[1][start[1]:stop[1]])]
    moved = [(kind, i + grew, j + grew, k, l) if side == 0 else (kind, i, j, k + grew, l + grew) for kind, i, j, k, l in after]
    found = []
    for kind, i, j, k, l in before + between + moved:
        if found and found[-1][2] == i and found[-1][4] == k:
            # It begins where the run before it ends: one run.
            _, i, _, k, _ = found.pop()
            kind = 'changed' if i < j and k < l else 'added' if k < l else 'removed'
        found.append((kind, i, j, k, l))
    return found


@relation(lambda a, b: text_of(a) is not None and text_of(b) is not None)
class TextDiff(Relation):
    """Two texts. What a view of the text shows of it: the runs of lines that differ (lines are
    buffer lines from 0; an added or removed run is empty on the side that lacks it). What a
    view of the tree shows of it: the keys whose values differ. Both follow either text: the
    runs at once (`respan`: an edit compares the lines around it again, not the files), the keys
    once the tree has read it."""
    # Lever: the most lines either text may have for its keys to be compared too (a walk of both trees per edit).
    KEYED = 1500

    def __init__(self, a, b):
        Relation.__init__(self, text_of(a), text_of(b))
        self.heads, self.lines, self.spans, self.runs = (None, None), [None, None], [], []
        self.read, self.found = None, ()
        for source in self.sides:
            source.tree                     # the keys are compared too: both trees are read from here on
            source.models.add(self)         # (and `feed` is told when one has been)

    def feed(self):
        """A text or its tree moved on (any thread): the next frame compares them again."""
        from meltygui.core.windowing.glfw_utils import request_render
        request_render()

    def pairs(self):
        a, b = self.sides
        if not (getattr(a, 'loaded', True) and getattr(b, 'loaded', True)):
            return ()
        heads = a.head, b.head
        if heads != self.heads:
            moved = [side for side in (0, 1) if heads[side] != self.heads[side]]
            old, new = self.lines, list(self.lines)
            for side in moved:
                new[side] = self.sides[side].text.split('\n')
            self.spans = respan(self.spans, old, new, moved[0]) if len(moved) == 1 and old[0] is not None \
                else changed_runs(new[0], new[1])
            self.heads, self.lines = heads, new
            self.runs = [(Run(a, i, j), Run(b, k, l), kind) for kind, i, j, k, l in self.spans]
            self.read = None
        now = a.grown.stamp, b.grown.stamp
        if now != self.read:
            self.read = now
            keys = ()
            if max(len(self.lines[0]), len(self.lines[1])) <= self.KEYED:
                a.grown.sync(), b.grown.sync()
                keys = KeyDiff(a.grown.top, b.grown.top).pairs()
            self.keys = list(keys)
            self.found = self.runs + self.keys
        return self.found

    def near(self, windows):
        """The pairs that can show in a frame: the runs that reach into the lines a view of either
        text has in sight (`windows(source)`: [(first, last)]), and the keys. The runs are in the
        order of both texts: a bisection per window."""
        found = self.pairs()
        spans = self.spans
        if len(spans) <= 24:
            return found
        keep = set()
        for side, source in enumerate(self.sides):
            low, high = 1 + 2 * side, 2 + 2 * side
            for first, last in windows(source):
                at = bisect_left(spans, first, key=lambda span: span[high])
                while at < len(spans) and spans[at][low] <= last:
                    keep.add(at)
                    at += 1
        return [self.runs[at] for at in sorted(keep)] + self.keys

    def close(self):
        Relation.close(self)
        for source in self.sides:
            source.models.discard(self)

    @staticmethod
    def implied(a, b):
        """Two versions of one file (`Source(thing, at='launch')` beside `Source(thing)`), old then new."""
        a, b = text_of(a), text_of(b)
        return (a is not b and a.path is not None and a.path == b.path
                and a.fixed and (not b.fixed or id(a) < id(b)))
