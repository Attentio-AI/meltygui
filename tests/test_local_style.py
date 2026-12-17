"""Local styles (experiment R3, core/styling/local_style.py): ordered layers, a margin as a share
of the gap beside a thing, and what a real retained surface does with them. Stock is MELTY_STYLE=stock."""
import os

import pytest
from editor_host import Host

from meltygui import gui, imgui, style
from meltygui.core.styling import local_style

# MELTY_STYLE_COMPARE=1 runs the same assertions against the stock resolver, to list where it differs.
pytestmark = pytest.mark.skipif(not local_style.LOCAL and not os.environ.get('MELTY_STYLE_COMPARE'),
                                reason='MELTY_STYLE=stock: the resolver under test is off')

RUNS = {}       # body name -> how often it ran
LINES = {}      # (message, part) -> its y inside the message


def body(view):
    return view.__gui_definition__[0]


def rects(host, view):
    """The rectangles of the calls of one view, top to bottom."""
    function = body(view)
    return sorted((host.cache.graph.rect(node) for node, (_, _, fn) in host.cache.records.items() if fn is function),
                  key=lambda rect: rect[1])


def settle(host, frames=4, **arguments):
    for _ in range(frames):
        host.frame(**arguments)


@gui(height=None)
def message(input_value: str, speaker: str):
    RUNS['message'] = RUNS.get('message', 0) + 1
    LINES[input_value, 'speaker'] = imgui.get_cursor_screen_pos()[1]
    imgui.text(speaker)
    LINES[input_value, 'text'] = imgui.get_cursor_screen_pos()[1]
    imgui.text_wrapped(input_value)
    imgui.dummy(0.0, 12.0)


@gui(height=None)
def transcript(input_value: tuple, gap=None, size=0):
    RUNS['transcript'] = RUNS.get('transcript', 0) + 1
    if gap is None:
        for text in input_value:
            message(text, 'User', key=text, width=300)
        return
    with style(font_size=size, inside={message: style(margin=[(0, 0, 0, gap), 0])}):
        for text in input_value:
            message(text, 'User', key=text, width=300)


TEXTS = ('first message that is long enough to wrap onto a second line in a narrow column', 'second', 'third')


def conversation(gap):
    host = Host(lambda: transcript(TEXTS, gap=gap, width=320, name='reading'))
    settle(host)
    return host


def pitch(host):
    tops = [rect[1] for rect in rects(host, message)]
    return [b - a for a, b in zip(tops, tops[1:])]


@pytest.mark.parametrize('gap', [0, 6, 15, -6, -40])
def test_a_view_takes_its_stop_and_what_it_lays_out_the_next(gap):
    plain = conversation(None)
    try:
        rhythm, lead = pitch(plain), {key: LINES[key, 'text'] - LINES[key, 'speaker'] for key in TEXTS}
    finally:
        plain.close()
    host = conversation(gap)
    try:
        # The gap is between the messages: each one starts that much further from the last.
        assert pitch(host) == [step + gap for step in rhythm]
        # The speaker stays on its message: the list's second stop is the items', and it is zero.
        assert {key: LINES[key, 'text'] - LINES[key, 'speaker'] for key in TEXTS} == lead
        assert not host.cache.doubled
    finally:
        host.close()


def test_a_scrub_runs_each_body_once_a_frame_reverses_exactly_and_idles():
    host = Host(lambda gap=0: transcript(TEXTS, gap=gap, width=320, name='reading'))
    try:
        settle(host)
        start = pitch(host)
        seen = {}
        for gap in (4, 9, -3, -20, 9, 4, 0):
            RUNS.clear()
            host.frame(gap=gap)
            assert RUNS.get('transcript', 0) <= 1 and RUNS.get('message', 0) <= len(TEXTS), (gap, RUNS)
            settle(host, 2)
            # The same setting gives the same layout from either direction.
            assert seen.setdefault(gap, pitch(host)) == pitch(host)
        assert pitch(host) == start
        RUNS.clear()
        settle(host, 5)
        assert RUNS == {}       # nothing changed: no body ran
        assert not host.cache.doubled
    finally:
        host.close()


def test_a_child_that_was_drawn_and_one_that_is_new_see_the_same_scope():
    host = Host(lambda texts=TEXTS[:2]: transcript(texts, gap=10, width=320, name='reading'))
    try:
        settle(host)
        settle(host, texts=TEXTS)        # a third message is new under the scope the others were drawn in
        warm = pitch(host)
    finally:
        host.close()
    cold = conversation(10)
    try:
        assert warm == pitch(cold)
    finally:
        cold.close()


ROW = 44.0
ASKED = {}


def clear(parent, delta):
    ASKED['clear'] = (parent + delta)[3]
    return (parent + delta) * (1, 1, 1, 0)


def double(parent, delta):
    ASKED['double'] = (parent + delta)[1]
    return (parent + delta) * (1, 2, 1, 1)


@gui(height=None)
def row(input_value: str, width=0.0):
    LINES[input_value] = imgui.get_cursor_screen_pos()[1]
    imgui.get_window_draw_list().add_rect_filled(0, 0, width, ROW, (0.2, 0.2, 0.2), 6)
    imgui.dummy(width, ROW)


@gui(height=None)
def pair(input_value: tuple, spacing=12, tighten=0, clears=False, doubles=False):
    first, second = input_value
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, spacing))
    try:
        looks = []
        if tighten:
            looks.append(style(margin=(0, tighten, 0, tighten)))
        if clears:
            looks.append(style(inside=lambda parent: parent | {first: style(margin=[clear, 0])}))
        if doubles:
            looks.append(style(inside=lambda parent: parent | {second: style(margin=[double, 0])}))
        for look in looks:
            look.push()
        row(first, name=first, width=200)
        row(second, name=second, width=200)
        for look in reversed(looks):
            look.pop()
    finally:
        imgui.pop_style_var()


def gap_of(host):
    """The room between the two painted rows: where the second is drawn less where the first ends."""
    first, second = rects(host, row)
    return second[1] + LINES['Second'] - (first[1] + LINES['First'] + ROW)


def test_a_12_pixel_gap_is_two_shares_cleared_then_doubled():
    host = Host(lambda **steps: pair(('First', 'Second'), width=220, name='pair', **steps))
    try:
        settle(host)
        assert gap_of(host) == 12
        ASKED.clear()
        settle(host, clears=True)
        assert gap_of(host) == 6 and ASKED == {'clear': 6}          # 6 + 6 -> 0 + 6
        settle(host, doubles=True)
        assert gap_of(host) == 12 and ASKED == {'clear': 6, 'double': 6}    # 0 + 6 -> 0 + 12, applied once
        settle(host, clears=False, doubles=False)
        assert gap_of(host) == 12
        # A plain offset around both layers: the rules read what it left (6 - 2), outer first.
        ASKED.clear()
        settle(host, tighten=-2, clears=True, doubles=True)
        assert ASKED == {'clear': 4, 'double': 4} and gap_of(host) == 8
        assert not host.cache.doubled
    finally:
        host.close()


@gui(height=None)
def invoice(input_value: str, separation=0, look=None):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, separation))
    try:
        if look is not None:
            look.push()
        imgui.button('Pay now')
        LINES['button'] = (*imgui.get_item_rect_min(), *imgui.get_item_rect_max())
        imgui.text_wrapped(input_value)
        LINES['terms'] = (*imgui.get_item_rect_min(), *imgui.get_item_rect_max())
        if look is not None:
            look.pop()
    finally:
        imgui.pop_style_var()


TERMS = 'Payment is due within 30 days. Please include the invoice number with your transfer, and contact billing.'


@pytest.mark.parametrize('around', [False, True])
@pytest.mark.parametrize('separation', [0, 2])
def test_a_neutral_margin_is_the_plain_draw(separation, around):
    """The button right against the paragraph (separation 0) keeps the plain wrap, box and hit area,
    whether the style is pushed in the body or opened around the view's call."""
    def app(look):
        if not around or look is None:
            return invoice(TERMS, separation=separation, look=look, width=300, name='invoice')
        with look:
            return invoice(TERMS, separation=separation, width=300, name='invoice')

    def drawn(look):
        host = Host(lambda: app(look))
        try:
            settle(host)
            return LINES['button'], LINES['terms'], rects(host, invoice)
        finally:
            host.close()
    plain = drawn(None)
    assert plain[1][2] - plain[1][0] > 200      # the paragraph is as wide as the view, not as the button
    for look in (style(), style(margin=0), style(margin=(0, 0, 0, 0)), style(margin=lambda: None),
                 style(margin=[0, 0]), style(margin=lambda parent, delta: parent + delta)):
        assert drawn(look) == plain
