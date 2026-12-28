"""What the editor knows of Python text: syntax colours, word and indent
steps, comment toggling, paste reindent, folds, number and colour tokens,
and completion (context, ranking, snippets, members, signatures, import
shortcuts and fixes).

Pure functions over a string and an offset, plus the completion helpers that
keep their caches on whatever attribute bag they are given (`suggest.Bag`).
`syntax.tools()` loads this module; edit.py, keys.py, suggest.py, lookup.py
and the editor view call into it. Levers: `COLORS` for the palette,
`Toggles.TextEditor.AC_SNIPPETS` for snippets, `_AC_MAX_ROWS` and
`_AC_MAX_IMPORT_ROWS` for list sizes.
"""
import bisect
import re

from meltygui import save
from meltygui.hdr_color import unpack_color


def _hex(h):
    """Convert a hex default to the editor's RGBA tuple."""
    r = int(h[1:3], 16)
    g = int(h[3:5], 16)
    b = int(h[5:7], 16)
    return (r / 255.0, g / 255.0, b / 255.0, 1.0)


COLORS = save({
    'default': _hex('#a9b7c6'),  # Token (from Darcula)
    'keyword': _hex('#cc7832'),  # Keyword
    'keyword_const': _hex('#cc7832'),  # Keyword.Constant (None)
    'bool': _hex('#cc7832'),  # True/False - own key so color highlighting can target them
    'def': _hex('#cc7832'),  # bare `def` keyword - own key so token_views can target defs
    'operator_word': _hex('#cc7832'),  # Operator.Word (and, or, not, in, is)
    'builtin_pseudo': _hex('#94558d'),  # Name.Builtin.Pseudo (self, cls)
    'builtin': _hex('#8583cf'),  # Name.Builtin (len, isinstance, str, Exception, ...) - Darcula light purple
    'def_name': _hex('#56a8f5'),  # Name.Function (declaration) — IntelliJ Dark blue
    'decorator': _hex('#bbb529'),  # Name.Decorator
    'string': _hex('#6a8759'),  # String
    'string_doc': _hex('#629755'),  # String.Doc (docstrings)
    # f-string replacement-field punctuation: `{` `}`, the `!r` conversion and the
    # `:` opening the format spec (IntelliJ paints these keyword orange). The
    # expression between them gets ordinary code kinds, the spec stays 'string'.
    'fstring_delim': _hex('#cc7832'),
    'kwarg': _hex('#aa4926'),  # the name of a keyword argument in a call (native editor: colour.rs); Darcula's red
    'comment': _hex('#5e6265'),  # Comment - muted & darker so comments recede
    'line_no': _hex('#808080'),  # Gutter numbers keep the old comment color
    'number': _hex('#6897bb'),  # Number
    'color3': _hex('#6897bb'),  # merged color tuple `(r, g, b[, a])` (fallback text color)
    'colorhex': _hex('#6a8759'),  # a string literal that IS a hex color (`'#8888c6'`) - string color, swatch beside it
    'icon': _hex('#56b6c2'),  # Font Awesome / PUA glyph (cyan, distinct from strings)
}, to_code=True)


WORD_DELIMITERS = ' \t\n\r,.;:!?()[]{}\'\"=+-*/<>@#$%^&|~`\\'


_AC_MAX_ROWS = 40  # cap so a huge file can't render a million-row popup


def _completion_context(text, cursor):
    """The completion site at `cursor`: the identifier `prefix` being typed, the
    `anchor` index where it starts (== cursor when there's no prefix yet), and
    whether the char just before the prefix is a `.` (attribute access). The
    anchor is the span an accepted suggestion overwrites.

    Bounded backward scan, NOT `_PREFIX_RE.search(text[:cursor])`: a
    `...$`-anchored search walks the regex engine over every position from 0,
    O(buffer) — measured 6.1ms per call on a 120KB buffer, and this runs
    every focused frame (it WAS the editor's mystery per-frame keyboard
    cost). Semantics preserved: the trailing word-char run, started at its
    leftmost letter/underscore (digits can't open an identifier) — with one
    deliberate divergence: the regex's `$` also matched before a trailing
    newline, so a caret at the START of a line inherited the previous line's
    last identifier as its prefix (an accepted pick would have overwritten
    text on the line above). Here a caret after '\\n' gets the correct empty
    prefix."""
    i = cursor
    lo = max(0, cursor - 512)   # names are short; bound the walk
    while i > lo and (text[i - 1].isalnum() or text[i - 1] == '_'):
        i -= 1
    while i < cursor and not (text[i].isalpha() or text[i] == '_'):
        i += 1
    prefix = text[i:cursor]
    anchor = cursor - len(prefix)
    if anchor - 1 >= 0 and len(text) > anchor - 1:
        dot_trigger = anchor > 0 and text[anchor - 1] == "."
        return prefix, anchor, dot_trigger
    else:
        return prefix, anchor, False


# Flattened snippet map, memoized on the Toggles.TextEditor.AC_SNIPPETS dict:
# (memo key, {trigger: [Snippet]}, max trigger len). Rebuilt when a hotswap /
# live edit changes the dict, so new shortcuts work on the next keystroke.
_SNIP_FLAT = (None, {}, 0)


def _snippet_triggers():
    """{trigger: [Snippet]} from Toggles.TextEditor.AC_SNIPPETS. Keys may be
    one trigger string or a tuple of alias triggers; values a Snippet or a
    list of them."""
    global _SNIP_FLAT
    from meltygui.core.runtime.toggles import Toggles
    m = Toggles.TextEditor.AC_SNIPPETS or {}
    key = (id(m), len(m))
    if _SNIP_FLAT[0] != key:
        import dataclasses
        flat = {}
        for k, v in m.items():
            snips = list(v) if isinstance(v, (list, tuple)) else [v]
            keys = (k,) if isinstance(k, str) else tuple(str(t) for t in k)
            # Empty labels fall back to the key's word-like trigger (the
            # natural row name for ("white", "(")), else the insert text -
            # labels are the row identity (popup items / accept lookup), so
            # entries sharing a label must not collapse onto ''.
            word = next((t for t in keys if t.replace("_", "").isalnum()), None)
            snips = [dataclasses.replace(s, label=(word or s.insert))
                     if not s.label else s for s in snips]
            for trig in keys:
                flat.setdefault(trig, []).extend(snips)
        _SNIP_FLAT = (key, flat, max((len(t) for t in flat), default=0))
    return _SNIP_FLAT[1]


def _snippet_context(ds, text, cursor, changed):
    """The armed snippet-trigger site at `cursor`, or None. Arms on the edit
    that leaves a trigger ending exactly at the caret; stays armed — the
    chars typed after the trigger become the popup's filter prefix — until
    the caret leaves the site, the trigger text changes under it, or the
    prefix stops looking like a filter (newline / >40 chars). Deliberately
    NOT gated on comments/strings: comment templates ('#[') are the point.
    Returns (trigger_start, filter_prefix, [Snippet])."""
    trigs = _snippet_triggers()
    if not trigs:
        ds._ac_snip_site = None
        return None
    site = getattr(ds, "_ac_snip_site", None)
    if changed:
        head = text[max(0, cursor - _SNIP_FLAT[2]):cursor]
        for t in trigs:
            if not head.endswith(t):
                continue
            start = cursor - len(t)
            # Word boundary: an identifier-char trigger ('t') must not arm
            # mid-word - typing 'tint' would otherwise treat its last 't' as
            # a fresh trigger and accept would splice inside the word
            # ('tintint=('). Symbol triggers ('#[') arm anywhere.
            if (t and (t[0].isalnum() or t[0] == "_") and start > 0
                    and (text[start - 1].isalnum() or text[start - 1] == "_")):
                continue
            site = (start, t)
            break
    if site is None:
        return None
    start, t = site
    end = start + len(t)
    if (start < 0 or text[start:end] != t or cursor < end
            or cursor - end > 40):
        ds._ac_snip_site = None
        return None
    pfx = text[end:cursor]
    if "\n" in pfx:
        ds._ac_snip_site = None
        return None
    ds._ac_snip_site = site
    return start, pfx, trigs[t]


def _punct_run(s):
    """True when `s` is nothing but punctuation — the only characters the
    snippet overtype dedupe may drop (brackets/closers), never content."""
    return bool(s) and all(not c.isalnum() and not c.isspace() and c != "_"
                           for c in s)


_BRACKET_OF = {")": "(", "]": "[", "}": "{"}


def _unmatched_openers(s):
    """{opener: count} of unmatched (, [, { in `s` — the overtype credits a
    replaced span / head trim contributes (see _ac_pick_insert)."""
    counts = {"(": 0, "[": 0, "{": 0}
    for c in s:
        if c in counts:
            counts[c] += 1
        else:
            o = _BRACKET_OF.get(c)
            if o and counts[o] > 0:
                counts[o] -= 1
    return counts


def _ac_pick_insert(ds, pick, following="", preceding="", replaced="",
                    line_prefix=None):
    """(text_to_insert, caret_offset) for an accepted popup pick: a snippet's
    template (with $0 stripped, caret at its position) when `pick` is one of
    the current popup's snippet rows, else the identifier itself.

    `preceding`/`following` are the buffer text just around the replaced
    span. Overtype dedupe for chaining snippets inside existing structure:
    drop the longest PUNCTUATION prefix of the template already sitting
    before the span ('(1.0…' typed inside 'tint=(' must not double the
    paren) and the longest punctuation tail the following text already
    starts with (')]' closers). With a $0 the tail scan stays behind the
    caret; without one the whole template end is eligible and the caret
    lands before the pre-existing closers."""
    snips = getattr(ds, "_ac_snips", None)
    sn = snips.get(pick) if snips else None
    if sn is None:
        return pick, len(pick), []
    ins = sn.insert
    # Multi-line snippets auto-indent like paste does (_reindent_paste):
    # first line over the trigger site, later lines re-indented up to it.
    # `line_prefix` is the text before the anchor on its line - pure
    # whitespace anchors there (the paste rule); a mid-line site anchors the
    # continuation lines to the anchor COLUMN instead. Runs BEFORE the $0
    # extraction so the caret lands correctly in the re-indented text.
    if "\n" in ins and line_prefix is not None:
        target = (line_prefix if not line_prefix.strip()
                  else " " * len(line_prefix))
        ins = _reindent_paste(ins, target)
    # Tab stops: $0...$9 mark caret positions, visited in NUMERIC order (the
    # first is where accept leaves the caret; Tab hops between the rest -
    # see the tab_stop handler in the key logic). All markers are stripped;
    # offsets are into the stripped text.
    _marks = [(int(m.group(1)), m.start()) for m in re.finditer(r"\$(\d)", ins)]
    had_caret = bool(_marks)
    if had_caret:
        _off = {}
        for idx, (n, p) in enumerate(sorted(_marks, key=lambda t: t[1])):
            _off.setdefault(n, p - 2 * idx)
        ins = re.sub(r"\$(\d)", "", ins)
        stops = [_off[n] for n in sorted(_off)]
    else:
        stops = [len(ins)]
    # Bracket credits: a template CLOSER may only be deduped against the
    # following text when its opener is double-provided - the following
    # closer must be genuinely free, not the closer of an existing bracket
    # (accepting 'tint=(...)' inside `f(tint|)` must not drop ')', or f( ends
    # up unclosed). Credits come from unmatched openers in the REPLACED span
    # (the '# [' trigger being re-inserted frees its old ']') and from
    # head-trimmed openers (the '(' we skipped re-insertion frees one ')').
    credits = _unmatched_openers(replaced)
    if preceding:
        for k in range(min(len(ins), len(preceding)), 0, -1):
            head = ins[:k]
            if _punct_run(head) and preceding.endswith(head):
                for c in head:
                    if c in credits:
                        credits[c] += 1
                ins = ins[k:]
                stops = [max(0, s - k) for s in stops]
                break
    tail = ins[max(stops):] if had_caret else ins
    if tail and following:
        for k in range(len(tail), 0, -1):
            t = tail[-k:]
            if not (_punct_run(t) and following.startswith(t)):
                continue
            need = {}
            for c in t:
                o = _BRACKET_OF.get(c)
                if o:
                    need[o] = need.get(o, 0) + 1
            if all(credits.get(o, 0) >= n for o, n in need.items()):
                ins = ins[:len(ins) - k]
                break
    stops = [min(s, len(ins)) for s in stops]
    return ins, stops[0], stops[1:]


def _filter_completions(pool, prefix, users=None, tints=None, keep_exact=False):
    """Prefix matches first; scope outranks tint and popularity within a group.

    Automatic suggestions stop at a complete symbol. Ctrl+Space can explicitly
    ask for alternatives, including the exact symbol. Unclassified exact names
    are only the incomplete token echoed by the fallback scan.
    """
    exact = [(n, k) for (n, k) in pool if n == prefix and k != "name"]
    if exact and not keep_exact:
        return []  # a complete symbol must not steal the next newline
    rows = [(n, k) for (n, k) in pool if n != prefix]
    if not prefix:
        # Empty prefix only happens right after a '.', where a pile of dunders is
        # noise - hide them (typing a leading '_' brings them back via the else).
        groups = [[(n, k) for n, k in rows if not n.startswith("_")]]
    else:
        p = prefix.lower()
        groups = [[(n, k) for n, k in rows if n.lower().startswith(p)],
                  [(n, k) for n, k in rows if p in n.lower() and not n.lower().startswith(p)]]
    def _key(row):
        n, kind = row
        scope_rank = (0 if kind in {"param", "local"} else
                      1 if kind == "name" else
                      3 if kind in {"builtin", "kw", "auto_import"} else 2)
        tinted = 0 if (tints and n in tints) else 1
        count = users.get(n, 0) if users else 0
        return (scope_rank, tinted, -count)
    for group in groups:
        group.sort(key=_key)
    ranked = exact + [r for g in groups for r in g]
    return ranked[:_AC_MAX_ROWS]


def _completion_replace_end(text, cursor, pick, snippets=None):
    """Replace a whole identifier, but leave snippet punctuation untouched.

    Runs only on acceptance; the scan touches the word, never the file.
    """
    if snippets and pick in snippets:
        return cursor
    while cursor < len(text) and (text[cursor].isalnum() or text[cursor] == '_'):
        cursor += 1
    return cursor


# Name-DEFINING keywords: an identifier typed right after one is a NEW name
# (`def foo`, `for x`, `open() as f`)); nothing can complete a name being
# invented, so the auto-popup stays quiet there. NOT in the set: with/del/
# except/global/nonlocal - those are followed by names that already exist.
# import/from lines are handled separately (they route to jedi, which
# completes module paths natively).
_DEF_SITE_KEYWORDS = {"def", "class", "for", "as", "lambda"}


def _defining_keyword_before(text, anchor):
    """True when the word immediately left of `anchor` (skipping spaces/tabs) is
    a name-DEFINING keyword — the caret is naming something new."""
    i = anchor
    while i > 0 and text[i - 1] in " \t":
        i -= 1
    j = i
    while j > 0 and (text[j - 1].isalnum() or text[j - 1] == "_"):
        j -= 1
    return text[j:i] in _DEF_SITE_KEYWORDS


_IMPORT_LINE_RE = re.compile(r'\s*(from|import)\s')


def _import_line_context(text, anchor): 
    """True when `anchor` sits on an import-statement line. Bare identifiers
    there are module names / import targets — names the static scope pool can't
    know — so the caller routes them to jedi (which completes import statements
    natively, full-file mode). Parenthesized multi-line import bodies aren't
    detected (their lines don't start with from/import); those fall back to the
    scope pool, which is merely unhelpful, not wrong."""
    ls = _get_line_start(text, anchor)
    return _IMPORT_LINE_RE.match(text, ls, anchor) is not None


def _line_lex_at(text, idx, offs, line_open):
    """Line-local lex state at `idx`: (in_str, hash_idx) — the still-open
    string opener (or None) and the index of the '#' that opened a comment
    covering `idx` (or None; at most one is non-None). Resumes from the
    per-line string state (`line_open`, same source as the tokenizer) and
    scans only [line_start, idx). An f-string counts as string even inside
    its {braces} — a rare miss for the callers, never a false positive."""
    li = bisect.bisect_right(offs, idx) - 1
    i = offs[li] if 0 <= li < len(offs) else 0
    opener = line_open[li] if 0 <= li < len(line_open) else None
    in_str = opener[0] if opener else None    # the quote that would close it
    while i < idx:
        c = text[i]
        if in_str is not None:
            if len(in_str) == 3:
                if text.startswith(in_str, i):
                    in_str = None
                    i += 3
                    continue
                i += 1
            else:
                if c == "\\":
                    i += 2
                    continue
                if c == in_str or c == "\n":
                    in_str = None   # newline ends an unterminated single-quote
                i += 1
            continue
        if c == "#":
            return None, i                    # rest of the line is comment
        if c in "\"'":
            if text.startswith(c * 3, i):
                in_str = c * 3
                i += 3
            else:
                in_str = c
                i += 1
            continue
        i += 1
    return in_str, None


def _comment_continuation(text, pos, stop, offs, line_open):
    """(indent, marker) to re-open a comment being split by Enter at `pos`, or
    None when the split isn't mid-comment. `marker` is the comment's own '#'
    run plus its trailing space (`# `, `## `, bare `#`), `indent` the '#'s
    column — so a trailing comment after code re-anchors under its '#' rather
    than the statement's indent. None when the caret still sits inside the
    marker itself (the moved-down tail already starts with '#'). `stop` is the
    current line's end index (exclusive)."""
    h = _line_lex_at(text, pos, offs, line_open)[1]
    if h is None:
        return None
    ce = h
    while ce < stop and text[ce] == '#':
        ce += 1
    if ce < stop and text[ce] == ' ':
        ce += 1
    if pos < ce:
        return None
    return h - _get_line_start(text, pos), text[h:ce]


_STR_PREFIX_CHARS = frozenset('rRbBfFuU')


def _string_split(text, pos, stop, offs, line_open):
    """Enter inside a SINGLE-quoted string literal: (new_text, new_caret) that
    keeps the buffer valid Python, or None when the split isn't mid-string
    (or can't be made safely). The literal is closed at the caret and
    reopened on the next line with the same prefix + quote (`f"…"` stays an
    f-string), aligned under the original opener — implicit concatenation.
    When the literal isn't already inside an open (, [ or {, it is wrapped
    in parentheses (inserted before the prefix and after the closing quote)
    so the continuation line parses. Triple-quoted strings are left to the
    plain newline path (a raw newline is already valid there). Declines
    (None) when the caret follows an odd run of backslashes (splitting
    would orphan an escape) or the literal has no closer on this line
    (already broken — nothing to keep valid)."""
    in_str, _h = _line_lex_at(text, pos, offs, line_open)
    if in_str is None or len(in_str) != 1:
        return None
    ls = _get_line_start(text, pos)
    # Opener: the unescaped `in_str` quote nearest before pos on this line.
    # _line_lex_at already proved pos is inside a string opened on this line
    # (single-quote state never survives a newline), so re-scan forwards from
    # the line start with the same rules to locate it.
    i, q_at, cur = ls, None, None
    while i < pos:
        c = text[i]
        if cur is not None:
            if c == '\\':
                i += 2
                continue
            if c == cur:
                cur = None
            i += 1
            continue
        if c == '#':
            return None
        if c in '\'"':
            if text.startswith(c * 3, i):
                return None          # triple inside the scan - leave it
            cur, q_at = c, i
        i += 1
    if cur is None or q_at is None:
        return None
    # Odd backslash run right before the caret → the split would orphan it.
    bs = 0
    while pos - 1 - bs >= q_at + 1 and text[pos - 1 - bs] == '\\':
        bs += 1
    if bs % 2:
        return None
    # Closer on this line (escape-aware); none → already unterminated.
    j, close_at = pos, None
    while j < stop:
        c = text[j]
        if c == '\\':
            j += 2
            continue
        if c == in_str:
            close_at = j
            break
        j += 1
    if close_at is None:
        return None
    # Any prefix (f / rb / ...) immediately before the opener.
    ps = q_at
    while ps > ls and text[ps - 1] in _STR_PREFIX_CHARS:
        ps -= 1
    if ps > ls and (text[ps - 1].isalnum() or text[ps - 1] == '_'):
        ps = q_at                     # identifier char before it: not a prefix
    prefix = text[ps:q_at]
    wrap = _unclosed_opener(text, ps) is None
    col = ps - ls + (1 if wrap else 0)
    head = text[:ps] + ('(' if wrap else '') + text[ps:pos] + in_str
    cont = '\n' + ' ' * col + prefix + in_str
    tail = text[pos:close_at + 1] + (')' if wrap else '') + text[close_at + 1:]
    return head + cont + tail, len(head) + len(cont)


# First top-level def in the buffer - a function span's own def sits at column
# 0 (spans keep file indentation, so a method in a class span won't match).
_DEF_NAME_RE = re.compile(r'^def\s+(\w+)', re.MULTILINE)


def _ac_live_context(ds, text, address):
    """(module_globals, live_func) for the text being edited: the live module
    the file at `address.path` is loaded as (hotswap-aware: the richest of its
    module identities, `code_checks._module_for`) and the live function of
    the text's first top-level ``def`` (its FuncsMetadata carries the scope
    types seen at run time). Cached on the bag per (path, start); a file that
    isn't imported caches (None, None) and the dot path falls through to jedi."""
    if address is None or getattr(address, "path", None) is None:
        return None, None
    key = (str(address.path), getattr(address, "start", None))
    if getattr(ds, '_ac_live_ctx_key', None) == key:
        return ds._ac_live_ctx
    from meltygui.code.code_checks import _module_for
    ns = func = None
    try:
        mod = _module_for(address.path)
        if mod is not None:
            ns = vars(mod)
            m = _DEF_NAME_RE.search(text)
            if m:
                func = ns.get(m.group(1))
    except Exception:
        pass
    ds._ac_live_ctx = (ns, func)
    ds._ac_live_ctx_key = key
    return ns, func


# jedi completion `.type` → our kind mapping.
_JEDI_KIND = {"module": "module", "class": "class", "function": "func",
              "instance": "var", "statement": "var", "param": "param",
              "property": "member", "keyword": "kw", "path": "path"}


def _ensure_member_completions(ds, text, anchor, address=None):
    """Type-aware member candidates for the dotted receiver ending at `anchor`
    (index just past the '.'), or for the import statement the anchor sits in.
    Resolution ladder, cheapest first:
      1. LIVE — the receiver is getattr-walked from the edited file's live
         module namespace / builtins, or the edited function's runtime-observed
         scope types (FuncsMetadata). Synchronous, exact, chainable: `imgui.`,
         `Melty.cache.`, any module-level name answers instantly, no subprocess.
      2. JEDI — full-file static inference in the background pool (`self.`,
         locals built from project classes, import lines). Submits ONE job per
         receiver context, polls without blocking.
    Returns (members, pending): `members` is an ordered [(name, kind)] once
    ready (else None); `pending` is True while a jedi job is in flight, so the
    caller keeps the body repainting to poll it. The receiver key is anchored at
    the '.', so it's stable while the user types the member stem — one
    resolution, local filtering."""
    line0, col = _index_to_line_col(text, anchor)
    line_start = _get_line_start(text, anchor)
    key = (line0, text[line_start:anchor])   # the receiver expression on this line

    if getattr(ds, '_ac_jedi_done_key', None) == key:
        if ds._ac_jedi_members:
            return ds._ac_jedi_members, False
        # Cached EMPTY result: it may predate the receiver existing in the
        # live module (a just-added import resolved to nothing at the time).
        # Drop the latch and fall through - the live-ns walk below is cheap
        # and answers the moment the receiver appears; jedi is NOT resubmitted
        # for an unchanged key (_ac_jedi_req_key still matches), so an
        # unresolvable receiver doesn't loop.
        ds._ac_jedi_done_key = None

    if text[max(anchor - 1, 0):anchor] == ".":
        from meltygui.core.rendering.func_metadata import member_completions
        from meltygui.core.rendering.func_metadata import _receiver_before
        rcv = _receiver_before(text, anchor)
        # A receiver head followed by )/]/quote is a call/index/literal access
        # (`foo().cache.`) - its NAME means nothing in the module namespace, so
        # only jedi (which infers the real type) may answer it.
        head_start = anchor - 1 - len(rcv)
        if rcv and (head_start < 1 or text[head_start - 1] not in ")]\"'"):
            ns, func = _ac_live_context(ds, text, address)
            if ns is not None or func is not None:
                try:
                    rows = member_completions(func, rcv, globals_ns=ns)
                except Exception:
                    rows = []
                if rows:
                    ds._ac_jedi_members = rows
                    ds._ac_jedi_done_key = key
                    ds._ac_jedi_future = None
                    return rows, False

    if getattr(ds, '_ac_jedi_req_key', None) != key:
        # Receiver changed - request new completions (drops any stale future).
        # The done-callback wakes us once when it lands; no per-frame polling.
        from meltygui.code.completion import submit_member_completion
        ds._ac_jedi_future = submit_member_completion(text, line0, col, address)
        ds._ac_jedi_req_key = key

    fut = getattr(ds, '_ac_jedi_future', None)
    if fut is None:
        return None, False        # pool e
    if not fut.done():
        return None, True         # still computing - the done-callback will wake us
    try:
        raw = fut.result()
    except Exception:
        raw = []
    ds._ac_jedi_members = [(name, _JEDI_KIND.get(jtype, jtype)) for name, jtype in raw]
    ds._ac_jedi_done_key = key
    ds._ac_jedi_future = None
    return ds._ac_jedi_members, False


def _call_context(text, cursor):
    """For the innermost call whose parens enclose `cursor`, return
    (open_paren_index, arg_index); else (None, 0). arg_index counts top-level
    commas between the '(' and the caret. Bracket/brace literals at the cursor's
    level (a list/dict, not a call) return None. Scan is bounded for big buffers."""
    depth = 0
    commas = 0
    i = cursor - 1
    limit = max(0, cursor - 4000)
    if i >= len(text):
        return (None, 0)
    while i >= limit:
        c = text[i]
        if c in ")]}":
            depth += 1
        elif c in "([{":
            if depth == 0:
                return (i, commas) if c == "(" else (None, 0)
            depth -= 1
        elif c == "," and depth == 0:
            commas += 1
        i -= 1
    return (None, 0)


def _callee_at(text, open_paren):
    """The call expression directly before `open_paren` (e.g. 'imgui.text'),
    or '' if a non-identifier precedes the paren (a grouping paren, not a call)."""
    k = open_paren - 1
    while k >= 0 and (text[k].isalnum() or text[k] in "_."):
        k -= 1
    return text[k + 1:open_paren]


def _param_name(s):
    """Reduce a jedi param string to just its name, across the two formats jedi
    emits: python 'name: ann=default' / '*args' and C-style (pyimgui) 'type name'
    / 'Type name=default'. We show names only, so strip annotations/defaults."""
    s = s.split("=", 1)[0].strip()
    if ":" in s:                       # python: 'name: annotation'
        return s.split(":", 1)[0].strip().lstrip("*")
    parts = s.split()                  # C-style 'type name' (or a bare name)
    return (parts[-1] if parts else s).lstrip("*")


def _param_type(s):
    """The type annotation from a jedi param string, or '' if none. Mirror of
    _param_name for the two formats: python 'name: ann' → ann; C-style 'type
    name' → type; bare 'name' → ''."""
    s = s.split("=", 1)[0].strip()
    if ":" in s:                       # python: 'name: annotation'
        return s.split(":", 1)[1].strip()
    parts = s.split()                  # C-style 'type name'
    return " ".join(parts[:-1]) if len(parts) > 1 else ""


def _ensure_signature_help(ds, text, open_paren, cursor, address=None):
    """Signature of the call whose '(' is at `open_paren`, via jedi (async, same
    pool + full-file/fallback context as completion — with an `address`, src and
    self. callees resolve too). Submits ONE job per callee (keyed at the paren,
    stable while typing args), polls without blocking, and returns
    (name, [param_names]) once ready, else None."""
    callee = _callee_at(text, open_paren)
    if not callee:
        return None
    key = (open_paren, callee)
    if getattr(ds, '_ac_sig_done_key', None) == key:
        return ds._ac_sig_data
    if getattr(ds, '_ac_sig_req_key', None) != key:
        from meltygui.code.completion import submit_signature_help
        line0, col = _index_to_line_col(text, cursor)
        ds._ac_sig_future = submit_signature_help(text, line0, col, address)
        ds._ac_sig_req_key = key
    fut = getattr(ds, '_ac_sig_future', None)
    if fut is None:
        return None
    if not fut.done():
        return None           # still computing - the done-callback will wake us
    try:
        raw = fut.result()
    except Exception:
        raw = []
    # Names for every param (compact), plus the parallel type list so the hint
    # can annotate just the ACTIVE param with its type. The job hands back
    # richer 'type name=default' strings; we split them here.
    if raw:
        _ps = raw[0][1]
        ds._ac_sig_data = (raw[0][0], [_param_name(p) for p in _ps],
                           [_param_type(p) for p in _ps])
    else:
        ds._ac_sig_data = None
    ds._ac_sig_done_key = key
    ds._ac_sig_future = None
    return ds._ac_sig_data


GENERIC_ICON = "\uf005"  # star - the placeholder Ctrl+I inserts; pick the real one from the dropdown


def _parse_number_token(s):
    """Classify a numeric literal token. Returns (kind, value, fmt_back, disp)
    where kind is 'int' | 'float' | None (unparseable — render as plain text),
    fmt_back turns the dragged value back into source text matching the
    literal's original shape, and disp is the drag widget's printf format:
    - hex/oct/bin ints keep their base
    - e-notation floats round-trip through '%g' to keep the exponent form
    - plain floats keep the original number of decimal places (min 1, max 6)
    The token may carry a merged unary sign (`-5`, `+0.5` — see tokenize), so
    base-prefix detection looks past it; int()/float()/hex() all take signs."""
    low = s.lower()
    body = low[1:] if low[:1] in '+-' else low
    try:
        if body.startswith(('0x', '0o', '0b')):
            return 'int', int(s, 0), {'0x': hex, '0o': oct, '0b': bin}[body[:2]], '%d'
        if 'e' in body:
            return 'float', float(s), lambda v: '%g' % v, '%g'
        if '.' in s:
            prec = min(6, max(1, len(s.split('.', 1)[1])))
            return 'float', float(s), lambda v, p=prec: f"{v:.{p}f}", f'%.{prec}f'
        return 'int', int(s), str, '%d'
    except (ValueError, KeyError):
        return None, None, None, None


def _parse_hex_color(s):
    """`'#rgb'` / `'#rrggbb'` / `'#rrggbbaa'` (quotes included) → list of
    0..1 floats, or None."""
    body = s[2:-1]
    if len(body) == 3:
        body = ''.join(c * 2 for c in body)
    try:
        return [int(body[i:i + 2], 16) / 255.0 for i in range(0, len(body), 2)]
    except ValueError:
        return None


# (packed_abgr, rgb_tuple, k_milli) -> packed. Syntax colors × tint colors ×
# a handful of k values - tiny, bounded; cleared if it ever balloons.
_GLYPH_MIX_CACHE = {}


def _mix_packed(packed, rgb, k):
    """Lerp a packed-ABGR glyph color `k` of the way toward `rgb` (0..1
    floats), keeping alpha — the ever-so-slight text tinting that unifies
    glyphs with the wash behind them."""
    key = (packed, rgb, int(k * 1000))
    got = _GLYPH_MIX_CACHE.get(key)
    if got is not None:
        return got
    r, g, b, a = unpack_color(packed)
    r += (rgb[0] - r) * k
    g += (rgb[1] - g) * k
    b += (rgb[2] - b) * k
    out = (r, g, b, a)
    if len(_GLYPH_MIX_CACHE) > 4096:
        _GLYPH_MIX_CACHE.clear()
    _GLYPH_MIX_CACHE[key] = out
    return out


_LINE_STARTS_CACHE: dict = {}   # id(text) -> (text, [line-start char offsets])


def _line_starts(text):
    """Char index where each line begins, memoized by text IDENTITY. The editor
    renders one buffer in tight per-span loops, so this is ~always a hit; the id
    key is guarded by holding the text ref (`e[0] is text`) so a GC'd id can't
    alias a different string. Turns _index_to_line_col / _line_col_to_index from
    O(index)/O(line) buffer scans into O(log n) bisects — the usage-wash loop
    calls them per span EVERY frame, so on a long buffer with many spans the old
    scan was O(spans x buffer) (the add-a-line frame-time blowup)."""
    e = _LINE_STARTS_CACHE.get(id(text))
    if e is not None and e[0] is text:
        return e[1]
    starts = [0]
    ap = starts.append
    i = text.find('\n')
    while i != -1:
        ap(i + 1)
        i = text.find('\n', i + 1)
    if id(text) not in _LINE_STARTS_CACHE and len(_LINE_STARTS_CACHE) >= 16:
        del _LINE_STARTS_CACHE[next(iter(_LINE_STARTS_CACHE))]
    _LINE_STARTS_CACHE[id(text)] = (text, starts)
    return starts


def _index_to_line_col(text, index):
    starts = _line_starts(text)
    line = bisect.bisect_right(starts, index) - 1
    if line < 0:
        line = 0
    return line, index - starts[line]


def _get_line_start(text, index):
    nl = text.rfind('\n', 0, index)
    return nl + 1 if nl != -1 else 0


def _get_line_end(text, index):
    nl = text.find('\n', index)
    return nl if nl != -1 else len(text)


def _word_boundary_left(text, pos):
    if pos <= 0:
        return 0
    pos -= 1
    while pos > 0 and text[pos] in WORD_DELIMITERS:
        pos -= 1
    while pos > 0 and text[pos - 1] not in WORD_DELIMITERS:
        pos -= 1
    return pos


def _word_boundary_right(text, pos):
    n = len(text)
    if pos >= n:
        return n
    while pos < n and text[pos] in WORD_DELIMITERS:
        pos += 1
    while pos < n and text[pos] not in WORD_DELIMITERS:
        pos += 1
    return pos


# Brackets select one-at-a-time even when adjacent (so '{ ['' etc. are
# separately selectable), while runs of other punctuation (==, +=, ...) group.
SOLO_CHARS = '(){}[]'


def _char_class(c):
    """Character class for double-click selection units. Runs of the same class
    select together; newlines and brackets are one char per unit."""
    if c in SOLO_CHARS:
        return 'solo'
    if c.isalnum() or c == '_':
        return 'word'
    if c == '\n':
        return 'nl'
    if c in ' \t\r':
        return 'space'
    return 'punct'


def _select_unit_left(text, pos):
    """Start of the click-selection unit containing `pos`.

    Unlike _word_boundary_left (word navigation, which skips over punctuation to
    the next identifier), this anchors on the character under the caret and
    grows a run of its own class — so a lone '{' or '(', a run of operators, a
    blank-line newline, or a stretch of spaces is each selectable on its own.
    """
    n = len(text)
    if pos <= 0:
        return 0
    i = pos if pos < n else pos - 1
    cls = _char_class(text[i])
    if cls in ('nl', 'solo'):
        return i  # a single newline (blank line) or bracket is its own unit
    start = i
    while start > 0 and _char_class(text[start - 1]) == cls:
        start -= 1
    return start


def _select_unit_right(text, pos):
    """End of the click-selection unit containing `pos` (see _select_unit_left)."""
    n = len(text)
    if pos >= n:
        return n
    cls = _char_class(text[pos])
    if cls in ('nl', 'solo'):
        return pos + 1
    end = pos
    while end < n and _char_class(text[end]) == cls:
        end += 1
    return end


def _unit_left_of(text, pos):
    """Start of the click-selection unit ending just LEFT of the caret at `pos`
    — the span a ctrl-backspace removes. Anchors on text[pos-1] (the char left of
    the caret), unlike _select_unit_left, which anchors on the char UNDER the
    caret for double-click selection. Anchoring on the right char there made
    ctrl-backspace a no-op whenever the caret sat just before a bracket/operator
    or newline (the common case in code)."""
    if pos <= 0:
        return 0
    cls = _char_class(text[pos - 1])
    if cls in ('nl', 'solo'):
        return pos - 1  # a single bracket or newline is its own unit
    start = pos - 1
    while start > 0 and _char_class(text[start - 1]) == cls:
        start -= 1
    return start


def _get_indent(text, index):
    ls = _get_line_start(text, index)
    indent = 0
    while ls + indent < len(text) and text[ls + indent] == ' ':
        indent += 1
    return indent


def _block_open_extra(text, pos, block_indent=4):
    """Extra indent Enter adds when the code BEFORE `pos` on its line opens a
    block — `def f():`, `class C:`, `if x:` ... — i.e. the line's code part
    (trailing comment stripped, quotes honoured) ends with ':' and nothing
    remains after the caret but whitespace / a comment. 0 otherwise. The
    caller has already ruled out an unclosed bracket (a `:` inside one is a
    slice or a dict, not a block)."""
    head = _guide_code_part(text[_get_line_start(text, pos):pos].strip())
    if not head.endswith(':'):
        return 0
    rest = text[pos:_get_line_end(text, pos)].strip()
    if rest and not rest.startswith('#'):
        return 0
    return block_indent


def _unclosed_opener(text, pos):
    """Index of the innermost (, [ or { still open just before `pos`, ignoring
    brackets inside strings and # comments, or None.

    Forward-scans a bounded window [start, pos) maintaining a stack of open
    bracket positions while tracking ' / " strings (incl. triple-quoted, with
    backslash escapes) and line comments — so a bracket in a `# (note)` comment
    or a `"("` literal is NOT mistaken for real syntax (that was the bug behind
    continuation lines indenting way out: a `(` in a comment far above was read
    as the enclosing bracket). `start` is snapped to a line boundary; a multi-
    line string straddling that boundary may misparse, but only ever degrades to
    'no bracket' (the plain-indent fallback), never a spurious match."""
    start = max(0, pos - 4000)
    if start:
        start = text.rfind('\n', 0, start) + 1   # snap to a line start
    stack = []
    quote = None          # active string delimiter ("'", '"', "'''", '"""'), or None
    i = start
    while i < pos:
        c = text[i]
        if quote is not None:
            if c == '\\' and len(quote) == 1:    # escape, only in single-char strings
                i += 2
                continue
            if text.startswith(quote, i):
                i += len(quote)
                quote = None
                continue
            i += 1
        elif c == '#':                           # line comment → skip to EOL
            nl = text.find('\n', i)
            if nl == -1:
                break
            i = nl + 1
        elif c == '"' or c == "'":
            quote = c * 3 if text.startswith(c * 3, i) else c
            i += len(quote)
        elif c in '([{':
            stack.append(i)
            i += 1
        elif c in ')]}':
            if stack:
                stack.pop()
            i += 1
        else:
            i += 1
    return stack[-1] if stack else None


def _open_bracket_indent(text, pos):
    """If `pos` sits inside an unclosed (, [ or {, the indent (space count) a
    line opened there should take to align with that bracket's scope; else None.
    Lets Enter inside a multi-line call/list/dict line up its continuation
    instead of falling back to the line's own (often zero) indent.

    Aligns just PAST the opener when content follows it on the same line (visual
    style: `foo(a,` → next line under `a`); otherwise a hanging indent of the
    opener line's own indent + one tab (`foo(` at line end → +4)."""
    op = _unclosed_opener(text, pos)
    if op is None:
        return None
    ls = _get_line_start(text, op)
    line_end = text.find('\n', op)
    if line_end == -1:
        line_end = len(text)
    if text[op + 1:line_end].strip():        # content after the opener
        return (op - ls) + 1                 # align just past it
    return _get_indent(text, op) + 4         # hanging indent


def _prev_indent_stop(text, line_start, col):
    """The indent column a backspace in leading whitespace should land on: the
    previous meaningful stop strictly left of `col`, using the same ([{ cue as
    Enter/Tab. Inside a bracket continuation a line DEEPER than the cue steps
    back toward it one nesting level at a time (cue + 4k); at or below the cue —
    including a misaligned line shallower than it — it falls to the previous
    4-col tab stop, NOT straight out to column 0. Outside a bracket it's always
    the previous 4-col tab stop (the prior behaviour)."""
    opener = _unclosed_opener(text, line_start)
    if opener is not None:
        cue = _open_bracket_indent(text, line_start)
        if col > cue:
            return cue + 4 * ((col - 1 - cue) // 4)   # step back toward the cue
    return ((col - 1) // 4) * 4                        # at/below cue → 4-col stop


def _indent_lines(text, lo, hi, dedent):
    """Indent (or dedent) every line covered by [lo, hi] by one tab stop.
    Returns (new_text, new_lo, new_hi). For selections, new_lo snaps to the
    start of the first affected line so the whole shifted block stays highlighted."""
    indent = '    '
    has_sel = lo != hi

    old_lines = text.split('\n')
    old_starts = [0]
    for line in old_lines:
        old_starts.append(old_starts[-1] + len(line) + 1)

    def line_of(pos):
        L = 0
        while L + 1 < len(old_lines) and old_starts[L + 1] <= pos:
            L += 1
        return L

    line_lo = line_of(lo)
    line_hi = line_of(hi - 1) if has_sel else line_lo

    new_lines = list(old_lines)
    delta = [0] * len(old_lines)  # positive = chars removed, negative = chars added
    for i in range(line_lo, line_hi + 1):
        if dedent:
            n = 0
            while n < len(indent) and n < len(new_lines[i]) and new_lines[i][n] == ' ':
                n += 1
            new_lines[i] = new_lines[i][n:]
            delta[i] = n
        else:
            new_lines[i] = indent + new_lines[i]
            delta[i] = -len(indent)

    new_text = '\n'.join(new_lines)
    new_starts = [0]
    for line in new_lines:
        new_starts.append(new_starts[-1] + len(line) + 1)

    def adjust(pos):
        L = line_of(pos)
        old_col = pos - old_starts[L]
        d = delta[L]
        if d > 0:
            new_col = max(0, old_col - d)
        else:
            new_col = old_col - d  # d negative, so subtract → add
        new_col = min(new_col, len(new_lines[L]))
        return new_starts[L] + new_col

    if has_sel:
        return new_text, new_starts[line_lo], adjust(hi)
    return new_text, adjust(lo), adjust(hi)


def _reindent_paste(clipboard, target):
    """Re-indent a pasted block so its FIRST line lands exactly at the caret
    (`target` is the whitespace prefix already before the caret) and the rest
    keep their indentation RELATIVE to that first line. The result is the string
    to splice at the caret (it does NOT include the caret's existing prefix).

    The first line is stripped of its own leading whitespace and dropped right
    at the caret; every later line is re-indented by (its indent − `base`) on
    top of `target`. `base` is normally the first line's own indent. But a first
    line that is SHALLOWER than the block body while being a complete statement —
    not a block opener (trailing `:`) and not an unclosed continuation (net-open
    bracket / trailing backslash) — can only be that shallow because the
    selection clipped its leading indent. There we anchor on the body's own base
    instead, so the first line aligns with its sibling statements rather than the
    body getting shoved in by the spurious gap (a `def foo():` header or a
    `foo(arg1,` continuation still anchors on the first line, so its body nests /
    stays aligned). Blank lines stay empty so no trailing whitespace is added."""
    lines = clipboard.split('\n')
    nb = [(i, len(l) - len(l.lstrip(' '))) for i, l in enumerate(lines) if l.strip()]
    if not nb:
        return clipboard
    target_n = len(target)
    first_i, base = nb[0]
    body_indents = [ind for _, ind in nb[1:]]
    if body_indents:
        body_base = min(body_indents)
        head = lines[first_i].rstrip()
        opens_block = head.endswith(':')
        net_open = sum((c in '([{') - (c in ')]}') for c in head)
        continues = net_open > 0 or head.endswith('\\')
        if base < body_base and not opens_block and not continues:
            base = body_base
    out = []
    for i, l in enumerate(lines):
        if not l.strip():
            out.append('')
        elif i == first_i:
            out.append(l.lstrip(' '))
        else:
            rel = (len(l) - len(l.lstrip(' '))) - base
            out.append(' ' * max(0, target_n + rel) + l.lstrip(' '))
    return '\n'.join(out)


def _toggle_comment(text, lo, hi):
    """Toggle '# ' Python comments on lines covered by [lo, hi].
    Returns (new_text, new_lo, new_hi). Empty lines are skipped. If every
    non-empty affected line is already commented, uncomments them all;
    otherwise comments them at the min-indent column for visual alignment."""
    has_sel = lo != hi

    old_lines = text.split('\n')
    old_starts = [0]
    for line in old_lines:
        old_starts.append(old_starts[-1] + len(line) + 1)

    def line_of(pos):
        L = 0
        while L + 1 < len(old_lines) and old_starts[L + 1] <= pos:
            L += 1
        return L

    line_lo = line_of(lo)
    line_hi = line_of(hi - 1) if has_sel else line_lo

    def indent_of(line):
        return len(line) - len(line.lstrip(' '))

    non_empty = [i for i in range(line_lo, line_hi + 1) if old_lines[i].strip()]
    if not non_empty:
        return text, lo, hi

    all_commented = all(old_lines[i].lstrip(' ').startswith('#') for i in non_empty)
    min_indent = min(indent_of(old_lines[i]) for i in non_empty)

    new_lines = list(old_lines)
    edits = {}  # line_idx -> (col, delta): chars inserted (>0) or removed (<0) at col
    for i in non_empty:
        line = old_lines[i]
        if all_commented:
            ind = indent_of(line)
            after = line[ind:]
            if after.startswith('# '):
                new_lines[i] = line[:ind] + after[2:]
                edits[i] = (ind, -2)
            else:
                new_lines[i] = line[:ind] + after[1:]
                edits[i] = (ind, -1)
        else:
            new_lines[i] = line[:min_indent] + '# ' + line[min_indent:]
            edits[i] = (min_indent, 2)

    new_text = '\n'.join(new_lines)
    new_starts = [0]
    for line in new_lines:
        new_starts.append(new_starts[-1] + len(line) + 1)

    def adjust(pos):
        L = line_of(pos)
        old_col = pos - old_starts[L]
        if L in edits:
            col, d = edits[L]
            if d > 0:
                new_col = old_col + d if old_col >= col else old_col
            else:
                if old_col <= col:
                    new_col = old_col
                else:
                    new_col = max(col, old_col + d)
        else:
            new_col = old_col
        new_col = min(new_col, len(new_lines[L]))
        return new_starts[L] + new_col

    if has_sel:
        return new_text, new_starts[line_lo], adjust(hi)
    return new_text, adjust(lo), adjust(hi)


def _exception_errors(error):
    """(line, message) markers from an exception passed as the editor's
    `errors`: a parse or compile failure of the shown text. Lines are 1-based
    and align with the text. Reads `editor_line` or a SyntaxError's `lineno`;
    other exceptions carry no source line, so they produce no highlight."""
    if error is None or not isinstance(error, BaseException):
        return []
    line = getattr(error, 'editor_line', None) or getattr(error, 'lineno', None)
    if line is None:
        return []
    try:
        line = int(line)
    except (TypeError, ValueError):
        return []
    # Prefer the clean message: some parsers expose `.message`, builtin SyntaxError
    # exposes `.msg` ("duplicate name 'x' ...") - `str(e)` would tack on the
    # noisy "(<file>, line ...)" suffix, so reach for the attrs first.
    msg = (getattr(error, 'message', None)
           or getattr(error, 'msg', None)
           or str(error))
    return [(line, msg)]


def _apply_import_fix(stmt, text):
    """Insert one missing-import quick-fix statement after the buffer's
    leading import block. Returns (changed, text); the edit reaches the file
    like any other and the source's next reading lints it."""
    new_lines, inserted, _ = _ensure_import_lines(text.split('\n'), stmt)
    if not inserted:
        return False, text
    return True, '\n'.join(new_lines)


# How many import-shortcut rows the popup appends after the scope candidates -
# past a handful they're noise (the prefix narrows them fast anyway).
_AC_MAX_IMPORT_ROWS = 8


# Candidate kinds that mean "the buffer/scope really accounts for this name" -
# they exclude an import shortcut for it. A plain "name" row (the unclassified
# buffer-identifier scan) does NOT: for an importable symbol it's the useless
# default, so it upgrades to the import row instead of sitting above it.
_AC_REAL_KINDS_EXCLUDED = ("name",)


def _ac_import_rows(ds, cands, prefix, jump_to=None, explicit=False):
    """Merge import shortcuts (code_checks.project_importables — the main
    package's classes/modules) into the candidate list, returning the new
    list. A plain unclassified "name" row matching an importable UPGRADES in
    place to the import row (same rank, one row — never a dead default above
    a live one); importables with no row at all append after the scope
    candidates. Names with a real kind anywhere in the scope pool (local,
    param, already imported, …) suppress their shortcut. Accepting an import
    row completes the name AND inserts its import (_ac_apply_auto_import).
    Stamps name→stmt on the bag for the accept paths — cleared here
    and by the other candidate branches so a stale map never fires on a
    same-named ordinary pick."""
    ds._ac_import_stmts = None
    if not prefix or (len(prefix) < 3 and not explicit):
        return cands
    if not explicit and any(name == prefix and kind != "name"
                            for name, kind in (getattr(ds, '_ac_pool', None) or ())):
        return cands
    try:
        from meltygui.code.code_checks import project_importables
        rows, stmts = project_importables()
    except Exception:
        return cands
    real = {n for n, k in cands if k not in _AC_REAL_KINDS_EXCLUDED}
    real |= {n for n, k in (getattr(ds, '_ac_pool', None) or ())
             if k not in _AC_REAL_KINDS_EXCLUDED}
    # Names the FILE already binds at module scope never get a shortcut: a
    # buffer that is a part of a file cannot see the file's top. They come from
    # the landed table of the source open on that file (source_file_model
    # `FILES`: entries, imports, star imports); a file nobody opened adds none.
    path = getattr(jump_to, 'path', None)
    if path is not None:
        import os
        from meltygui.model.source_file_model import FILES
        found = FILES.get(os.path.realpath(path))
        if found is not None:
            entries, imports, _ = found.table
            real.update(alias for alias, _, _ in imports)
            real.update(entry[1] for entry in entries if '.' not in entry[0])
    picked = {}
    merged = []
    for n, k in cands:
        if k in _AC_REAL_KINDS_EXCLUDED and n not in real and n in stmts:
            merged.append((n, "auto_import"))
            picked[n] = stmts[n]
        else:
            merged.append((n, k))
    have = {n for n, _ in merged}
    p = prefix.lower()
    extra = 0
    for n, k in rows:
        if (n != prefix and n not in have and n not in real and n.lower().startswith(p)):
            merged.append((n, k))
            picked[n] = stmts[n]
            extra += 1
            if extra >= _AC_MAX_IMPORT_ROWS:
                break
    if picked:
        ds._ac_import_stmts = picked
    return merged


def _ac_apply_auto_import(ds, pick, text):
    """When the accepted `pick` was an import-shortcut row, insert its import
    statement after the buffer's import block (_apply_import_fix) and shift
    the caret past any text inserted above it. Returns the (possibly grown)
    buffer text; a no-op for ordinary picks."""
    stmt = (getattr(ds, '_ac_import_stmts', None) or {}).get(pick)
    if not stmt:
        return text
    fx_changed, fx_text = _apply_import_fix(stmt, text)
    if not fx_changed:
        return text
    p, m = 0, min(len(text), len(fx_text))
    while p < m and text[p] == fx_text[p]:
        p += 1
    if p <= ds.text_cursor_pos:
        ds.text_cursor_pos += len(fx_text) - len(text)
    return fx_text


def _guide_code_part(stripped):
    """`stripped` minus a trailing `# comment` (quotes honoured), rstripped."""
    if '#' not in stripped:
        return stripped.rstrip()
    quote = None
    i, n = 0, len(stripped)
    while i < n:
        c = stripped[i]
        if quote is None:
            if c == '#':
                return stripped[:i].rstrip()
            if c in '"\'':
                quote = c
        elif c == '\\':
            i += 1
        elif c == quote:
            quote = None
        i += 1
    return stripped.rstrip()


def fold_root_scopes(ranges, skip=()):
    """The collapse/expand-all target set: the ranges of the FIRST nesting
    level holding at least two scopes. `ranges` are normalized (start, end)
    line ranges sorted by start; `skip` (default-collapsed: imports,
    comment runs) never counts toward the two. A level that is a single
    scope (a file that is one class or one function) is looked through
    to its children, so collapse-all folds the members rather than the
    one span; a level with nothing inside the lone scope stays at it.
    The native `Rows.levels` is this rule in Rust; tests/test_editor_keys.py
    holds the two equal."""
    ranges = list(ranges)
    skip = set(skip or ())
    while True:
        level, open_end = [], -1
        for fold_range in ranges:
            if fold_range[0] > open_end:
                level.append(fold_range)
                open_end = fold_range[1]
        counted = [r for r in level if r not in skip]
        if len(counted) != 1:
            return level
        lone = counted[0]
        inner = [r for r in ranges
                 if r != lone and lone[0] <= r[0] and r[1] <= lone[1]]
        if not inner:
            return level
        ranges = inner


def fold_child_scopes(ranges, roots):
    """The scopes ONE level inside each of `roots`: for every root, the
    first nesting level of the ranges strictly inside it (a function's
    own if/for/with blocks and nested defs, not the blocks inside those).
    Collapse-all folds these along with the roots, so a root expanded
    later shows its members folded rather than fully open; expand-all
    opens them back. `ranges` are normalized (sorted, strictly nested)
    and `roots` a subset of them. Returned in `ranges` order."""
    roots = sorted(set(roots))
    out = []
    root_i = 0
    open_end = -1                # end of the current child being skipped
    for fold_range in ranges:
        while root_i < len(roots) and roots[root_i][1] < fold_range[0]:
            root_i += 1
            open_end = -1
        if root_i >= len(roots):
            break
        root = roots[root_i]
        if fold_range == root or fold_range[0] < root[0]:
            continue             # the root itself, or a range above it
        if fold_range[0] > open_end:
            out.append(fold_range)
            open_end = fold_range[1]
    return out


def _import_stmt_end(lines, i):
    """Index of the LAST line of the (possibly multi-line) import statement that
    starts at line i — following backslash continuations and unclosed parens, so
    callers never split a continued import."""
    stmt = lines[i]
    while i + 1 < len(lines) and (
            stmt.rstrip().endswith("\\") or stmt.count("(") > stmt.count(")")):
        i += 1
        stmt += "\n" + lines[i]
    return i, stmt


def _import_bound_name(stmt):
    """The local name an import statement binds: `import x` → x, `import x as
    y` → y, `from m import x [as y]` → x/y. Best-effort tokens, '' on noise."""
    toks = stmt.replace(",", " ").split()
    if "as" in toks:
        i = toks.index("as")
        return toks[i + 1] if i + 1 < len(toks) else ""
    if toks[:1] == ["from"] and "import" in toks:
        i = toks.index("import")
        return toks[i + 1].split(".")[0] if i + 1 < len(toks) else ""
    if toks[:1] == ["import"] and len(toks) > 1:
        return toks[1].split(".")[0]
    return ""


def _ensure_import_lines(lines, module, name=None):
    """If the import's bound name isn't already imported in `lines`, insert the
    statement after the file's leading import block. Two call shapes:
    (lines, module, name) inserts `from module import name` (the legacy
    @defaults path); (lines, stmt) with name=None inserts the full statement
    verbatim (`import json`, `import numpy as np`, `from x import y` — the
    editor's missing-import quick-fix). Returns
    (lines, inserted_count, insert_idx) — insert_idx is the 0-indexed line the
    import landed on (None when nothing was inserted), so the caller can shift
    co_firstlineno of every code object below it.

    Best-effort textual scan (no parse — this runs inside the save write). Treats
    the run of leading import/comment/blank/docstring lines as the import block
    and inserts after it. Continuation-aware (backslash + parens) so it never
    inserts in the middle of a multi-line import."""
    if name is None:
        stmt_text = module
        name = _import_bound_name(stmt_text)
        if not name:
            return lines, 0, None
    else:
        stmt_text = f"from {module} import {name}"
    # ── Dedup: is `name` already imported? (join continuations before checking) ──
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("import ") or s.startswith("from "):
            end, stmt = _import_stmt_end(lines, i)
            syms = stmt.split("import", 1)[1] if "import" in stmt else ""
            for ch in "(),\\\n":
                syms = syms.replace(ch, " ")
            if name in [t.split(".")[0] for t in syms.split()]:
                return lines, 0, None
            i = end + 1
            continue
        i += 1

    # ── Find the insert point: end of the leading import block ──────────────────
    insert_idx = 0
    i = 0
    in_doc = None          # triple-quote delimiter while inside a module docstring
    seen_code = False
    while i < len(lines):
        s = lines[i].strip()
        if in_doc is not None:                       # inside a multi-line docstring
            insert_idx = i + 1
            if in_doc in s:
                in_doc = None
            i += 1
            continue
        if s == "" or s.startswith("#"):
            i += 1
            continue
        if not seen_code and (s.startswith('"""') or s.startswith("'''")):
            q = s[:3]
            seen_code = True
            insert_idx = i + 1
            if not (len(s) > 3 and s.count(q) >= 2):  # not a one-line docstring
                in_doc = q
            i += 1
            continue
        if s.startswith("import ") or s.startswith("from "):
            seen_code = True
            end, _ = _import_stmt_end(lines, i)       # skip past continuations
            insert_idx = end + 1
            i = end + 1
            continue
        break  # first real code - stop scanning the import block
    new_lines = list(lines)
    new_lines.insert(insert_idx, stmt_text)
    return new_lines, 1, insert_idx
