"""The curator desk with the shortlist as a grid: an item per row, a preparation step per column.

    .venv/bin/python examples/curator_grid.py

The idea tried beside examples/curator.py, which stays as it was. A press on a cell ticks that
step for that item; a press on a column's heading ticks it for every item, or clears it when all
have it. The heading counts how many are done, so the step holding the exhibition back stands out.
A press on a name previews it in the middle. Everything else is as in curator.py.
The desk is kept in `CuratorGrid.pkl` beside this file, apart from curator.py's.

A column heading counts the items done; the step under the pointer is named above the names.
Levers: `CELL`, `TICK` and `HOVER` for the cell colours.
"""
from pathlib import Path

from meltygui import columns, gui, imgui, os_window, save
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_button, draw_finder, draw_text

GAP = 8.0
MAX_COMPARE = 4                     # pinned cards; the preview makes one more
HEAD = (1.30, 1.18, 0.96)           # a card's name, brighter than white
TEXT = (0.88, 0.90, 0.93)           # fields and notes
DIM = (0.58, 0.62, 0.68)
CHECK, BOX, CLOSE, PIN = '', '', '', ''
STEPS = ('Condition report', 'Conservation', 'Photography', 'Label copy', 'Mount', 'Install')
CELL = (0.16, 0.19, 0.24)
TICK = (0.10, 0.62, 0.74)            # a step done
HOVER = (0.26, 0.31, 0.38)
EXPORT = Path(__file__).with_name('curator_grid_shortlist.md')

# id, name, kind, locality, year, collector, condition, notes
COLLECTION = (
    ('MIN-1874.002', 'Smoky quartz cluster', 'Mineral', 'Cairngorm, Scotland', 1874, 'A. Ross', 'Good',
     'Six terminated crystals on a feldspar matrix. One tip chipped in transit in 1931, repaired with shellac. '
     'Strong colour zoning shows under raking light.'),
    ('MIN-1902.117', 'Native copper', 'Mineral', 'Keweenaw Peninsula, Michigan', 1902, 'E. Hart', 'Fair',
     'Dendritic sheet, 22 cm. Green patina on the reverse; earlier cleaning left abrasions on the face. '
     'Heavy: needs a cradle mount.'),
    ('MIN-1955.031', 'Fluorite on calcite', 'Mineral', 'Weardale, England', 1955, 'J. Tolley', 'Excellent',
     'Purple cubes with daylight fluorescence. Light sensitive: limit to 50 lux and rotate off display after six months.'),
    ('MIN-1988.204', 'Azurite rosette', 'Mineral', 'Bisbee, Arizona', 1988, 'M. Okafor', 'Good',
     'Deep blue rosette on limonite. Malachite alteration starting at one edge. Keep relative humidity below 50 percent.'),
    ('MIN-2003.009', 'Meteorite slice', 'Mineral', 'Gibeon, Namibia', 2003, 'Purchase', 'Excellent',
     'Etched iron with Widmanstatten pattern. Oiled against rust; handle with nitrile gloves only.'),
    ('FOS-1861.040', 'Ammonite', 'Fossil', 'Lyme Regis, England', 1861, 'M. Anning circle', 'Good',
     'Pyritised ammonite, 14 cm. Pyrite decay checked in 2019, none active. Original handwritten label survives.'),
    ('FOS-1909.212', 'Trilobite plate', 'Fossil', 'Burgess Shale, Canada', 1909, 'C. Walcott party', 'Fair',
     'Three specimens on one slab. A crack runs through the lower left. Research loan history makes it a strong story piece.'),
    ('FOS-1933.077', 'Mammoth molar', 'Fossil', 'North Sea, Dogger Bank', 1933, 'Trawler Ivy', 'Good',
     'Dredged by a fishing trawler. Surface consolidated in 1990. Visitors may touch the replica, not the original.'),
    ('FOS-1967.150', 'Fern frond in shale', 'Fossil', 'Mazon Creek, Illinois', 1967, 'R. Pell', 'Excellent',
     'Siderite nodule split to show both halves. Pair the halves in one mount.'),
    ('FOS-1998.003', 'Ichthyosaur paddle', 'Fossil', 'Holzmaden, Germany', 1998, 'Exchange', 'Good',
     'Articulated paddle bones. Old plaster backing is flaking and needs conservation before travel.'),
    ('FOS-2011.019', 'Amber with insect', 'Fossil', 'Baltic coast, Lithuania', 2011, 'Donation', 'Excellent',
     'Gnat in clear amber. Show with a backlight and a magnifier. UV causes yellowing: filtered case only.'),
    ('BOT-1842.501', 'Pressed edelweiss', 'Botany', 'Bernese Alps, Switzerland', 1842, 'L. Agassiz', 'Fragile',
     'Herbarium sheet with the collector annotation in pencil. Do not display longer than three months.'),
    ('BOT-1877.088', 'Coco de mer', 'Botany', 'Praslin, Seychelles', 1877, 'Colonial survey', 'Good',
     'Double coconut, 18 kg. Surface cracks stable. The provenance file needs a review before display.'),
    ('BOT-1920.330', 'Kelp holdfast', 'Botany', 'Monterey Bay, California', 1920, 'G. Smith', 'Fair',
     'Dried and brittle. Salt efflorescence on the stem. A sea life case would put it in context.'),
    ('BOT-1951.012', 'Seed bank jar', 'Botany', 'Kew, England', 1951, 'Seed unit', 'Good',
     'Sealed jar of wheat landraces. Label printed by the seed unit; the jar seal must not be opened.'),
    ('BOT-1994.274', 'Welwitschia leaf', 'Botany', 'Namib Desert, Namibia', 1994, 'H. Kandjii', 'Good',
     'Section of a leaf from a plant thought to be 1,000 years old. Pairs well with the meteorite slice for a Namibia case.'),
    ('ENT-1856.613', 'Birdwing butterfly', 'Insect', 'Aru Islands, Indonesia', 1856, 'A. R. Wallace', 'Fragile',
     'Male, wings spread. Colour is structural, not pigment, so it holds under light, but the body is brittle. '
     'One of the specimens Wallace described in letters.'),
    ('ENT-1899.045', 'Goliath beetle', 'Insect', 'Gabon', 1899, 'Mission collection', 'Good',
     'Pinned dorsal view. Antenna replaced with a period repair. Check for pests before moving it into a shared case.'),
    ('ENT-1930.402', 'Honeybee comb section', 'Insect', 'Devon, England', 1930, 'W. Bee', 'Fair',
     'Wax comb with capped cells. Wax softens above 30 C: keep it away from lighting.'),
    ('ENT-1972.118', 'Monarch butterfly series', 'Insect', 'Michoacan, Mexico', 1972, 'F. Urquhart', 'Good',
     'Twelve tagged individuals from the migration study. The tag records belong in the label copy.'),
    ('ENT-2015.007', 'Leafcutter ant colony cast', 'Insect', 'Corcovado, Costa Rica', 2015, 'Field team', 'Excellent',
     'Aluminium cast of the nest tunnels. Sharp edges: needs a vitrine, not open display.'),
    ('ORN-1848.019', 'Great auk egg', 'Bird', 'Funk Island, Newfoundland', 1848, 'Unknown', 'Fragile',
     'One of about 75 surviving eggs. Hairline crack near the blunt end. Insurance requires a locked case.'),
    ('ORN-1890.220', 'Passenger pigeon', 'Bird', 'Ohio', 1890, 'J. Beecher', 'Fair',
     'Mounted male. Feathers faded on the back from earlier display. Arsenic preservative: label the handling risk.'),
    ('ORN-1925.041', 'Kakapo skin', 'Bird', 'Fiordland, New Zealand', 1925, 'Expedition', 'Good',
     'Study skin. Consult the Ngai Tahu partnership before display. A strong conservation story.'),
    ('ORN-1964.307', 'Hummingbird nest', 'Bird', 'Andes, Ecuador', 1964, 'P. Vega', 'Fragile',
     'Lichen and spider silk nest with two eggs. Must be shown flat, under 3 cm of glass clearance.'),
    ('ORN-2008.150', 'Peregrine falcon', 'Bird', 'Manchester, England', 2008, 'Rescue centre', 'Excellent',
     'Mounted in a stoop. Died of natural causes at a rescue centre. Urban nesting story, good for families.'),
    ('MAL-1866.071', 'Paper nautilus', 'Shell', 'Mediterranean, Sicily', 1866, 'G. Roma', 'Fragile',
     'Egg case of an argonaut, paper thin. Support fully in a cushioned well.'),
    ('MAL-1913.088', 'Giant clam valve', 'Shell', 'Great Barrier Reef, Australia', 1913, 'Survey ship', 'Good',
     'Single valve, 64 kg. CITES paperwork on file. Needs a floor plinth and a lifting plan.'),
    ('MAL-1948.250', 'Conus gloriamaris', 'Shell', 'Philippines', 1948, 'Purchase', 'Excellent',
     'Once the rarest shell in collections. Pattern is crisp. Theft risk: alarmed case.'),
    ('MAL-1981.033', 'Chambered nautilus section', 'Shell', 'Palau', 1981, 'D. Kim', 'Good',
     'Cut in half to show the chambers. Pairs with the ammonite for a spirals theme.'),
)
SPECIMENS = {row[0]: dict(zip(('id', 'name', 'kind', 'place', 'year', 'by', 'condition', 'notes'), row))
             for row in COLLECTION}


def title(specimen):
    """A finder row: every word here can be searched."""
    return f"{specimen['name']}, {specimen['kind']}, {specimen['place']}"


def done(prep, key):
    return sum(step in prep.get(key, ()) for step in STEPS)


@save('CuratorGrid.pkl')
class Curator:
    pick = 'FOS-1861.040'           # the finder's selection, previewed in the middle
    compare = []                    # pinned IDs
    shortlist = ['FOS-1861.040', 'ENT-1856.613', 'ORN-1848.019', 'MIN-2003.009', 'BOT-1994.274']
    prep = {'FOS-1861.040': ['Condition report', 'Photography'], 'ENT-1856.613': ['Condition report']}
    exported = ''


# --- compare ------------------------------------------------------------------
@gui(scroll=True)
def card(input_value: str, pinned=False, listed=False, width=0.0):
    """One specimen's fields and notes. Returns (True, action): 'pin', 'unpin', 'list' or 'unlist'."""
    specimen = SPECIMENS[input_value]
    action = None
    if pinned:
        if draw_button(f'{CLOSE}', name='unpin', width=None)[0]:
            action = 'unpin'
    elif draw_button(f'{PIN} Compare', name='pin', width=None)[0]:
        action = 'pin'
    imgui.same_line()
    if draw_button(f'{CHECK} Shortlisted' if listed else f'{BOX} Shortlist', name='list', width=None)[0]:
        action = 'unlist' if listed else 'list'
    imgui.dummy(0.0, GAP)
    draw_text(specimen['name'], color=HEAD, name='name')
    draw_text(f"{specimen['id']}  {specimen['kind']}" + ('' if pinned else '  preview'), color=DIM, name='id')
    imgui.dummy(0.0, GAP)
    draw_text(f"{specimen['place']}\nCollected {specimen['year']} by {specimen['by']}\n"
              f"Condition: {specimen['condition']}", color=TEXT, name='fields')
    imgui.dummy(0.0, GAP)
    draw_text(specimen['notes'], color=TEXT, name='notes')
    return action is not None, action


@gui
def compare(input_value: list, pick=None, shortlist=(), width=0.0, height=0.0, cache=None):
    """The pinned cards, then the pick when it is not pinned. Edits the pins and `shortlist` in place."""
    shown = input_value + ([pick] if pick in SPECIMENS and pick not in input_value else [])
    if not shown:
        draw_text('Pick a specimen in the finder', color=DIM)
        return False, input_value
    across = (width - GAP * (len(shown) - 1)) / len(shown)
    changed = False
    for at, key in enumerate(shown):
        acted, action = card(key, key=key, pinned=key in input_value, listed=key in shortlist,
                             left=at * (across + GAP), top=0.0, width=across, height=height)
        if not acted:
            continue
        if action == 'pin' and len(input_value) < MAX_COMPARE:
            input_value.append(key)
        elif action == 'unpin':
            input_value.remove(key)
        elif action == 'list':
            shortlist.append(key)
        elif action == 'unlist':
            shortlist.remove(key)
        cache.invalidate(shortlist)
        changed = True
    return changed, input_value


# --- shortlist ----------------------------------------------------------------
@gui(height=None, cursor=mouse_cursor.HAND)
def grid(input_value: dict, keys=(), width=0.0, height=0.0, canvas=None, event=None):
    """`keys` down, STEPS across, ticks from `input_value` ({id: [steps done]}), edited in place.
    Returns (True, key) when a name is pressed, (True, None) after a tick."""
    pitch = imgui.get_text_line_height() + 8.0
    left = width * 0.38                                     # the names' column
    cell = (width - left) / len(STEPS)
    tall = pitch * (len(keys) + 1)
    if canvas.height is None:
        height = min(height, tall)
        imgui.dummy(width, height)
    event.reach(0.0, 0.0, width, tall)
    event.mouse_moved()
    col = int((event.x - left) // cell) if event.x >= left else -1
    row = int(event.y // pitch) - 1
    hover = (row, col) if event.is_hovered() else None
    action = False, None
    if event.left_mouse_down() and row < len(keys):
        if col < 0 <= row:
            action = True, keys[row]
        elif col >= 0:
            step = STEPS[col]
            targets = keys if row < 0 else [keys[row]]
            clear = all(step in input_value.setdefault(key, []) for key in targets)
            for key in targets:
                steps = input_value.setdefault(key, [])
                if clear:
                    steps.remove(step)
                elif step not in steps:
                    steps.append(step)
            action = True, None
    ink = imgui.get_window_draw_list()
    lift = (pitch - imgui.get_text_line_height()) * 0.5
    named = STEPS[col] if hover and 0 <= col < len(STEPS) else 'Done per step'
    ink.add_text(4.0, lift, DIM, named)                    # the step under the pointer, in full
    for at, step in enumerate(STEPS):
        count = sum(step in input_value.get(key, ()) for key in keys)
        x = left + at * cell
        if hover == (-1, at):
            ink.add_rect_filled(x + 1.0, 1.0, x + cell - 1.0, pitch - 1.0, HOVER, 4.0)
        ink.push_clip_rect(x, 0.0, x + cell - 2.0, pitch, True)
        ink.add_text(x + 4.0, lift, HEAD if count == len(keys) and keys else TEXT, f'{count}/{len(keys)}')
        ink.pop_clip_rect()
    for at, key in enumerate(keys):
        y = (at + 1) * pitch
        steps = input_value.get(key, ())
        whole = all(step in steps for step in STEPS)
        if hover and hover[0] == at and hover[1] < 0:
            ink.add_rect_filled(0.0, y + 1.0, left - 4.0, y + pitch - 1.0, HOVER, 4.0)
        ink.push_clip_rect(0.0, y, left - 6.0, y + pitch, True)
        ink.add_text(4.0, y + lift, HEAD if whole else TEXT, SPECIMENS[key]['name'])
        ink.pop_clip_rect()
        for column, step in enumerate(STEPS):
            x = left + column * cell
            face = TICK if step in steps else HOVER if hover == (at, column) else CELL
            ink.add_rect_filled(x + 2.0, y + 2.0, x + cell - 2.0, y + pitch - 2.0, face, 4.0)
    return action


def export(keys, prep):
    lines = ['# Exhibition shortlist', '']
    for at, key in enumerate(keys, 1):
        specimen = SPECIMENS[key]
        steps = ', '.join(f"{'[x]' if step in prep.get(key, ()) else '[ ]'} {step}" for step in STEPS)
        lines += [f"{at}. **{specimen['name']}** ({key}), {specimen['kind']}, {specimen['place']}, "
                  f"{specimen['condition']}", f'   {steps}', f"   {specimen['notes']}", '']
    EXPORT.write_text('\n'.join(lines))
    return f'Wrote {len(keys)} items to {EXPORT.name}'


@gui(scroll=True)
def shortlist(input_value: list, prep=None, exported=''):
    """The shortlist as a grid. Returns (True, (opened, exported)) when a name is pressed, a step
    ticks or the list exports."""
    ready = sum(done(prep, key) == len(STEPS) for key in input_value)
    wrote, _ = draw_button('Export', name='export', width=None)
    imgui.same_line()
    draw_text(f'{len(input_value)} shortlisted, {ready} ready' if input_value else 'Nothing shortlisted yet',
              color=DIM, name='count')
    if exported:
        draw_text(exported, color=DIM, name='exported')
    imgui.dummy(0.0, GAP)
    if wrote:
        exported = export(input_value, prep)
    acted, opened = grid(prep, keys=tuple(input_value), name='grid')
    return wrote or acted, (opened, exported)


@os_window(min_width=900, min_height=480)
def curator_grid(split: list):
    with columns(('find', 'compare', 'shortlist'), sizes=split or None, padding=GAP) as panes:
        with panes.cell('find'):
            _, Curator.pick = draw_finder(Curator.pick, options=SPECIMENS, label=title)
        with panes.cell('compare'):
            compare(Curator.compare, pick=Curator.pick, shortlist=Curator.shortlist)
        with panes.cell('shortlist'):
            changed, (opened, Curator.exported) = shortlist(Curator.shortlist, prep=Curator.prep,
                                                            exported=Curator.exported)
            if changed and opened:
                Curator.pick = opened
        split[:] = panes.sizes()
