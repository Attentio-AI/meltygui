"""A2 evidence checks. Read matched sweeps, then exercise both paint orders in a clipped child."""
import itertools
import json
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

from a2_sweep import Host, imgui, setup, stops

from meltygui import gui, style
from meltygui.core.styling.content_fit import Fit


def shape(marks):
    return [x if x[0] == 'fill' else x[:4] if x[0] == 'ink' else x[:6] for x in marks]


def checked(folder, number, face):
    stock, fit = [json.loads((folder / f'{mode}-{face}/{number}.json').read_text()) for mode in ('stock', 'fit')]
    assert len(stock) == len(fit) == 226
    changed, reversed_at = [], []
    seen = {}
    gaps = []
    for a, b in zip(stock, fit, strict=True):
        assert a['at'] == b['at'] and a['stops'] == b['stops']
        assert a['ran'] <= 1 and b['ran'] <= 1
        marks = b['marks']
        current = shape(marks)
        if shape(a['marks']) != current:
            changed.append(a['at'])
        if seen.setdefault(a['at'], current) != current:
            reversed_at.append(a['at'])
        if number == 169:
            room, slider, note, text = marks[2], marks[4], marks[-2], marks[-1]
            assert room[5] == 134 and slider[0] == 'slider_int'
            assert note[1] == 'note' and text[0] == 'text_wrapped'
            assert abs(note[5]-20-text[5]) <= 0.501
            gaps.append(round(room[3]+room[5]-slider[3]-slider[5], 2))
        if number == 121:
            hits = [m for m in marks if m[0] == 'selectable']
            assert hits and hits[0][1] == '##mail0'
            for a_hit, b_hit in itertools.pairwise(hits):
                assert abs(b_hit[3] - a_hit[3] - a_hit[5]) < 0.01
            for idx, ink in enumerate(marks):
                if ink[:2] in (['ink','Work'], ['ink','Urgent']):
                    fill = marks[idx - 1]
                    assert fill[0] == 'fill' and fill[4] - fill[2] == ink[-1] - 2
                    assert ink[3] - fill[2] == 1
        if number == 134:
            index, = [i for i, m in enumerate(marks) if m[1] == '@lukas can you tak']
            fill, quote = marks[index-2], marks[index]
            assert abs(fill[4]-fill[2]-quote[5]) < 0.001
    assert fit[-1]['ran'] == stock[-1]['ran'] == 0
    assert not {'removed', 'plain', 'idle'}.intersection(changed)
    print(number, 'face', face, 'changed', len(changed), 'first', changed[:1],
          'direction differences', reversed_at, 'room slack', (min(gaps),max(gaps)) if gaps else '-',
          'CPU submission ms', [round(median(r['ms'] for r in seq),3) for seq in (stock, fit)])


EVENTS = []


def example(text, after):
    with imgui.begin_child('viewport', 210, 124, False):
        x, y = imgui.get_cursor_screen_pos()
        width = imgui.get_content_region_available().x
        h = imgui.calc_text_size(text, wrap_width=width).y
        draw = imgui.get_window_draw_list()
        draw.channels_split(2)
        if not after:
            draw.add_rect_filled(x, y, x + width, y + h, 0xff503324)
        draw.channels_set_current(1)
        draw.push_clip_rect(x, y, x + width, y + h, True)
        imgui.text_wrapped(text)
        drawn = imgui.get_item_rect_size().y
        draw.pop_clip_rect()
        if after:
            draw.channels_set_current(0)
            draw.add_rect_filled(x, y, x + width, y + h, 0xff503324)
        draw.channels_merge()
        pressed = imgui.invisible_button('next', 90, 14)
        EVENTS.append((after, h, drawn, imgui.get_item_rect_min().y - y, imgui.get_scroll_max_y(), pressed))


def orders():
    setup('DejaVu Sans', [])
    trial = Fit(example)
    @gui
    def card(input_value: tuple):
        trial(*input_value)
    def view(k, after=False, content='Read this measured wrapping line for the panel.'):
        with style(font_size=stops(k)):
            card((content, after), width=245, height=176, left=0, top=0)
    host = Host(view, k=1.0)
    try:
        for late in (False, True):
            for k in (0.88, 1.08, 1.18, 1.08, 0.88):
                host.frame(k=k, after=late)
                print('panel', k, EVENTS[-1])
                _, h, drawn, following, _, _ = EVENTS[-1]
                if not late:
                    assert h == drawn
                assert abs(following - drawn - imgui.get_style().item_spacing.y) < 1
        for k in (1.08, 1.081, 1.082, 0.88, 0.881):
            host.frame(k=k, after=False, content='A long wrapped line in a hard viewport. ' * 5)
            print('scroll', k, EVENTS[-1])
        assert EVENTS[-3][4] == EVENTS[-3][3] + 14 - 124 and EVENTS[-1][4] == 0
        host.frame(k=1.08, content='')
        print('empty', EVENTS[-1])
        assert EVENTS[-1][1] == EVENTS[-1][2] and EVENTS[-1][4] == 0
    finally:
        host.close()


if __name__ == '__main__':
    start = perf_counter()
    source = Path(sys.argv[1])
    for i in range(4):
        for screen in (169,121,134,129,156,123):
            checked(source / ('transfer' if screen == 123 else 'runs'), screen, i)
    print('sweeps passed', round(perf_counter()-start,3))
    orders()
    print('checks passed', round(perf_counter()-start,3))
