"""Drag Offset. Each row on the left is a clip that was actually pushed.

Hover a row to find its clip and hold Original to compare.
Choose Stops, then drag the number on a row to set the offset of its level.
"""
from contextlib import nullcontext
from math import floor

from meltygui import Source, columns, gui, imgui, os_window, rows, style
from meltygui.core.styling import clip_stack
from meltygui.rust import draw_any, draw_button, draw_editor, draw_tabs, draw_tiles


class Look:
    clip = 3


class Options:
    amount = 3
    rule = "Add"
    scene = "Clamp"
    position = (0., 0.)
    dividers = ()
    outlines = True
    hover = None    # index of the listed clip under the pointer


SCENES = "Clamp", "Frames", "Raw", "Panes", "Scroll", "Tiles"
RULES = "Add", "Stops", "Parent + n", "Pin", "Sides"
SIDES = [7, -9, 52, 34]
STOPS = [3, 0]      # one offset per level of the clip stack, the last repeats

colors = ((.08, .15, .22), (.17, .38, .46), (.36, .81, .78), (.17, .43, .52))
bright = (.70, 1.03, .91)
white = (.92, .96, 1.)
WAS, NOW = (1., 1., 1., .45), (.30, .86, 1., .9)
CLAMP = (1.08, .55, .26, 1.)


class Handle:
    presses = 0


@gui
def handle(input_value: tuple, state: Handle, event=None, width=0., height=0.):
    if event.left_mouse_down():
        state.presses += 1
    position = input_value
    if event.left_mouse_drag():
        # The handle moves with the pointer. Its event stays local to its new origin.
        position = input_value[0] + event.total_dx, input_value[1] + event.total_dy
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, height, (.17, .51, .55), 7.)
    draw.add_text(15, 12, white, "Drag me")
    draw.add_text(15, 36, bright, f"Presses    {state.presses}")
    return position != input_value, position


@gui
def container(input_value: tuple, width=0., height=0.):
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, height, colors[0])
    draw.add_text(18, 16, NOW, f"Layout    {width:g} x {height:g}")
    x, y = input_value
    return handle(input_value, left=width-76+x, top=height-38+y, width=152, height=68)


@gui
def frame(input_value, width=0., height=0., event=None, draw_state=None, clicks=0):
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, height, colors[input_value])
    if input_value:
        frame(input_value-1, left=10, top=10, width=width-20, height=height-20)
    else:
        if event.left_mouse_down():
            clicks += 1
            draw_state.clicks = clicks
        for x in range(0, int(width), 10):
            length = 20 if x % 100 == 0 else 11 if x % 50 == 0 else 5
            draw.add_rect_filled(x, 0, x+1, length, bright)
            draw.add_rect_filled(x, height-length, x+1, height, bright)
        draw.add_text(24, 36, bright, "THREE INSETS")
        draw.add_text(24, 66, white, f"Inside    {width:g} x {height:g} px")
        draw.add_text(24, 94, white, f"Presses    {clicks}")


@gui
def card(width=0., height=0., draw_state=None, presses=0):
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, height, colors[0])
    # A header mask that shares three sides with the view.
    imgui.push_clip_rect(0, 0, width, 44, True)
    draw.add_rect_filled(0, 0, width, 44, colors[1])
    draw.add_text(16, 14, white, "Header push, three shared sides, and a caption long enough for its clip to cut " * 2)
    imgui.pop_clip_rect()
    imgui.push_clip_rect(24, 68, width-24, height-64, True)
    draw.add_rect_filled(24, 68, width-24, height-64, colors[3])
    imgui.set_cursor_screen_pos((44, 88))
    if imgui.invisible_button("pad", 220, 52):
        presses += 1
    draw.add_rect_filled(44, 88, 264, 140, colors[0])
    draw.add_text(58, 106, bright, f"Raw pad     {presses}")
    if draw_button("Retained", left=284, top=88, width=120, height=52)[0]:
        presses += 1
    imgui.push_clip_rect(44, 160, 404, 204, True)
    draw.add_rect_filled(44, 160, 404, 204, colors[2])
    draw.add_text(56, 174, colors[0], "Nested push")
    imgui.pop_clip_rect()
    imgui.pop_clip_rect()
    # No clip of their own: these stay with the view.
    imgui.set_cursor_screen_pos((24, height-48))
    if imgui.button("Loose ImGui button", 180, 32):
        presses += 1
    draw.add_text(220, height-40, white, "loose text")
    draw_state.presses = presses


@gui
def panel(input_value, width=0., height=0., event=None, draw_state=None, hits=0):
    if event.left_mouse_down():
        hits += 1
        draw_state.hits = hits
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, height, colors[input_value])
    draw.add_rect_filled(0, 0, width, 3, bright)
    draw.add_text(10, 12, white, f"{width:g}\nx {height:g}\n\nHits {hits}")


def panes():
    across = columns(2, mins=(96, 210), padding=12)
    with across[0]:
        panel(1)
    with across[1]:
        down = rows(2, mins=110, padding=12)
        for i, slot in enumerate(down):
            with slot:
                panel(i * 3, key=i)
    return across.sizes()[0], down.sizes()[0]


@gui(height=44)
def line(input_value, width=0., height=0., draw_state=None, on=False):
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, height, colors[1 + input_value % 3])
    imgui.set_cursor_screen_pos((10, 10))
    changed, on = imgui.checkbox(f"Row {input_value:02d}", on)
    if changed:
        draw_state.on = on


@gui(scroll=True)
def scroller(input_value, width=0., height=0.):
    for i in range(input_value):
        line(i, key=i, left=12, top=12+i*56, width=width-24)


camera = {"Exposure": 1.25, "Tint": (.4, .7, 1.1), "Bloom": True}
source = Source("exposure = 1.25\ntint = (0.4, 0.7, 1.1)\n\n\ndef shade(rgb):\n    return rgb * exposure\n")
tiles = {"axis": "y", "cells": [{"axis": "x", "cells": [{}, {"view": "code"}]}]}


@gui
def inspector(input_value):
    draw_any(camera, expand=2)


@gui
def code(input_value):
    draw_editor(source, fold_defaults=False)


views = inspector, code


@gui
def sample(input_value: tuple, scene="Clamp", enabled=True, version=None, width=0., height=0.):
    with style(Look) if enabled else nullcontext():
        if scene == "Clamp":
            w, h = min(360., max(80., width-230)), min(220., max(72., height-160))
            return container(input_value, left=(width-w)*.5, top=(height-h)*.5, width=w, height=h)
        elif scene == "Frames":
            frame(3)
        elif scene == "Raw":
            card()
        elif scene == "Panes":
            dividers = panes()
            return dividers != input_value, dividers
        elif scene == "Scroll":
            scroller(24)
        else:
            draw_tiles(tiles, views=views)


def rule(name, n):
    if name == "Add":
        return n
    if name == "Stops":
        return list(STOPS)
    if name == "Parent + n":
        return lambda parent: parent + n
    if name == "Pin":
        return lambda: n
    return tuple(SIDES)




def outline(draw, rect, color, thick=1.):
    # Whole pixels, as the compositor places a view's texture: the outline
    # covers the clip at a fractional position or window size too.
    x, y, w, h = rect
    left, top, right, bottom = (floor(v + .5) for v in (x, y, x+w, y+h))
    draw.add_rect(left, top, right, bottom, color, 0., 0, thick)


SIDE = 397
LINE = 18
STOP = 136      # left edge of the column that edits a level's stop


@gui
def listing(input_value, rows=(), stops=None, width=0., height=0., event=None, draw_state=None, first=0, grab=None):
    """The clip tree. Returns (changed, index of the row under the pointer).
    With `stops`, dragging a row's number edits STOPS at that row's level."""
    fit = max(1, int(height // LINE) - 1)
    first = max(0, min(first - int(event.mouse_wheel() * 3), len(rows) - fit))
    draw_state.first = first
    event.mouse_moved()
    over = None
    if event.is_hovered():
        i = first + int(event.y // LINE)
        if 0 <= i < min(len(rows), first + fit):
            over = i
    edited = False
    event.reach(STOP, 0, STOP + 40 if stops is not None else STOP, height)
    if stops is not None:
        if event.left_mouse_down():
            i = first + int(event.start_y // LINE)
            grab = (rows[i][0], stops[min(rows[i][0], len(stops)-1)]) if i < len(rows) else None
            draw_state.grab = grab
        if event.left_mouse_drag() and grab is not None:
            # Every clip counts one level, so the row's depth is its stop.
            depth, start = grab
            value = start + round(event.total_dx / 6)
            STOPS.extend(STOPS[-1:] * (depth + 1 - len(STOPS)))
            edited, STOPS[depth] = STOPS[depth] != value, value
            over = input_value
    draw = imgui.get_window_draw_list()
    for i, (depth, name, (l, t, r, b)) in enumerate(rows[first:first+fit], first):
        y = (i - first) * LINE
        if i == over:
            draw.add_rect_filled(0, y, width, y + LINE, (.17, .38, .46, .55))
        draw.push_clip_rect(0, y, STOP - 4, y + LINE, True)
        draw.add_text(4 + depth * 9, y + 1, white, name)
        draw.pop_clip_rect()
        if stops is not None:
            draw.add_rect_filled(STOP, y + 1, STOP + 40, y + LINE - 1, (.17, .43, .52))
            draw.add_text(STOP + 8, y + 1, bright, f"{stops[min(depth, len(stops)-1)]:+d}")
        draw.add_text(STOP + 48, y + 1, NOW, f"{l:+3.0f} {t:+3.0f} {r:+3.0f} {b:+3.0f}")
    if len(rows) > fit:
        draw.add_text(4, fit * LINE + 1, WAS, f"{first+1} to {min(len(rows), first+fit)} of {len(rows)}, wheel for more")
    return over != input_value or edited, over


@os_window(name="Clip stack", app_id="clip-stack", width=1180, height=700)
def studio(width=0., height=0., cache=None):
    # The buttons come first: what Reset writes is read by every control below it in this run.
    imgui.button("Original")
    original = imgui.is_item_active()
    imgui.same_line()
    _, Options.outlines = imgui.checkbox("Outlines", Options.outlines)
    imgui.same_line()
    if imgui.button("Reset"):
        Options.position = (0., 0.)
        Options.amount, Options.rule, SIDES[:], STOPS[:] = 3, "Add", (7, -9, 52, 34), (3, 0)
    _, Options.scene = draw_tabs(Options.scene, options=SCENES, width=SIDE)
    _, Options.rule = draw_tabs(Options.rule, options=RULES, name="rule", width=SIDE)
    imgui.push_item_width(SIDE-70)
    if Options.rule == "Sides":
        _, SIDES[:] = imgui.slider_int4("X Y W H", *SIDES, -100, 120)
    elif Options.rule == "Stops":
        imgui.text_disabled("Drag the number on a level")
    else:
        _, Options.amount = imgui.slider_int("Offset", Options.amount, -12, 42)
    imgui.pop_item_width()
    value = rule(Options.rule, Options.amount)
    if value != Look.clip:
        Look.clip = value
    imgui.spacing()
    imgui.text_colored("Requested", *NOW)
    imgui.same_line()
    imgui.text_colored("Clamped", *CLAMP)
    imgui.same_line(STOP + 48)
    imgui.text_disabled("  X   Y   W   H")
    top = float(round(imgui.get_cursor_screen_pos()[1]))

    # The rule's inputs are an argument, so the view resolves before the tree is read.
    version = Options.rule, Options.amount, tuple(SIDES), tuple(STOPS)
    value = Options.dividers if Options.scene == "Panes" else Options.position
    changed, value = sample(value, scene=Options.scene, enabled=not original,
                            version=version, left=SIDE+10, top=0, width=width-SIDE-10, height=height)
    if changed:
        if Options.scene == "Panes":
            Options.dividers = value
        else:
            Options.position = value
    clips = clip_stack.tree(cache)

    if clips:
        rows_ = tuple((clip.depth, clip.name, clip.shift) for clip in clips)
        _, Options.hover = listing(Options.hover, rows=rows_, stops=tuple(STOPS) if Options.rule == "Stops" else None,
                                   left=0, top=top, width=SIDE, height=height-top)
    else:
        Options.hover = None
        imgui.text_disabled("No clip in a style scope")
    if Options.outlines and width > SIDE+10:
        draw = imgui.get_window_draw_list()
        draw.push_clip_rect(SIDE+10, 0, width, height, True)
        selected = Options.hover
        if selected is not None and selected < len(clips):
            shown = (clips[selected],)
        elif Options.scene in ("Tiles", "Scroll"):
            shown = [clip for clip in clips if clip.depth == 0]
        else:
            shown = clips
        for clip in shown:
            outline(draw, clip.now, NOW)
            if clip.clamped != clip.now:
                outline(draw, clip.clamped, CLAMP, 2.)
        draw.pop_clip_rect()
