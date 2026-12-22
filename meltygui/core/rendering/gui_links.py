"""Links: a ribbon between the views that show one place.

Nothing is discovered here. A link is a join, at presentation, of what the framework keeps for other reasons:

    cache.places          node -> the keys a collection gave its row (KeyPath, keyed.py): where an edit of it is written
    cache.invocations     node -> the value it was called with: what tells a changed argument
    cache.graph           where each view is, and which views take one object (`peers`: what `invalidate` runs)
    Tree.where            where a key's value stands in the text now: what a write of it splices
    Editor.x, rows.row    where an editor shows a line and a column: what places its caret
    cache.flows           view that edited -> the views whose value changed with it (`changed`, from the view wrapper)
    cache.reads           node -> the places its value is spelled from at the call (`read`: the one thing read anew)

Three joins (`ends`, `flows`, `revisions`), one painter. `paint` runs in `RetainedGui.present`, over the
views: no body runs for a ribbon, a hover, a scroll or a divider, and a frame that is not presented costs
nothing. A surface with no keyed row, no flow and no editor returns at the first line.

The one thing computed for links alone is `differences`: two texts of one file are related by no
observation the framework makes (the splice log forgets, and knows nothing of a commit), so their lines
are compared, once per pair of versions.

A middle click on an end of a value of code sends its editors there (`Source.jump`): the same join, read
the other way.

Levers: `MODE`, the sizes and colours below. To give another kind of value a place in a text or a
file, add its case to `place`; to end a ribbon on something that is no view of its own, add it to `ends`.
"""
import ast
import colorsys
import linecache
import sys
from difflib import SequenceMatcher
from itertools import islice
from weakref import WeakKeyDictionary, ref
from zlib import crc32

from meltygui.core.rendering.keyed import keyed

# Lever: 'all' draws every link faintly and the one under the pointer in full, 'hover' only that one, None nothing.
MODE = 'all'
FAINT, FULL = .28, .95           # a ribbon's alpha at rest and under the pointer
FILL = .22                       # the alpha of a band: the hovered ribbon's, and a revision's under the pointer
WASH = .10                       # the alpha of a revision's band at rest, and of the lines it joins
BEND = 40.                       # how far a ribbon between two ends in one column swings out, px
STEPS = 14                       # quads in a band
# Lever: the largest container looked through for a second holder of an object (`alone`); a larger one joins no view by object.
SCAN = 512
# Values that say nothing about where they came from: Python shares equal ones (two `0.5` of one module are one object).
VALUES = (str, int, float, bool, type(None), tuple, frozenset, bytes)
# What two revisions of a text differ by, left to right: linear Rec. 2020.
KINDS = {'added': (.30, .85, .45), 'removed': (.98, .38, .36), 'changed': (.98, .74, .26)}
DIFFERENCES = WeakKeyDictionary()    # the old text -> (the new one, their versions, the runs of lines that differ)
SITES = {}                       # (id of code, instruction) -> (code, ((name, keys), ...)): what the value passed at that view call is spelled from
FILES = {}                       # file -> (its lines, {name: [(line, expression assigned)]}, {position: its Call})
TRACE = 4                        # Lever: assignments a bare name is followed through


def changed(cache, node, old, new):
    """The view wrapper found `node` called with another value (RetainedGui.gui). In the frame of an edit
    or the next, that is the edit's doing: the editing view flows to it. At any other time it changes by
    itself, and what was thought to flow to it is forgotten."""
    from meltygui.core.rendering.retained_gui_prototype import _same
    if type(old) is tuple and type(new) is tuple and len(old) == len(new) and all(map(_same, old, new)):
        return                 # a tuple read anew that says the same (its items are never looked into: a tensor)
    origin, when = cache.edit
    if cache.frames - when < 2:
        if node != origin and origin in cache.records:
            cache.flows.setdefault(origin, set()).add(node)
    else:
        for found in cache.flows.values():
            found.discard(node)


def read(cache, node):
    """The view wrapper resolved `node`'s call anew (RetainedGui.gui). Note what its value is spelled from
    where an app calls it: each `name[key]` as (the object `name` stands for now, the keys). Views the
    framework calls itself are not looked at: a collection names its rows' places with their keys."""
    frame = sys._getframe(2)
    module = frame.f_globals.get('__name__', '')
    while module.startswith('meltygui.core.rendering') and frame.f_back is not None:
        frame = frame.f_back
        module = frame.f_globals.get('__name__', '')
    spelt = None
    if not module.startswith('meltygui.'):
        # (By the code's id: hashing a code object costs more than everything else here. The row keeps it alive.)
        code, at = frame.f_code, frame.f_lasti
        held = SITES.get((id(code), at))
        if held is None:
            held = SITES[id(code), at] = code, spelled(code, at)
        spelt = held[1]
    if spelt:
        scope, shared = frame.f_locals, frame.f_globals
        cache.reads[node] = [(scope[name] if name in scope else shared[name], keys) for name, keys in spelt
                             if name in scope or name in shared]
    elif cache.reads:
        cache.reads.pop(node, None)


def spelled(code, at):
    """((name, keys), ...) for the first value of the view call at instruction `at` of `code`: every
    `name[key]` and `name.attribute` chain in it, a bare name followed to what it was last assigned
    above the call in that function. Nothing for code whose text is not at hand. A file is parsed once,
    when a view is first called from it (lever: off the render thread for a long one)."""
    file = code.co_filename
    lines = linecache.getlines(file)
    held = FILES.get(file)
    if held is None or held[0] is not lines:
        assigned, calls = {}, {}
        try:
            nodes = ast.walk(ast.parse(''.join(lines)))
        except (SyntaxError, ValueError):
            nodes = ()
        for node in nodes:
            if isinstance(node, ast.Call):
                calls[node.lineno, node.end_lineno, node.col_offset, node.end_col_offset] = node
            elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                assigned.setdefault(node.targets[0].id, []).append((node.lineno, node.value))
        held = FILES[file] = lines, assigned, calls
    call = held[2].get(next(islice(code.co_positions(), at // 2, None), None))
    found = []
    if call is not None and call.args:
        chains(call.args[0], held[1], code.co_firstlineno, call.lineno, found, TRACE)
    return tuple(found)


def chains(node, assigned, first, line, found, depth):
    """Add to `found` the (name, keys) of every chain of constant subscripts and attributes on a name in
    the expression `node`. A bare name is the expression last assigned to it in lines `first .. line`."""
    keys, base = [], node
    while isinstance(base, ast.Attribute) or (isinstance(base, ast.Subscript) and isinstance(base.slice, ast.Constant)):
        keys.append(base.attr if isinstance(base, ast.Attribute) else base.slice.value)
        base = base.value
    if keys and isinstance(base, ast.Name):
        found.append((base.id, tuple(reversed(keys))))
    elif isinstance(node, ast.Name):
        where, value = next((item for item in reversed(assigned.get(node.id, ())) if first <= item[0] < line), (0, None))
        if value is not None and depth:
            chains(value, assigned, first, where, found, depth - 1)
    else:
        # (A call's arguments, never what is called: `through(mix)` says nothing of `through`.)
        for inner in node.args + [named.value for named in node.keywords] if isinstance(node, ast.Call) \
                else ast.iter_child_nodes(node):
            chains(inner, assigned, first, line, found, depth)


def place(root, parts):
    """(identity, text, container) of the item at `parts` under `root`. The identity is where an edit of it
    is written: the container that holds it and its key, or for code its `Source` and its keys from the
    module. A tuple, and a container its parent makes anew at every read, is no address of its own: the
    identity is then the lasting container above it and the keys from there. `text` is (source, (low,
    high) or None) for code: the characters a write would replace, as the text is now."""
    anchor, trail = root, ()
    for key in parts[:-1]:
        how = keyed(root.__class__)
        try:
            root, again = how.get(root, key), how.get(root, key)
        except (LookupError, AttributeError, TypeError):
            return None            # the keys lead nowhere now: the value under them was replaced
        anchor, trail = (anchor, trail + (key,)) if type(root) is tuple or root is not again else (root, ())
    key = parts[-1]
    model = sys.modules.get('meltygui.model.tree_model')
    if model is not None:
        if isinstance(root, sys.modules['meltygui.model.source_model']._SourceMapping):
            root = root.tree       # a `Source` or a scope of one: its branch
        if isinstance(root, model.Branch):
            tree = root.tree
            at = root.entry()
            found = tree.source.native.tree_find(at, key) if at >= 0 else None
            return ((id(tree.source), root.path + (key,)),
                    (tree.source, found and tree.where(root.path, key, found[0])), root)
    return (id(anchor), trail + (key,)), None, root


def alone(holders):
    """Whether the object some keyed rows hold is held under one key only: the rows are of one place, and
    their container has it once. Then a view called with that object shows that place."""
    identity, container, value = holders[0]
    how = keyed(container.__class__)
    if any(other[0] != identity for other in holders) or how is None or how.count(container) > SCAN:
        return False
    count = 0
    for key in how.keys(container):
        try:
            count += how.get(container, key) is value
        except (LookupError, AttributeError):
            pass                   # a key with nothing under it yet: a dataclass field that is not set
    return count == 1


def box(cache, node):
    """(left, top, right, bottom) of a view on the surface, kept inside the views around it: a row half
    scrolled out ends at its collection's edge."""
    graph = cache.graph
    left, top = graph.origin(node)
    _, _, wide, tall = graph.rect(node)
    right, bottom = left + wide, top + tall
    while not graph.is_portal(node):
        node = graph.parent(node)
        if not node:
            break
        x, y = graph.origin(node)
        _, _, wide, tall = graph.rect(node)
        left, right = min(max(left, x), x + wide), min(max(right, x), x + wide)
        top, bottom = min(max(top, y), y + tall), min(max(bottom, y), y + tall)
    return left, top, right, bottom


def panes(cache):
    """[(editor session, the node of its scrolling pane)] of the editors on this surface: the views the
    editor's `pane` function draws, as the graph keeps them for a hot swap of it."""
    view = sys.modules.get('meltygui.view.common.editor_view')
    if view is None:
        return ()
    from meltygui.core.rendering.retained_gui_prototype import _alias
    invocations = cache.invocations
    return [(invocations[node][0], node) for node in cache.graph.peers(_alias(view.pane.__gui_definition__[0]))
            if node in invocations and not invocations[node][0].standin]


def within(cache, ed, pane, x0, x1, top, bottom):
    """A rectangle of an editor's text (content pixels, before its sideways scroll) on the surface, kept
    inside its text area: what scrolled out stands on the edge it left by."""
    x, y = cache.graph.convert_point((x0 - ed.scroll_x, top), source=pane, source_content=True)
    left, low, right, high = box(cache, pane)
    left, right = left + ed.gutter, max(right - sys.modules['meltygui.view.common.editor_view'].BAR, left + ed.gutter)
    return (min(max(x, left), right), min(max(y, low), high),
            min(max(x + x1 - x0, left), right), min(max(y + bottom - top, low), high))


def shown(cache, editors, source, low, high):
    """Where the characters `low .. high` of `source` are in each editor on it: the first line of them, or
    the label of the fold that hides it."""
    for ed, pane in editors:
        if ed.source is not source:
            continue
        doc, rows = ed.doc, ed.rows
        line, column = doc.place(min(low, doc.size))
        last, stop = doc.place(min(high, doc.size))
        if rows.hidden(line):
            # The label its fold leaves after the fold's first line (editor_view.py, `paint`).
            line = rows.line(rows.row(line))
            x0 = ed.x(line, len(doc.line(line))) + ed.cw
            x1 = x0 + len(f' {rows.folded(line)} lines ') * ed.cw
        else:
            x0, x1 = ed.x(line, column), ed.x(line, stop if last == line else len(doc.line(line)))
        top = rows.row(line) * ed.lh
        yield within(cache, ed, pane, x0, x1, top, top + ed.lh)


def ends(cache, editors=None, owners=None, texts=None):
    """place -> the rectangles that show it on this surface. Every keyed row is one; a value of code is
    also wherever an editor shows its text; a view called with the very object a keyed row holds is one
    more (an object passed on through a variable or a function), when nothing else holds it (`alone`).
    `owners`, when given, is filled with each keyed row's place, and `texts` with each place's (source,
    (low, high)) in code."""
    from meltygui.core.rendering.retained_gui_prototype import _alias
    graph, invocations, places = cache.graph, cache.invocations, cache.places
    found, held = {}, {}

    def of(identity, text, row):
        """The rectangles of a place. Begun, with where editors show its text, by a row of it or for code."""
        rects = found.get(identity)
        if rects is None and (row or text is not None):
            rects = found[identity] = []
            if text is not None and text[1] is not None:
                rects.extend(shown(cache, panes(cache) if editors is None else editors, text[0], *text[1]))
                if texts is not None:
                    texts[identity] = text
        return rects

    for node, parts in places.items():
        parent = graph.parent(node)
        where = place(invocations[parent][0], parts) if parent in invocations else None
        if where is None:
            continue
        identity, text, container = where
        if owners is not None:
            owners[node] = identity
        of(identity, text, True).append(box(cache, node))
        value = invocations[node][0]
        if not isinstance(value, VALUES):
            held.setdefault(_alias(value), []).append((identity, container, value))
    for alias, holders in held.items():
        others = [node for node in graph.peers(alias) if node not in places]
        if others and alone(holders):
            found[holders[0][0]].extend(box(cache, node) for node in others)
    # A view whose value the calling code spells from places (`read`) is an end of each that is shown.
    for node, spelt in cache.reads.items():
        for root, parts in spelt:
            where = place(root, parts)
            rects = where and of(where[0], where[1], False)
            if rects is not None:
                rects.append(box(cache, node))
    return found


def flows(cache, found, owners):
    """The observed links, added to `found`: the view that edited, then the views whose value changed with
    it. Left out: a view of the place that was edited, and one whose place the editing view shows itself
    (a literal typed in an editor and its row): `ends` joined those exactly."""
    records = cache.records
    for origin, followers in cache.flows.items():
        followers.intersection_update(records)
        left, top, right, bottom = first = box(cache, origin)
        rects, joined = [first], found.get(owners.get(origin), ())
        for node in followers:
            shows, rect = found.get(owners.get(node), ()), box(cache, node)
            if owners.get(origin, origin) != owners.get(node) and rect not in joined and not any(
                    left <= x0 and x1 <= right and top <= y0 and y1 <= bottom for x0, y0, x1, y1 in shows):
                rects.append(rect)
        if len(rects) > 1:
            found['flow', origin] = rects


def differences(old, new):
    """[(first line, lines) in `old`, then the same in `new`] of the runs of lines two texts differ by.
    `Source.put` has the one span between what both begin and end with; inside it the lines are compared.
    Kept until either text is at another version. Lever: a text too long to compare in a frame belongs
    on a thread (10,000 lines with edits far apart: a few ms; a thousand scattered ones: 0.3 s)."""
    versions = old.head, new.head
    held = DIFFERENCES.get(old)
    if held is None or held[0]() is not new or held[1] != versions:
        found = []
        span = old.native.differ(new.native.text())
        if span is not None:
            low, high, came = span
            first = old.native.place(low)[0]
            before = old.native.texts(first, old.native.place(high)[0] - first + 1)
            after = new.native.texts(first, new.native.place(low + len(came))[0] - first + 1)
            found = [(first + a, b - a, first + c, d - c)
                     for kind, a, b, c, d in SequenceMatcher(None, before, after).get_opcodes() if kind != 'equal']
        held = DIFFERENCES[old] = ref(new), versions, found
    return held[2]


def revisions(cache, editors, found):
    """Editors on two texts of one path show two revisions of it, the left one the older: every run of
    lines they differ by is a link from its lines there to its lines here, by what happened to it."""
    by_path = {}
    for ed, pane in editors:
        if ed.path is not None and getattr(ed.source, 'loaded', True):
            by_path.setdefault(ed.path, []).append((box(cache, pane)[0], pane, ed))
    for sides in by_path.values():
        sides.sort(key=lambda side: side[:2])
        for (_, a, old), (_, b, new) in zip(sides, sides[1:]):
            if old.source is new.source:
                continue
            for first, gone, other, came in differences(old.source, new.source):
                kind = 'added' if not gone else 'removed' if not came else 'changed'
                found[kind, a, b, first, other] = [lines(cache, ed, pane, at, count) for ed, pane, at, count in
                                                   ((old, a, first, gone), (new, b, other, came))]


def lines(cache, ed, pane, first, count):
    """The rectangle of `count` lines from `first` in an editor, as wide as its text area. No lines: the
    seam above `first`, where the other side's lines would go."""
    rows, lh = ed.rows, ed.lh
    top = (rows.row(first) if first < ed.doc.lines else rows.count) * lh
    bottom = (rows.row(first + count - 1) + 1) * lh if count else top
    return within(cache, ed, pane, ed.gutter + ed.scroll_x, ed.gutter + ed.scroll_x + 8192., top, bottom)


def hue(identity, alpha):
    """A colour of its own for each place, the same on every frame and launch: Rec. 2020, a little above white."""
    red, green, blue = colorsys.hsv_to_rgb(crc32(repr(identity[1:]).encode()) % 360 / 360., .55, 1.15)
    return red, green, blue, alpha


def ribbon(dl, a, b, colour, fill, framed):
    """A curve from `a`'s near side to `b`'s. `fill`: the alpha of a band between their heights (0: none,
    and the curve runs along their feet, as an underline: a key's label stays readable). `framed`: both
    ends are outlined."""
    if a[0] > b[0]:
        a, b = b, a
    apart = b[0] >= a[2]
    x0, x1 = a[2], b[0] if apart else b[2]
    bend = (x1 - x0) * .5 if apart else BEND
    c0, c1 = x0 + bend, x1 - bend if apart else x1 + bend
    if fill:
        band, was = colour[:3] + (fill,), None
        for step in range(STEPS + 1):
            t = step / STEPS
            u = 1. - t
            x = u * u * u * x0 + 3. * u * u * t * c0 + 3. * u * t * t * c1 + t * t * t * x1
            blend = 3. * u * t * t + t * t * t
            now = x, a[1] + (b[1] - a[1]) * blend, a[3] + (b[3] - a[3]) * blend
            if was is not None:
                dl.add_quad_filled(was[0], was[1], now[0], now[1], now[0], now[2], was[0], was[2], band)
            was = now
    if framed:
        for rect in (a, b):
            dl.add_rect(rect[0] - 1., rect[1], rect[2] + 1., rect[3], colour, 2.)
    ya, yb = ((a[1] + a[3]) * .5, (b[1] + b[3]) * .5) if fill else (a[3] - 1., b[3] - 1.)
    dl.add_bezier_cubic(x0, ya, c0, ya, c1, yb, x1, yb, colour, 2. if framed else 1.25)


def paint(cache, dl, origin):
    """Draw the links of this surface over its views. Called by `RetainedGui.present`."""
    if MODE is None:
        return
    editors = panes(cache)
    if not (cache.places or cache.flows or cache.reads or len(editors) > 1):
        return
    owners, texts = {}, {}
    found = ends(cache, editors, owners, texts)
    if cache.flows:
        flows(cache, found, owners)
    if len(editors) > 1:
        revisions(cache, editors, found)
    ox, oy = origin
    x, y = cache.imgui.get_mouse_pos()
    x, y = x - ox, y - oy
    for identity, rects in found.items():
        if len(rects) < 2:
            continue
        over = any(left <= x < right and top <= y < bottom for left, top, right, bottom in rects)
        if not over and MODE != 'all':
            continue
        if over and identity in texts and cache.imgui.is_mouse_clicked(2):
            # A middle click on either end of a value of code: its editors go to it (folds open, scrolled to, flashed).
            source, (low, _) = texts[identity]
            line, column = source.native.place(low)
            source.jump(line + 1, column)
        rects = [(left + ox, top + oy, right + ox, bottom + oy) for left, top, right, bottom in rects]
        tint = KINDS.get(identity[0])
        if tint is not None:
            # Two revisions: the lines are washed on both sides and the band between them is all there is.
            for left, top, right, bottom in rects:
                dl.add_rect_filled(left, top, right, max(bottom, top + 1.), tint + (FILL if over else WASH,))
            ribbon(dl, rects[0], rects[1], tint + (FAINT,), FILL if over else WASH, False)
            continue
        # A place's own ends are a chain from left to right; a flow fans out from the view that edited.
        chain = identity[0] != 'flow' and sorted(rects)
        for at, other in enumerate(rects[1:]):
            a, b = (chain[at], chain[at + 1]) if chain else (rects[0], other)
            # An end scrolled out of its view stands on that view's edge, with no height: half as strong.
            seen = min(a[3] - a[1], b[3] - b[1]) >= 1.
            ribbon(dl, a, b, hue(identity, (FULL if over else FAINT) * (1. if seen else .5)), FILL * over, over)
