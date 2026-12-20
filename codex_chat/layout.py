"""A message's text placed in a width: wrapped runs of text, inline code and `path:line` links,
and fenced code blocks that the view shows in editors. Pure Python over a `measure(text)` width,
so it is tested without a window. Sizes are logical pixels."""
import re

TEXT, CODE, LINK, FAINT = range(4)      # run kinds, the view's colours are indexed by them
FENCE = re.compile(r'^\s*```\s*([\w+-]*)')
WORD = re.compile(r'\S+\s*|\s+')
BULLET = re.compile(r'^(\s*(?:[-*]|\d+[.)])\s+)')
# `name.ext:line` or `path/to/name.ext:line-last`, also from `/` or `~/`; an extension is
# needed, so a time like 12:30 is no link.
RULE = re.compile(r'([=_!^~-])\1{3,}')     # pytest's rules and carets: wider than a pane, they only wrap
PADDING = re.compile(r'(?<=\S) {4,}')       # spaces that pad a line to 80 columns (`..   [100%]`)
PLACE = re.compile(r'(?<![\w/~.-])((?:~/|/)?(?:[\w.-]+/)*[\w-][\w.-]*\.[A-Za-z]\w{0,5}):(\d+)(?:-(\d+))?')
COLLAPSE = 24           # lines a long message shows until it is opened ...
SLACK = 8               # ... when it has more than this many beyond them
HEAD = 26.0             # a code block's strip with its language and buttons
CODE_PAD = 6.0          # above and below a code block's lines
GAP = 6.0               # between a paragraph and a code block


class Code:
    __slots__ = ('index', 'top', 'height', 'language', 'text', 'closed')

    def __init__(self, index, top, height, language, text, closed):
        self.index, self.top, self.height = index, top, height
        self.language, self.text, self.closed = language, text, closed


class Layout:
    """`runs` [(x, y, text, kind)], `links` [(x, y, w, h, target)] with a target of
    ('open', name, line) or ('more',), `codes` [Code], `height`, `tail` (x, y) after the last
    character. `fits(...)` says whether it still describes a message."""
    __slots__ = ('text', 'width', 'open', 'runs', 'links', 'codes', 'height', 'tail', 'lines')

    def fits(self, text, width, opened):
        return (self.text is text or self.text == text) and self.width == width and self.open == opened

    def hit(self, x, y):
        for lx, ly, lw, lh, target in self.links:
            if lx <= x < lx + lw and ly <= y < ly + lh:
                return target
        return None


def blocks(text):
    """[('text', lines)] and [('code', language, text, closed)] in order. A fence still open
    (a reply arriving) is a code block up to the end."""
    out, lines, at = [], text.split('\n'), 0
    prose = []
    while at < len(lines):
        found = FENCE.match(lines[at])
        if not found:
            prose.append(lines[at])
            at += 1
            continue
        if prose:
            out.append(('text', prose))
            prose = []
        language, at, code = found.group(1).lower(), at + 1, []
        while at < len(lines) and not FENCE.match(lines[at]):
            code.append(lines[at])
            at += 1
        closed = at < len(lines)
        at += 1
        out.append(('code', language, '\n'.join(code), closed))
    if prose:
        out.append(('text', prose))
    return out


def spans(line, plain=False):
    """[(text, kind, target)] of one line: `inline code`, places, the rest. `**` marks go.
    `plain`: a program's output, where only the places are read."""
    out = []
    parts = [line] if plain else line.split('`')
    if len(parts) % 2 == 0:             # an unmatched backtick: the rest is text
        parts = parts[:-2] + ['`'.join(parts[-2:])]
    for index, part in enumerate(parts):
        if not part:
            continue
        kind = CODE if index % 2 else TEXT
        if kind == TEXT and not plain:
            part = part.replace('**', '')
        at = 0
        for found in PLACE.finditer(part):
            if found.start() > at:
                out.append((part[at:found.start()], kind, None))
            out.append((found.group(0), LINK, ('open', found.group(1), int(found.group(2)))))
            at = found.end()
        if at < len(part):
            out.append((part[at:], kind, None))
    return out


def wrap(pieces, width, measure, x, hang):
    """Lines of runs [(x, text, kind, target)] for `pieces`, breaking between words; a word wider
    than a line breaks between characters. `x` starts the first line, `hang` the others."""
    lines, line = [], []
    for text, kind, target in pieces:
        for word in WORD.findall(text):
            bare = word.rstrip()
            fit = measure(bare) if bare else 0.0
            if line and x + fit > width:
                lines.append(line)
                line, x = [], hang
                if not bare:
                    continue
            while fit > width - x and len(bare) > 1:
                cut = longest(bare, width - x, measure)
                if cut == 0 and line:
                    lines.append(line)
                    line, x = [], hang
                    continue
                cut = max(cut, 1)
                line.append((x, bare[:cut], kind, target))
                lines.append(line)
                line, x = [], hang
                bare = bare[cut:]
                word = word[cut:]
                fit = measure(bare)
            line.append((x, word, kind, target))
            x += measure(word)
    lines.append(line)
    return lines


def longest(word, room, measure):
    low, high = 0, len(word)
    while low < high:
        middle = (low + high + 1) // 2
        if measure(word[:middle]) <= room:
            low = middle
        else:
            high = middle - 1
    return low


def merged(line):
    """Neighbouring runs of one kind and target as one run: fewer draw calls."""
    out = []
    for x, text, kind, target in line:
        if out and out[-1][2] == kind and out[-1][3] == target:
            px, ptext, _, _ = out[-1]
            out[-1] = (px, ptext + text, kind, target)
        else:
            out.append((x, text, kind, target))
    return out


def layout(text, width, measure, lh, code_lh, opened=False, head=(), rows=None, plain=False):
    """Place `text` in `width`. `head`: spans on a line of their own above it (what was attached).
    `lh`: a text line, `code_lh`: a line of a code block. `rows(index, code)`: how many lines a
    code block shows instead of its own (a diff of it), or None. `plain`: a program's output,
    no Markdown, and a long one shows its last lines (where pytest says what failed)."""
    lay = Layout()
    lay.text, lay.width, lay.open = text, width, opened
    runs, links, codes = [], [], []
    y = 0.0

    def place(pieces, hang=0.0):
        nonlocal y
        tail = (0.0, y)
        for line in wrap(pieces, width, measure, 0.0, hang):
            for x, run, kind, target in merged(line):
                runs.append((x, y, run, kind))
                w = measure(run.rstrip()) if run.strip() else 0.0
                if target is not None and w:
                    links.append((x, y, w, lh, target))
                tail = (x + measure(run), y)
            y += lh
        return tail

    if head:
        place(head)
        y += 4.0
    if plain:
        lines = [PADDING.sub('  ', RULE.sub(lambda found: found.group(1) * 3, line))
                 for line in (text.rstrip('\n').split('\n') if text else []) if not RULE.fullmatch(line.strip())]
        count = len(lines)
        cut = not opened and count > COLLAPSE + SLACK
        if cut or (opened and count > COLLAPSE + SLACK):
            label = f'Show all {count} lines' if cut else 'Show less'
            runs.append((0.0, y, label, LINK))
            links.append((0.0, y, measure(label), lh, ('more',)))
            y += lh + 2.0
        tail = (0.0, y)
        for line in lines[-COLLAPSE:] if cut else lines:
            tail = place(spans(line, plain=True) or [('', TEXT, None)])
        lay.runs, lay.links, lay.codes = runs, links, codes
        lay.height, lay.tail, lay.lines = max(y, lh), tail, count
        return lay
    found = blocks(text)
    count = sum(len(item[1]) if item[0] == 'text' else item[2].count('\n') + 3 for item in found)
    budget = COLLAPSE if not opened and count > COLLAPSE + SLACK else None
    tail = (0.0, y)
    shown = 0
    for item in found:
        if budget is not None and shown >= budget:
            break
        if item[0] == 'text':
            lines = item[1]
            if budget is not None:
                lines = lines[:budget - shown]
            shown += len(lines)
            for line in lines:
                bullet = BULLET.match(line)
                hang = measure(bullet.group(1)) if bullet else 0.0
                tail = place(spans(line) or [('', TEXT, None)], min(hang, width * .5))
        else:
            _, language, code, closed = item
            body = code.split('\n')
            if budget is not None:
                body = body[:max(budget - shown, 1)]
            shown += len(body) + 3
            y += GAP if codes or runs else 0.0
            shown_rows = rows(len(codes), code) if rows is not None and closed else None
            height = HEAD + (shown_rows or len(body)) * code_lh + 2 * CODE_PAD
            codes.append(Code(len(codes), y, height, language, '\n'.join(body), closed))
            y += height + GAP
            tail = (0.0, y)
    if budget is not None or (opened and count > COLLAPSE + SLACK):
        label = f'Show all {count} lines' if budget is not None else 'Show less'
        y += 2.0
        w = measure(label)
        runs.append((0.0, y, label, LINK))
        links.append((0.0, y, w, lh, ('more',)))
        y += lh
    lay.runs, lay.links, lay.codes = runs, links, codes
    lay.height, lay.tail, lay.lines = max(y, lh), tail, count
    return lay
