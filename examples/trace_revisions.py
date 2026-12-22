"""Wheel in either editor. Click the deletion or insertion count to visit the largest gap."""
APP_ID = 'meltygui-trace-revisions'

if __name__ == '__main__':
    import os
    from pathlib import Path

    home = Path(__file__).resolve().parents[1] / '.essential' / APP_ID
    home.mkdir(parents=True, exist_ok=True)
    for folder in ('CONFIG', 'CACHE', 'STATE', 'DATA'):
        os.environ.setdefault(f'XDG_{folder}_HOME', str(home / folder.lower()))
    os.environ.setdefault('TMPDIR', str(home))

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.rust import draw_button, draw_editor
from meltygui.core.rendering.rendered import Scene, observe

if __package__:
    from .revision_map import Alignment, revisions
else:
    from revision_map import Alignment, revisions

OLD = (1., .32, .24)
NEW = (.20, .82, .61)
CHANGE = (.98, .68, .27)
BLUE = (.28, .56, .98)
GUTTER = 44.


class Documents:
    def __init__(self):
        self.files = tuple(Source(text, name) for text, name in zip(revisions(), ('Before', 'After')))

    def close(self):
        for source in self.files:
            source.close()


@gui
def page(input_value: Source, name='', width=0., height=0.):
    left = GUTTER if name == 'After' else 0.
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, height, (.012, .017, .029))
    draw.add_text(left + 16, 14, (.83, .88, .95), name)
    draw_editor(input_value, name=name, fold_defaults=False, left=left, top=45,
                width=max(1, width - GUTTER), height=max(1, height - 45))


@gui(no_save=('docs',))
def pages(docs: Documents, split: list, cache=None):
    cache.on_retire(cache.current, docs.close)
    with columns(('Before', 'After'), sizes=split or None, padding=0) as panes:
        for side, source in zip(('Before', 'After'), docs.files):
            with panes.cell(side):
                page(source, name=side)
        split[:] = panes.sizes()


class Scroll:
    def __init__(self):
        self.versions = self.alignment = self.last = None
        self.distance = 0.

    def update(self, views):
        versions = tuple(v.value.head for v in views)
        if versions != self.versions:
            self.alignment = Alignment(*(v.value.text for v in views))
            edited = 0 if self.versions is None or self.versions[0] != versions[0] else 1
            self.versions = versions
            return edited

    def follow(self, views, edited, visit, motion):
        panes = [v.state.state.pane for v in views]
        now = [p.scroll[1] for p in panes]
        side = next((i for i in (0, 1) if self.last and self.last[i] != now[i]), None)
        anchor = min(5., *(v.size[1] / p.line_height / 2 for v, p in zip(views, panes)))
        if visit:
            self.distance = self.alignment.distance(*visit)
        elif edited is not None or (side is not None and not motion):
            driver = side if side is not None else edited
            p = panes[driver]
            row = min(p.rows - 1, now[driver] / p.line_height + anchor)
            self.distance = self.alignment.distance(driver, p.line(int(row)) - 1 + row % 1)
        elif motion:
            # A subpixel wheel step can leave both published offsets unchanged.
            self.distance += motion / panes[0].line_height
            limit = max(self.alignment.distance(i, p.rows + anchor - v.size[1] / p.line_height)
                        for i, (v, p) in enumerate(zip(views, panes)))
            self.distance = min(limit, max(anchor, self.distance))
        else:
            return
        for i, (view, p) in enumerate(zip(views, panes)):
            target = self.alignment.line(i, self.distance)
            row = p.row(int(target) + 1)
            if row is None:
                row = p.rows - 1
            reach = max(0., p.rows * p.line_height - view.size[1])
            value = round(min(reach, max(0., (row + target % 1 - anchor) * p.line_height)))
            if now[i] != value:
                p.ed.pane.scroll_offset = (0., value)
                p.ed.wake()
                now[i] = value
        self.last = now


def band(draw, view, first, last, color):
    l, t, r, b = view.clip
    pane = view.state.state.pane

    def edge(index):
        y = pane.y(index + 1)
        return view.origin[1] + (y if y is not None else pane.rows * pane.line_height - pane.scroll[1])
    start, stop = edge(first), edge(last)
    if start <= b and stop >= t:
        draw.push_clip_rect(l, t, r, b, True)
        draw.add_rect_filled(l, start, r, stop, (*color, .047))
        if first == last:
            draw.add_line(l, start, r, start, color, 2.)
        else:
            draw.add_rect_filled(l, start, l + 3, stop, color)
        draw.pop_clip_rect()
    return start, stop


def changes(views, blocks, cursor):
    draw = imgui.get_window_draw_list()
    old, new = views
    _, top, x, bottom = old.clip
    u = new.clip[0]
    over = None
    for i, view in enumerate(views):
        l, t, r, b = view.clip
        if l <= cursor[0] < r and t <= cursor[1] < b:
            p = view.state.state.pane
            row = int((cursor[1] - view.origin[1] + p.scroll[1]) // p.line_height)
            if 0 <= row < p.rows:
                over = i, p.line(row) - 1
    for tag, a, b, c, d in blocks:
        if tag == 'equal':
            if not over:
                continue
            i, line = over
            offset = line - (a, c)[i]
            if not 0 <= offset < b - a:
                continue
            a, c = a + offset, c + offset
            b, d = a + 1, c + 1
        color = {'delete': OLD, 'insert': NEW, 'replace': CHANGE, 'equal': BLUE}[tag]
        y0, y1 = band(draw, old, a, b, color)
        z0, z1 = band(draw, new, c, d, color)
        if min(y0, z0) >= bottom or max(y1, z1) <= top:
            continue
        draw.push_clip_rect(x, top, u, bottom, True)
        draw.add_quad_filled(x, y0, u, z0, u, z1, x, y1, (*color, .145))
        draw.add_line(x, y0, u, z0, (*color, .56))
        draw.add_line(x, y1, u, z1, (*color, .56))
        if tag in ('insert', 'delete'):
            text = f'+{d - c}' if tag == 'insert' else f'-{b - a}'
            w, h = imgui.calc_text_size(text)
            y = (y0 if tag == 'insert' else z0) - h / 2
            draw.add_text(u - w - 4 if tag == 'insert' else x + 4, y, color, text)
        draw.pop_clip_rect()


@gui(no_save=('scrolling',))
def compare(scene: Scene, scrolling: Scroll):
    scene.app()
    views = sorted(scene.views(draw_editor), key=lambda v: v.origin[0])
    if len(views) != 2 or not all(v.state.state.pane for v in views):
        return
    edited = scrolling.update(views)
    blocks = scrolling.alignment.blocks
    visit = None
    for side, tag, caption in ((0, 'delete', 'removed'), (1, 'insert', 'added')):
        gaps = [block[1 + side * 2:3 + side * 2] for block in blocks if block[0] == tag]
        if gaps:
            a, b = max(gaps, key=lambda pair: pair[1] - pair[0])
            if draw_button(f'{b - a} {caption}', name=tag, left=views[side].clip[2] - 138,
                           top=8, width=125, height=29)[0]:
                visit = side, (a + b) / 2
    scrolling.follow(views, edited, visit, scene.scroll_y)
    changes(views, blocks, scene.mouse)


if __name__ == '__main__':
    @os_window(name='Revision trace', app_id=APP_ID, width=1280, height=760, use_cache=False)
    def demo():
        observe(pages, compare)
