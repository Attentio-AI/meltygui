"""Which result came from which input? Plain numbers, `y = x * x`, and -2.0 and 2.0 both give 4.0.

    .venv/bin/python examples/parts_numbers.py

The inputs are the stock `draw_any(xs)`, which marks each row as `(xs, index)`. `plot` draws the
results by hand and marks each ball as `(ys, index)`: a result is named by its place, because its
value names both of them. Neither view knows the other or the function.

`ties` is not told which result comes from which input. It nudges each input, sees which results
move and how fast (`probe`), and joins the two with that slope on the tie: -4 for the 4.0 that
came from -2.0 and +4 for the other.

Try: point at each ball and at each row before editing anything. Drag an input through zero: its
tie stays while the slope changes sign. Set both inputs to 2 and point again. Put another
function in place of `square`: `lambda xs: [sum(xs), max(xs)]` ties an input to several results.
"""
from meltygui import columns, gui, imgui, os_window, part, save, where
from meltygui.rust import draw_any

# Levers: sizes in logical pixels, colours as (r, g, b, a) with values above 1 for HDR light.
BALL = 13.0
HEAD = 84.0                         # room above the highest ball, where the ties come in
HALF = 4.0                          # the result drawn half way up: the scale never jumps, large values close up
NUDGE = 2.0 ** -13                  # how far `probe` moves an input, as a share of it
PAGE = (0.07, 0.075, 0.09, 1.0)
AXIS = (0.35, 0.4, 0.5, 1.0)
FILL = (0.3, 0.55, 1.0, 1.0)
TEXT = (0.86, 0.88, 0.92, 1.0)
TIE = (2.0, 1.4, 0.5, 1.0)


def square(values):
    return [x * x for x in values]


# --- the results, drawn by hand ----------------------------------------------
@gui(listen=())
def plot(input_value: list, width=0.0, height=0.0):
    """Each result as a ball as high as its value, in the order of the list, the number at its foot."""
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0.0, 0.0, width, height, PAGE)
    zero, lane = height * 0.85, width / max(len(input_value), 1)
    draw.add_line(0.0, zero, width, zero, AXIS, 1.0)
    for at, y in enumerate(input_value):
        x, up = lane * (at + 0.5), y / (HALF + abs(y))
        level = zero - up * (max(zero - HEAD, 0.0) if up > 0.0 else height - zero - BALL)
        draw.add_line(x, zero, x, level, AXIS, 2.0)
        with part((input_value, at)):
            draw.add_circle_filled(x, level, BALL, FILL, 32)
        text = f'{y:.2f}'
        wide, tall = imgui.calc_text_size(text)
        draw.add_text(x - wide * 0.5, zero + BALL + 3.0 if up >= 0.0 else zero - BALL - 3.0 - tall, TEXT, text)


# --- what ties them ------------------------------------------------------------
def probe(function, values):
    """{(input, result): slope} by index: each input nudged down and up, and the results that moved.
    A result that is level there (x * x at 0) still moves, with slope 0."""
    here, slopes = function(list(values)), {}
    for at, value in enumerate(values):
        step = max(abs(value), 1.0) * NUDGE
        low, high = (function([*values[:at], value + way, *values[at + 1:]]) for way in (-step, step))
        for to, (a, y, b) in enumerate(zip(low, here, high)):
            if a != y or b != y:
                slopes[at, to] = (b - a) / (2.0 * step)
    return slopes


@gui(listen=(), through=True)
def ties(input_value: list, results: list, function=None):
    """Drawn over both views: the input or the result under the pointer joined to what it moves or is moved by."""
    draw = imgui.get_window_draw_list()
    for (at, to), slope in probe(function, input_value).items():
        for x in where((input_value, at)):
            for y in where((results, to)):
                if x.pointed or y.pointed:
                    tie(draw, x, y, f'{slope:+.2f}')


def tie(draw, a, b, text):
    """A frame on the input, a ring on the result and a curve that comes in from above it, `text` half way."""
    draw.add_rect(a.x + 2.0, a.y + 1.0, a.x + a.width - 2.0, a.y + a.height - 1.0, TIE, 4.0, 0, 1.5)
    x, y, size = b.x + b.width * 0.5, b.y + b.height * 0.5, b.width * 0.5 + 3.0
    draw.add_circle(x, y, size, TIE, 32, 1.5)
    left, top, end = a.x + a.width - 2.0, a.y + a.height * 0.5, y - size
    bend = left + (x - left) * 0.6
    draw.add_bezier_cubic(left, top, bend, top, x, min(top, end), x, end, TIE, 2.0)
    wide, tall = imgui.calc_text_size(text)
    x, y = (left + 3.0 * bend + 4.0 * x) / 8.0 - wide * 0.5, (4.0 * top + 3.0 * min(top, end) + end) / 8.0 - tall * 0.5
    draw.add_rect_filled(x - 5.0, y - 2.0, x + wide + 5.0, y + tall + 2.0, PAGE, 4.0)
    draw.add_text(x, y, TIE, text)


# --- the app ------------------------------------------------------------------
if __name__ == '__main__':
    @save
    class Numbers:
        """The app's inputs, kept between runs in Numbers.pkl beside this file."""
        xs = [-2.0, 2.0]
        split = []                      # the two panes' widths, as the divider left them

    @os_window(name='y = x * x', width=820, height=420, app_id='meltygui-parts-numbers')
    def app():
        with columns(('inputs', 'results'), sizes=Numbers.split or (300, None), mins=(180, 200), padding=0) as panes:
            with panes.cell('inputs'):
                draw_any(Numbers.xs, name='xs')
            ys = square(Numbers.xs)
            with panes.cell('results'):
                plot(ys)
            Numbers.split[:] = panes.sizes()
        ties(Numbers.xs, results=ys, function=square, left=0.0, top=0.0)
