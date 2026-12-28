"""Manual caller retention for a custom control. For automatic Inspect see examples/point_pair.py.

Right-click a bar and drag its gain. Compare Through callers with Independent.
meters() toggles cache.with_callers(live) for this demo's floating controls. Break in
edited() to see the stack as draw_float returns on Python 3.12 or newer.
"""
import sys

from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_float, draw_tabs


@save
class Trial:
    layout = "Nested"
    mode = "Through callers"
    channel = "Right"
    levels = {"Left": .5, "Right": .5}


COLORS = {"Left": (0.18, 0.75, 0.70), "Right": (1.0, 0.56, 0.24)}
LAYOUTS = ("Inline", "Floating", "Nested")
MODES = ("Through callers", "Independent")
BARS = {52: "Left", 118: "Right"}
last_edit = ()
observing = False


def sample(frame):
    """Keep text only. The debugger can stop here on the control's return."""
    rows = []
    while frame:
        code = frame.f_code
        if code.co_filename == __file__ or code.co_name == "draw_float":
            if code.co_name == "<module>":
                break
            values = frame.f_locals
            detail = ""
            if code.co_name == "bar":
                detail = f"gain = {values['gain']:.4g}"
            elif code.co_name == "draw_float":
                detail = f"value = {values['value']:.4g}"
            rows.append((code.co_name, frame.f_lineno, detail))
        frame = frame.f_back
    return tuple(reversed(rows))


def edited(code, offset, result):
    global last_edit
    if result[0]:
        last_edit = sample(sys._getframe(1))  # Break here during a drag.


def observe():
    # Only this example watches the existing number control, leaving its body alone.
    monitor = getattr(sys, "monitoring", None)
    if monitor is None:
        return False
    for slot in (3, 4):
        if monitor.get_tool(slot) is None:
            monitor.use_tool_id(slot, "Gain stack")
            monitor.register_callback(slot, monitor.events.PY_RETURN, edited)
            monitor.set_local_events(slot, draw_float.__gui_definition__[0].__code__, monitor.events.PY_RETURN)
            return True
    return False


@gui
def draw_inspector(input_value: float, channel="Right"):
    imgui.set_cursor_pos((12, 10))
    imgui.text_colored(channel, *COLORS[channel])
    imgui.same_line()
    imgui.text("gain")
    imgui.set_cursor_pos((12, 34))
    changed, gain = draw_float(input_value, width=284)
    imgui.set_cursor_pos((12, 72))
    imgui.text("Python stack at last edit" if last_edit else "Python stack in inspector")
    for name, line, detail in last_edit or sample(sys._getframe()):
        imgui.set_cursor_pos_x(12)
        imgui.text_colored(f"{line:>3}", .45, .51, .59)
        imgui.same_line()
        imgui.text(f"{name}()")
        if detail:
            imgui.same_line()
            imgui.text_colored(detail, *COLORS[channel])
    return changed, gain


def bar(draw, y, gain):
    width = 200 * gain
    draw.add_rect_filled(16, y, 16 + width, y + 18, COLORS[BARS[y]])


def mixer(draw, levels):
    bar(draw, 52, levels["Left"])
    bar(draw, 118, levels["Right"])


class Drawing:
    def __init__(self, event, levels, live):
        global last_edit
        self.draw = imgui.get_window_draw_list()
        self.levels = levels
        self.live = live
        self.edit = None
        event.reach(10, 24, 292, 148)
        if event.right_mouse_clicked():
            for y, channel in BARS.items():
                if y - 25 <= event.y < y + 26 and Trial.channel != channel:
                    Trial.channel = channel
                    last_edit = ()

    def add_rect_filled(self, left, top, right, bottom, color):
        channel = BARS[top]
        ink = color if Trial.channel == channel else (.72, .76, .82)
        self.draw.add_text(left, top - 24, ink, channel)
        self.draw.add_text(200, top - 24, ink, f"{right - left:.4g} px")
        self.draw.add_rect_filled(left, top, 286, bottom, (.075, .082, .1))
        self.draw.add_rect_filled(min(left, right), top, max(left, right), bottom, color)
        if Trial.channel == channel:
            changed, value = draw_inspector(
                self.levels[channel], channel=channel, key=(channel, int(self.live)),
                name="Inspect", melty_window=True, min_width=310, min_height=254,
                initial=dict(left=338, top=0, width=342, height=260))
            if changed:
                self.edit = channel, value


@gui
def meters(input_value: dict, live=True, cache=None, event=None):
    cache.with_callers(live)
    drawing = Drawing(event, input_value, live)
    mixer(drawing, input_value)
    if drawing.edit:
        channel, value = drawing.edit
        input_value[channel] = value
        cache.invalidate_node(cache.current)
    return bool(drawing.edit), input_value


@gui(listen=())
def rack(input_value: str, live=True):
    meters(Trial.levels, live=live, melty_window=input_value != "Inline", name="Mixer",
           initial=dict(left=12, top=16, width=306, height=172), min_width=300, min_height=154)


if __name__ == "__main__":
    observing = observe()

    @os_window(width=758, height=510, name="Live callers", app_id="meltygui-live-callers")
    def live_callers(cache):
        global last_edit
        imgui.set_cursor_pos((12, 12))
        reset, _ = draw_button("Reset", width=None)
        imgui.same_line()
        layout, Trial.layout = draw_tabs(Trial.layout, options=LAYOUTS, width=288)
        imgui.same_line()
        mode, Trial.mode = draw_tabs(Trial.mode, options=MODES, width=336)
        if reset:
            Trial.levels.update(Left=.5, Right=.5)
            cache.invalidate(Trial.levels)
        if reset or layout or mode:
            last_edit = ()
        imgui.set_cursor_pos((12, 49))
        imgui.text("Right-click a bar, then drag its gain." if observing else "Control tracing unavailable")
        rack(Trial.layout, live=Trial.mode == MODES[0], name="Rack", key=Trial.layout,
             melty_window=Trial.layout == "Nested",
             initial=dict(left=12, top=84, width=338, height=232), min_width=332, min_height=228)
