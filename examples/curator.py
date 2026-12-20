"""Curate an exhibition: find specimens, compare their notes, shortlist them and track preparation.

    .venv/bin/python examples/curator.py

Left, the finder: type words of a name, kind, place or ID, then press a row and use the arrows.
The picked specimen previews in the middle beside the ones pinned there with Compare.
Shortlist adds it to the right pane, where a press on an item opens its preparation steps.
Export writes the shortlist to `curator_shortlist.md` beside this file.
The desk (picks, pins, shortlist, steps, pane sizes) is kept in `Curator.pkl` beside this file.

Levers: `SPECIMENS` is the sample collection, `STEPS` the preparation checklist, `MAX_COMPARE`
how many cards sit side by side, and the colours below.
"""
from pathlib import Path

from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_finder, draw_progress, draw_text

GAP = 8.0
MAX_COMPARE = 4                     # pinned cards; the preview makes one more
HEAD = (1.30, 1.18, 0.96)           # a card's name, brighter than white
TEXT = (0.88, 0.90, 0.93)           # fields and notes
DIM = (0.58, 0.62, 0.68)
CHECK, BOX, CLOSE, PIN = '', '', '', ''
STEPS = ('Condition report', 'Conservation', 'Photography', 'Label copy', 'Mount', 'Install')
EXPORT = Path(__file__).with_name('curator_shortlist.md')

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


@save
class Curator:
    pick = 'FOS-1861.040'           # the finder's selection, previewed in the middle
    compare = []                    # pinned IDs
    shortlist = []                  # IDs in exhibition order
    prep = {}                       # {id: [steps done]}
    focus = None                    # the shortlisted item whose steps are open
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
@gui(height=None)
def item(input_value: list, label='', open=False):
    """A shortlisted item: remove, its name, its share of STEPS done and, when open, the steps.
    Edits the done steps in place. Returns (True, action): 'open', 'remove' or 'step'."""
    action = None
    if draw_button(f'{CLOSE}', name='remove', width=None)[0]:
        action = 'remove'
    imgui.same_line()
    if draw_button(label, name='open')[0]:
        action = 'open'
    share = sum(step in input_value for step in STEPS) / len(STEPS)
    draw_progress(share, name='bar')
    if open:
        for step in STEPS:
            ticked = step in input_value
            if draw_button(f'{CHECK if ticked else BOX} {step}', key=step, width=None)[0]:
                input_value.remove(step) if ticked else input_value.append(step)
                action = 'step'
    imgui.dummy(0.0, GAP)
    return action is not None, action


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
def shortlist(input_value: list, prep=None, focus=None, exported='', cache=None):
    """The shortlist in order. Returns (True, (focus, exported)) when an item opens, leaves or exports."""
    ready = sum(done(prep, key) == len(STEPS) for key in input_value)
    wrote, _ = draw_button('Export', name='export', width=None)
    imgui.same_line()
    draw_text(f'{len(input_value)} shortlisted, {ready} ready' if input_value else 'Nothing shortlisted yet',
              color=DIM, name='count')
    if exported:
        draw_text(exported, color=DIM, name='exported')
    imgui.dummy(0.0, GAP)
    changed = False
    if wrote:
        exported, changed = export(input_value, prep), True
    for key in list(input_value):
        steps = prep.setdefault(key, [])
        label = SPECIMENS[key]['name']
        if done(prep, key) == len(STEPS):
            label = f'{CHECK} {label}'
        acted, action = item(steps, key=key, label=label, open=key == focus)
        if not acted:
            continue
        changed = True
        if action == 'open':
            focus = None if focus == key else key
        elif action == 'remove':
            input_value.remove(key)
            cache.invalidate(input_value)
    return changed, (focus, exported)


@os_window(min_width=900, min_height=480)
def curator(split: list):
    with columns(('find', 'compare', 'shortlist'), sizes=split or None, padding=GAP) as panes:
        with panes.cell('find'):
            _, Curator.pick = draw_finder(Curator.pick, options=SPECIMENS, label=title)
        with panes.cell('compare'):
            compare(Curator.compare, pick=Curator.pick, shortlist=Curator.shortlist)
        with panes.cell('shortlist'):
            changed, value = shortlist(Curator.shortlist, prep=Curator.prep, focus=Curator.focus,
                                       exported=Curator.exported)
            if changed:
                opened = value[0] != Curator.focus and value[0]
                Curator.focus, Curator.exported = value
                if opened:
                    Curator.pick = opened
        split[:] = panes.sizes()

