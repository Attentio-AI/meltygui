"""Two views written apart, and a third that ties what they show together.

    .venv/bin/python examples/parts_sky_and_roster.py

`sky` is a chart drawn by hand. Its author added one line: `with part(star):` around a star's
drawing. `roster` lists the same stars in keyed rows. Its author added nothing: a row is a view
call given the star, which already says where the star is shown. `ties` is the third view, one
more call in the app, drawn over both (`through=True`: the pointer goes through it). It asks
`where` each star is drawn in either and joins the two drawings of what the pointer is on.

Try: point at a star, at a row, at a constellation's name. Drag a star. Drag a row's number.
Make the window short, scroll the roster and point at a star whose row is out of sight: the
roster turns to it (`spot.reveal()`). Drop one star on another and point at both. Drag the
divider between the two.
"""
from meltygui import columns, gui, imgui, os_window, part, pointed, save, where
from meltygui.rust import draw_float

# Levers: sizes in logical pixels, colours as (r, g, b, a) with values above 1 for HDR light.
EDGE = 26.0                         # room around the chart
ROW = 30.0                          # a star's row in the roster
HEAD = 34.0                         # a constellation's name above its rows
PAD = 10.0
NIGHT = (0.015, 0.02, 0.05, 1.0)
LINE = (0.35, 0.45, 0.7, 0.35)
HALO = (0.45, 0.6, 1.0, 0.16)
CORE = (1.6, 1.5, 1.25, 1.0)
PAGE = (0.07, 0.075, 0.09, 1.0)
TEXT = (0.86, 0.88, 0.92, 1.0)
DIM = (0.5, 0.55, 0.65, 1.0)
BAR = (0.45, 0.6, 1.0, 0.55)
TIE = (2.2, 1.5, 0.5, 0.9)          # the ribbon and the rings at its ends
AWAY = (2.2, 1.5, 0.5, 0.35)        # the same, to a row the roster has scrolled away


@save
class Night:
    """The app's stars, kept between runs in Night.pkl beside this file. `x`, `y` and `glow` are 0 to 1."""
    stars = [
        {'name': 'Betelgeuse', 'group': 'Orion', 'x': 0.10, 'y': 0.16, 'glow': 0.95},
        {'name': 'Bellatrix', 'group': 'Orion', 'x': 0.27, 'y': 0.20, 'glow': 0.55},
        {'name': 'Alnilam', 'group': 'Orion', 'x': 0.20, 'y': 0.42, 'glow': 0.60},
        {'name': 'Saiph', 'group': 'Orion', 'x': 0.12, 'y': 0.66, 'glow': 0.45},
        {'name': 'Rigel', 'group': 'Orion', 'x': 0.30, 'y': 0.62, 'glow': 1.00},
        {'name': 'Vega', 'group': 'Lyra', 'x': 0.55, 'y': 0.12, 'glow': 0.98},
        {'name': 'Sheliak', 'group': 'Lyra', 'x': 0.60, 'y': 0.30, 'glow': 0.35},
        {'name': 'Sulafat', 'group': 'Lyra', 'x': 0.50, 'y': 0.33, 'glow': 0.38},
        {'name': 'Deneb', 'group': 'Cygnus', 'x': 0.86, 'y': 0.14, 'glow': 0.85},
        {'name': 'Sadr', 'group': 'Cygnus', 'x': 0.80, 'y': 0.34, 'glow': 0.50},
        {'name': 'Albireo', 'group': 'Cygnus', 'x': 0.72, 'y': 0.58, 'glow': 0.42},
        {'name': 'Schedar', 'group': 'Cassiopeia', 'x': 0.46, 'y': 0.70, 'glow': 0.52},
        {'name': 'Caph', 'group': 'Cassiopeia', 'x': 0.58, 'y': 0.80, 'glow': 0.48},
        {'name': 'Navi', 'group': 'Cassiopeia', 'x': 0.66, 'y': 0.68, 'glow': 0.50},
        {'name': 'Ruchbah', 'group': 'Cassiopeia', 'x': 0.78, 'y': 0.82, 'glow': 0.40},
    ]
    split = []                      # the two panes' widths, as the divider left them


# --- the first view, by one author: a chart ----------------------------------
def spot_of(star, width, height):
    """Where a star is on a chart of that size, and the radius of its light."""
    return (EDGE + star['x'] * (width - 2.0 * EDGE), EDGE + star['y'] * (height - 2.0 * EDGE),
            2.0 + 6.0 * star['glow'])


@gui(no_save=('held',))
def sky(input_value: list, held=-1, width=0.0, height=0.0, draw_state=None, event=None):
    """Every star at its place, as large as it glows. Drag one to move it."""
    if event.left_mouse_down():
        held = -1
        for at, star in enumerate(input_value):
            x, y, size = spot_of(star, width, height)
            if abs(event.x - x) <= size + 6.0 and abs(event.y - y) <= size + 6.0:
                held = at
        draw_state.held = held
    moved = event.left_mouse_drag() and 0 <= held < len(input_value)
    if moved:
        star = input_value[held]
        star['x'] = min(max(star['x'] + event.dx / max(width - 2.0 * EDGE, 1.0), 0.0), 1.0)
        star['y'] = min(max(star['y'] + event.dy / max(height - 2.0 * EDGE, 1.0), 0.0), 1.0)
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0.0, 0.0, width, height, NIGHT)
    for a, b in zip(input_value, input_value[1:]):
        if a['group'] == b['group']:
            (ax, ay, _), (bx, by, _) = spot_of(a, width, height), spot_of(b, width, height)
            draw.add_line(ax, ay, bx, by, LINE, 1.0)
    for star in input_value:
        x, y, size = spot_of(star, width, height)
        with part(star):                                    # the one line this author added
            draw.add_circle_filled(x, y, size * 2.4, HALO)
            draw.add_circle_filled(x, y, size, CORE)
    return moved, input_value


# --- the second view, by another author: a roster -----------------------------
@gui(listen=())
def heading(input_value: str, width=0.0, height=0.0):
    draw = imgui.get_window_draw_list()
    draw.add_text(PAD, height - imgui.get_text_line_height() - 5.0, DIM, input_value.upper())
    draw.add_line(PAD, height - 1.0, width - PAD, height - 1.0, LINE, 1.0)


@gui
def entry(input_value: dict, width=0.0, height=0.0):
    """One star: its name, a bar as long as it glows and the number to drag or type."""
    draw = imgui.get_window_draw_list()
    draw.add_text(PAD, (height - imgui.get_text_line_height()) * 0.5, TEXT, input_value['name'])
    field = 76.0
    room = max(width - 130.0 - field - 2.0 * PAD, 0.0)
    draw.add_rect_filled(130.0, height * 0.5 - 2.0, 130.0 + room * min(max(input_value['glow'], 0.0), 1.0),
                         height * 0.5 + 2.0, BAR, 2.0)
    edited, input_value['glow'] = draw_float(input_value['glow'], name='glow', left=width - field - PAD, top=3.0,
                                             width=field, height=height - 6.0)
    return edited, input_value


@gui(scroll=True, tint=PAGE)
def roster(input_value: list, width=0.0, height=0.0):
    """The stars by constellation, one row each."""
    top, changed, group = 0.0, False, None
    for star in input_value:
        if star['group'] != group:
            group = star['group']
            heading(group, key=('group', group), left=0.0, top=top, width=width, height=HEAD)
            top += HEAD
        edited, _ = entry(star, key=star['name'], left=0.0, top=top, width=width, height=ROW)
        changed = changed or edited
        top += ROW
    return changed, input_value


# --- the third view: what the two show, tied together --------------------------
def ribbon(draw, a, b, frame):
    """A ring on each drawing and a curve between them. `b` out of sight in `frame` ends at its edge."""
    ax, ay = a.x + a.width * 0.5, a.y + a.height * 0.5
    draw.add_circle(ax, ay, a.width * 0.5 + 3.0, TIE, 32, 1.5)
    bx, by, colour = b.x, b.y + b.height * 0.5, TIE
    if b.visible:
        draw.add_rect(b.x + 2.0, b.y + 2.0, b.x + b.width - 2.0, b.y + b.height - 2.0, TIE, 5.0, 0, 1.5)
    else:
        by, colour = min(max(by, frame.y + 6.0), frame.y + frame.height - 6.0), AWAY
        draw.add_circle_filled(bx + 5.0, by, 3.0, colour)
    reach = max(abs(bx - ax) * 0.5, 30.0)
    draw.add_bezier_cubic(ax + a.width * 0.5 + 3.0, ay, ax + reach, ay, bx - reach, by, bx, by, colour, 2.0)


@gui(through=True)
def ties(input_value: list):
    """Drawn over both views. A star the pointer is on, in either, is joined to its other drawing,
    and a constellation's name to all of its stars."""
    draw = imgui.get_window_draw_list()
    frame = where(input_value, roster)              # the roster itself: a view call given the stars
    top = pointed(sky)                              # the one star under the pointer where several overlap
    for star in input_value:
        drawn, listed = where(star, sky), where(star, roster)
        if any(spot.pointed for spot in drawn + listed + where(star['group'], roster)):
            for a in drawn:
                for b in listed:
                    if top is not None and top.value is star:
                        b.reveal()                  # the roster turns to the row of the star pointed at
                    ribbon(draw, a, b, frame[0])


@os_window(name='Sky and roster', width=980, height=600, app_id='meltygui-parts-sky-roster')
def observatory():
    with columns(('sky', 'roster'), sizes=Night.split or None, mins=(220, 240), padding=0) as panes:
        with panes.cell('sky'):
            sky(Night.stars)
        with panes.cell('roster'):
            roster(Night.stars)
        Night.split[:] = panes.sizes()
    ties(Night.stars, left=0.0, top=0.0)            # the one line the app added: the third view, over both
