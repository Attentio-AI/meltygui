"""A read-only ranking: one column per item, the largest number first.

    .venv/bin/python examples/pairs_author_b.py
"""
from meltygui import gui, imgui, os_window, part

# Levers: sizes in logical pixels, colours.
PAD = 10.0                      # around the whole ranking
GAP = 6.0                       # between two columns
SPACE = 4.0                     # between a column and its labels
LOW = (0.36, 0.22, 0.18)        # a column near zero
HIGH = (0.95, 0.66, 0.24)       # the largest
BASE = (0.30, 0.33, 0.38)       # the line the columns stand on
TEXT = (0.92, 0.94, 0.96)
DIM = (0.60, 0.64, 0.70)


def fit(text, room):
    """The start of `text` that `room` pixels hold."""
    while imgui.calc_text_size(text).x > room:
        text = text[:-1]
    return text


@gui(listen=())
def podium(input_value: dict, width=0.0, height=0.0):
    """Columns share the width. The tallest fills the height its two labels leave."""
    if not input_value:
        return
    draw_list = imgui.get_window_draw_list()
    ranked = sorted(input_value.items(), key=lambda item: (-item[1], str(item[0])))
    largest = max(ranked[0][1], 0)
    line = imgui.get_text_line_height()
    base = height - PAD - line - SPACE
    room = max(base - PAD - line - SPACE, 0.0)
    pitch = (width - 2.0 * PAD + GAP) / len(ranked)
    wide = max(pitch - GAP, 1.0)

    def label(text, top, color):
        text = fit(text, wide)
        draw_list.add_text(left + (wide - imgui.calc_text_size(text).x) * 0.5, top, color, text)

    for at, (key, number) in enumerate(ranked):
        share = max(number, 0) / largest if largest else 0.0
        left, tall = PAD + at * pitch, room * share
        color = tuple(low + (high - low) * share for low, high in zip(LOW, HIGH))
        draw_list.add_rect_filled(left, base - tall, left + wide, base, color, 3.0, imgui.DRAW_ROUND_CORNERS_TOP)
        part(key, left, base - tall, wide, tall)
        # In full, else rounded, else left out: cut digits would read as another number.
        counts = f'{number:,}', f'{number:.2g}'.replace('e+0', 'e')
        label(next((text for text in counts if fit(text, wide) == text), ''), base - tall - SPACE - line, TEXT)
        label(str(key), base + SPACE, DIM)
    draw_list.add_rect_filled(PAD, base, width - PAD, base + 1.0, BASE)


STOCK = {'bolts': 12, 'nuts': 12, 'gears': 7, 'belts': 12, 'pins': 3}

if __name__ == '__main__':
    @os_window(name='Podium', app_id='meltygui-pairs-author-b', width=420, height=260, min_width=160, min_height=120)
    def root():
        podium(STOCK)
