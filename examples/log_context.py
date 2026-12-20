"""Experiment: `draw_log` where a match's number jumps to it in context.

    .venv/bin/python examples/log_context.py

Search for "error", then click the number in front of a match: the search clears, the page that
holds the match opens with it read in full, and the events around it are what happened before and
after. The original stays runnable as examples/log.py; this file copies `draw_log` locally to try it.
"""
import random

from meltygui import gui, imgui, os_window, save
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_button, draw_pager, draw_search_box, draw_text
from meltygui.view.common.log_view import GUTTER, HOVER, MORE, Found, last
from meltygui.view.common.value_view import PAD, SLATE, look, row


KINDS = ('saved', 'loaded', 'trained epoch', 'evaluated', 'exported', 'warning', 'error')


def event(n):
    """A made up event: mostly one line, some long, a few with a traceback."""
    pick = random.Random(n)
    kind = pick.choice(KINDS)
    text = f'{9 + n // 3600:02d}:{n // 60 % 60:02d}:{n % 60:02d} {kind} run-{pick.randrange(40)} loss={pick.random():.4f}'
    if kind == 'warning':
        text += ' gradient norm above threshold on ' + ', '.join(f'layer.{i}.weight' for i in range(pick.randrange(4, 30)))
    if kind == 'error':
        text += '\nTraceback (most recent call last):\n  File "train.py", line 88, in step\n    loss.backward()\nRuntimeError: CUDA out of memory'
    return text



@save
class Events:
    lines = tuple(event(n) for n in range(2000))


JUMP = None                     # what `entry` returns as `opened` for a click on the number


@gui(cursor=mouse_cursor.HAND, height=None)
def entry(input_value: str, number=0, digits=1., opened=False, jumps=False, width=0., event=None):
    """As log_view.entry. With `jumps`, a click on the number returns (True, JUMP)."""
    clicked = event.left_mouse_clicked()
    on_number = jumps and event.is_hovered() and event.x < digits + GUTTER * .5
    table = look(SLATE)
    gutter = digits + GUTTER
    pitch = row()
    lead = (pitch - imgui.get_text_line_height()) * .5
    draw_list = imgui.get_window_draw_list()
    label = str(number)
    left = digits - imgui.calc_text_size(label).x
    draw_list.add_text(left, lead, table.text if on_number else table.dim, label)
    if on_number:
        draw_list.add_line(left, lead + imgui.get_text_line_height(), digits, lead + imgui.get_text_line_height(),
                           table.text, 1.)
    if opened:
        imgui.dummy(0., lead)
        imgui.dummy(gutter, 0.)
        imgui.same_line(gutter)
        draw_text(input_value, width=width - gutter)
        imgui.dummy(0., lead)
    else:
        imgui.dummy(width, pitch)
        first = input_value.split('\n', 1)[0]
        across, more = imgui.calc_text_size(first).x, imgui.calc_text_size(MORE).x
        whole = first == input_value and across <= width - gutter - PAD
        right = width - PAD - (0. if whole else more)
        draw_list.push_clip_rect(gutter, 0., right, pitch, True)
        draw_list.add_text(gutter, lead, table.text, first)
        draw_list.pop_clip_rect()
        if not whole:
            draw_list.add_text(min(gutter + across, right), lead, table.dim, MORE)
    if event.is_hovered():
        draw_list.add_rect_filled(0., 0., width, imgui.get_cursor_pos_y(), HOVER, 3.)
    if clicked and on_number:
        return True, JUMP
    return clicked, opened != clicked


@gui(scroll=True)
def page(input_value: tuple, lines=(), shown=(), jumps=False, width=0.):
    """As log_view.page. Returns (True, number) for a jump, (True, None) for a flip."""
    digits = imgui.calc_text_size(str(len(lines))).x
    value = input_value
    for at in shown:
        changed, opened = entry(lines[at], key=at, number=at + 1, digits=digits, opened=at in value,
                                jumps=jumps, width=width - PAD)
        if changed and opened is JUMP:
            return True, at
        if changed:
            value = value + (at,) if opened else tuple(n for n in value if n != at)
    return value != input_value, value


@gui(no_save=('found',))
def draw_log_context(input_value: tuple, page_size=20, query='', at=0, opened=(), found=None, draw_state=None):
    if found is None:
        found = draw_state.found = Found()
    size = max(int(page_size), 1)
    pages = last(found.matches(input_value, query), size)
    turned, picked = draw_pager(at or pages, total=pages)
    imgui.same_line()
    searched, query = draw_search_box(query)
    if searched:
        draw_state.query, draw_state.at = query, 0
    elif turned:
        draw_state.at = 0 if picked == pages else picked
    hits = found.matches(input_value, query)
    shown = last(hits, size) if searched else picked
    changed, value = page(opened, lines=input_value, shown=hits[(shown - 1) * size:shown * size], jumps=bool(query),
                         key=(shown, query))
    if changed and isinstance(value, int):
        jump = value
        # In context: no query, the page that holds the match (pages of all entries), the match open.
        target = jump // size + 1
        draw_state.query = ''
        draw_state.at = 0 if target == last(input_value, size) else target
        draw_state.opened = opened if jump in opened else opened + (jump,)
    elif changed:
        draw_state.opened = value


@os_window(name='Log in context', width=760, height=560)
def log_context():
    added, _ = draw_button('Add', width=None)
    if added:
        Events.lines += (event(len(Events.lines)),)
    draw_log_context(Events.lines)
