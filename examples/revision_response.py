"""Drag the blue ruler, use the change buttons, or scroll over either editable revision."""
from bisect import bisect_right
from difflib import SequenceMatcher

from meltygui import LiveDict, Source, gui, imgui, os_window
from meltygui.editor.marks import Mark, Marks
from meltygui.rust import draw_editor


def points(name, n):
    return [f'{name}_{i+1:02} = {(i + 1) / (n + 1):.4f}' for i in range(n)]


def revisions():
    head = ['"""Camera response"""', 'EXPOSURE = 1.0', 'GAMMA = 1.2', 'WHITE = 4.0', '']
    first = ['', 'def exposure(signal):', '    return signal * EXPOSURE', '', '']
    second = ['', 'def exposure(signal):', '    scaled = signal * EXPOSURE',
              '    return max(0, scaled) ** GAMMA', '', '']
    gate = ['SHADOW_END = 0.25', '']
    bridge = ['', 'def blend(a, b, f):', '    return a + f * (b - a)', '', 'MID_START = 0.3']
    common = bridge + points('mid', 34) + ['MID_END = 0.68', '']
    tail = ['', 'HIGHLIGHT_START = 0.7'] + points('highlight', 39) + [
        '', 'def finish(signal):', '    return min(WHITE, exposure(signal))', '', 'OUTPUT = finish(1.0)']
    old = head + first + points('shadow', 23) + gate + common + points('legacy', 47) + tail
    new = head + second + points('shadow', 23) + gate + points('toe', 72) + common + tail
    new[1] = 'EXPOSURE = 1.5'
    return '\n'.join(old) + '\n', '\n'.join(new) + '\n'


OLD, NEW, SELECT = (1.1, .27, .17), (.12, .9, .63), (.28, .58, 1.1)
PAPER, WHITE, DIM = (.024, .03, .047), (.94, .96, 1.), (.42, .5, .63)
BAR = 74


class Alignment:
    """Each shared step advances one or both texts. A missing line consumes no pixels."""

    def __init__(self, before, after):
        left, right = before.split("\n"), after.split("\n")
        rows = [(0, 0)]
        bands = [], []
        self.changes = []
        for tag, a, b, c, d in SequenceMatcher(None, left, right, autojunk=False).get_opcodes():
            n = max(b-a, d-c)
            if tag != "equal":
                self.changes.append((len(rows)-1, b-a, d-c))
                for band, low, high, color in ((bands[0], a, b, OLD), (bands[1], c, d, NEW)):
                    band.extend((line, Mark("band", color=color)) for line in range(low, high))
            rows.extend((min(b, a+i), min(d, c+i)) for i in range(1, n+1))
        self.rows = rows
        self.marks = tuple({"revision": Marks(side)} for side in bands)
        self.length = len(rows)-1

    def project(self, at):
        row = max(0, min(self.length-1, int(at)))
        part = min(1., max(0., at-row))
        return tuple(a + part * (b-a) for a, b in zip(self.rows[row], self.rows[row+1]))


    def recover(self, total):
        # Even where one side stands still, the sum of the two positions increases.
        i = max(0, min(self.length-1, bisect_right(self.rows, total, key=sum)-1))
        lo, hi = sum(self.rows[i]), sum(self.rows[i+1])
        return i + (total-lo)/(hi-lo)


class Review:
    def __init__(self, before, after):
        self.docs = Source(before, "before.py"), Source(after, "after.py")
        self.views = []
        self.marks = LiveDict()
        self.versions = None
        self.sent = None
        self.at = 0.

    def read(self):
        versions = tuple(doc.head for doc in self.docs)
        if versions != self.versions:
            self.grid = Alignment(*(doc.text for doc in self.docs))
            self.versions = versions
        # The inner editors own wheel events. Publish their last actual geometry at declaration.
        self.marks["plot"] = tuple((v.state.pane.scroll[1], v.state.pane.line_height) for v in self.views)
        return self.marks["plot"]

    def locate(self, plot, height, jump=None):
        lh = plot[0][1] if plot else imgui.get_text_line_height() * 1.25
        page = height/lh
        focus = min(6., page/3)
        if jump is not None:
            self.at = jump - focus
        elif plot and self.sent is None:
            self.at = self.grid.recover(sum(y/size for y, size in plot) + 2*focus) - focus
        elif plot:
            # Consume displacement once, even when the pointer switches sides in a gap.
            for (pixel, size), last in zip(plot, self.sent):
                if pixel != last:
                    # The editor can clip a wheel step to fewer pixels at the first row.
                    self.at = self.at + (pixel - last) / size if pixel else 0.
                    break
        self.at = max(0., min(self.at, self.grid.length-page))
        pos = self.grid.project(self.at + focus)
        self.sent = tuple(max(0., min(p-focus, n-page))*lh
                          for p, n in zip(pos, self.grid.rows[-1])) if plot else None
        return self.at + focus, page


def caption(x, y, string, color=WHITE, align=0.):
    w, h = imgui.calc_text_size(string)
    imgui.get_window_draw_list().add_text(round(x-w*align), round(y-h/2), color, string)


@gui
def ruler(input_value: float, grid, page, event, width, height):
    at = input_value
    pen = imgui.get_window_draw_list()
    pen.add_rect_filled(0, 0, width, height, PAPER)
    caption(16, 22, "Before", OLD)
    caption(width-16, 22, "After", NEW, 1)
    scale = (width-32) / grid.length
    slots = []
    for start, gone, added in grid.changes:
        for size, y, color in ((gone, 54, OLD), (added, 62, NEW)):
            left = 16 + start*scale
            if size:
                pen.add_rect_filled(left, y, left + max(3, size*scale), y+5, color, 2)
        if max(gone, added) >= 10:
            slots.append((start, gone, added))
    down = event.left_mouse_down()
    for i, (start, gone, added) in enumerate(slots[:4]):
        x = width/2 + 96 * (i - (min(4, len(slots))-1)/2)
        pen.add_rect_filled(x-42, 6, x+42, 37, (.07, .09, .125), 5)
        caption(x, 22, f"+{added}" if added else f"-{gone}", NEW if added else OLD, .5)
        if down and abs(event.x-x) < 42 and 6 < event.y < 37:
            return True, start
    u = 16 + at*scale
    pen.add_rect_filled(16, 45, width-16, 48, (.12, .15, .22), 1)
    pen.add_rect_filled(u, 41, u+2, 69, SELECT)
    focus = min(6., page/3)
    pen.add_rect_filled(u-focus*scale, 44, min(width-16, u+(page-focus)*scale), 49, SELECT, 2)
    if (down or event.left_mouse_drag()) and event.start_y >= 40:
        return True, (event.x-16)/scale


@gui(listen=())
def review(input_value: Review, plot, grid, width, height, cache):
    book = input_value
    tall = max(1, height-BAR)
    at, page = book.locate(plot, tall)
    jump, line = ruler(at, grid, page, left=0, top=0, height=BAR)
    if jump:
        book.locate(plot, tall, line)
    views = []
    for side, source in enumerate(book.docs):
        if book.views:
            view = book.views[side]
            if view.state.pane.scroll[1] != book.sent[side]:
                # Pane.scroll is public but read-only. Set the actual viewport without moving the caret.
                view.state.editor.pane.scroll_offset = (0., book.sent[side])
                cache.invalidate(view)
        _, _, view = draw_editor(source, key=side, marks=grid.marks[side], fold_defaults=False,
                                 left=side*width/2, top=BAR, width=width/2-1, height=tall, return_extras=True)
        views.append(view)
    book.views = views
    if not plot:
        book.locate(book.read(), tall)


if __name__ == "__main__":
    book = Review(*revisions())

    @os_window(name="Revision response", app_id="meltygui-relate-revisions-math",
               width=1024, height=660, use_cache=False)
    def app():
        review(book, book.read(), book.grid)
