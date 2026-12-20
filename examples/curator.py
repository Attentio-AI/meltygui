"""Curate an exhibition: find specimens, compare their notes, shortlist them and track preparation.

    .venv/bin/python examples/curator.py

Left, search the collection by title or catalogue number and click one to read it. Pin a few to
compare their notes side by side, add the strongest to the shortlist, then move each through
STAGES with its dropdown or Next. Export writes the shortlist to curator-shortlist.csv beside this
file. The pins, the shortlist and the stages are kept in Exhibit.pkl beside this file.

Levers: SPECIMENS (the sample collection), STAGES, CARD (narrowest note card), GAP.
"""
import csv
from pathlib import Path
from typing import NamedTuple

from meltygui import columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_button, draw_dropdown, draw_finder, draw_progress, draw_text

GAP = 8.0
CARD = 200.0                    # a card is never narrower: more pins than fit scroll sideways
PINNED = (.11, .14, .18, 1.)    # behind a pinned card; the picked one that is not pinned has none
STAGES = ('Selected', 'Condition report', 'Conservation', 'Mount', 'Label', 'Installed')
SIZES = (300, 600, 380)         # the panes' first widths, before a divider is dragged
EXPORT = Path(__file__).with_name('curator-shortlist.csv')


class Specimen(NamedTuple):
    title: str
    kind: str
    place: str
    year: int
    notes: str


SPECIMENS = {
    'MIN-0112': Specimen('Azurite on malachite', 'Mineral', 'Bisbee, Arizona', 1911,
                         'Deep blue azurite rosettes on a botryoidal malachite crust. Stable, but the '
                         'rosettes are friable at the edges: handle by the matrix only. Donated by the '
                         'Halvorsen family with mine correspondence.'),
    'MIN-0147': Specimen('Gypsum rose', 'Mineral', 'Tunisian Sahara', 1964,
                         'Desert rose of bladed gypsum with sand inclusions. Sheds grains when moved; '
                         'needs a padded cradle. Low value, high visitor appeal.'),
    'MIN-0203': Specimen('Fluorite cube cluster', 'Mineral', 'Weardale, England', 1898,
                         'Interpenetrant green cubes, daylight fluorescent violet. Light sensitive over '
                         'years; keep under 150 lux. One cube chipped in 1972, repaired.'),
    'MIN-0219': Specimen('Native copper', 'Mineral', 'Keweenaw, Michigan', 1903,
                         'Arborescent copper with calcite. Active tarnish spots on the reverse; '
                         'conservation should check for chloride before display.'),
    'MIN-0331': Specimen('Opalised wood', 'Mineral', 'Lightning Ridge, Australia', 1987,
                         'Section of opalised branch, polished face. Crazing risk if it dries out: '
                         'humidity 45 to 55 percent. On loan request list from the Sydney gallery.'),
    'FOS-0021': Specimen('Ammonite, Dactylioceras', 'Fossil', 'Whitby, Yorkshire', 1856,
                         'Complete coil on a shale slab, ribbing crisp. Pyrite decay on the slab edge; '
                         'isolate from other pyritic material. Original label in Phillips hand.'),
    'FOS-0044': Specimen('Trilobite, Elrathia kingii', 'Fossil', 'Wheeler Shale, Utah', 1932,
                         'Small complete trilobite, ideal for a touch replica. Stable and robust. '
                         'Three duplicates in the teaching collection.'),
    'FOS-0058': Specimen('Ichthyosaur paddle', 'Fossil', 'Lyme Regis, Dorset', 1834,
                         'Articulated forelimb, phalanges in place. Historic shellac coating is yellowing '
                         'and should be reversed before display. Collected near the Anning workings.'),
    'FOS-0090': Specimen('Fern frond, Pecopteris', 'Fossil', 'Mazon Creek, Illinois', 1951,
                         'Frond preserved in an ironstone nodule, both halves present. Stable. Pairs '
                         'well with the coal forest diorama.'),
    'FOS-0117': Specimen('Mammoth molar', 'Fossil', 'North Sea, dredged', 1978,
                         'Heavy lamellar molar, 4.2 kg. Cracks along the lamellae: needs a fitted mount '
                         'before travel. Trawler log included.'),
    'FOS-0132': Specimen('Amber with gnat', 'Fossil', 'Baltic coast', 1921,
                         'Clear amber with a complete gnat. Light and oxygen darken amber: display no '
                         'longer than six months, under 50 lux.'),
    'ENT-0305': Specimen('Morpho butterfly drawer', 'Insect', 'Muzo, Colombia', 1907,
                         'Drawer of twelve Morpho, structural blue. Wings fragile; pest inspection due. '
                         'Light does not fade structural colour, but the labels do.'),
    'ENT-0311': Specimen('Stag beetle pair', 'Insect', 'Kent, England', 1949,
                         'Male and female Lucanus cervus. Male mandible reattached. Good for a '
                         'local wildlife story.'),
    'ENT-0340': Specimen('Honeybee comb with brood', 'Insect', 'Museum roof hive', 2011,
                         'Section of comb with capped brood, frozen and dried. Wax softens above '
                         '25 degrees: not near lights.'),
    'ENT-0362': Specimen('Atlas moth', 'Insect', 'Sabah, Borneo', 1968,
                         'Female Attacus atlas, wingspan 24 cm. Pigment colours light sensitive; '
                         'faded on the left forewing already. Display under 50 lux.'),
    'ORN-0402': Specimen('Great auk egg', 'Bird', 'Funk Island, Newfoundland', 1840,
                         'One of about seventy known eggs. Insurance approval required for any move. '
                         'Not for loan. Display in its own case with a guard rota.'),
    'ORN-0415': Specimen('Kingfisher mount', 'Bird', 'River Test, Hampshire', 1923,
                         'Taxidermy mount on a perch. Feather colour fading on the back; arsenic '
                         'preservative likely, handle with gloves.'),
    'ORN-0433': Specimen('Kiwi skeleton', 'Bird', 'Otago, New Zealand', 1889,
                         'Articulated skeleton, wire armature. Two toes missing. Repatriation '
                         'consultation open: check with the iwi liaison before display.'),
    'ORN-0451': Specimen('Owl pellet set', 'Bird', 'Norfolk, England', 2019,
                         'Five barn owl pellets, one dissected into vole bones. Robust, cheap, '
                         'excellent for a hands on table.'),
    'BOT-0507': Specimen('Darwin herbarium sheet', 'Plant', 'Galapagos', 1835,
                         'Pressed Scalesia leaf with field label. Paper acidic; light limit 50 lux, '
                         'three months maximum. High profile: press office interested.'),
    'BOT-0522': Specimen('Wardian case', 'Plant', 'London', 1851,
                         'Glazed travelling case for live plants. One pane cracked. Large footprint, '
                         'needs a plinth. Strong story about the botanical trade.'),
    'BOT-0538': Specimen('Seed bank jar', 'Plant', 'Kew', 1974,
                         'Sealed jar of 200 seed packets, still viable. Do not open. Stable.'),
    'BOT-0549': Specimen('Lotus seed, germinated', 'Plant', 'Liaoning, China', 1995,
                         'Seed radiocarbon dated to about 1300 years that germinated. Small; '
                         'needs a magnifier in the case.'),
    'BOT-0561': Specimen('Giant kelp holdfast', 'Plant', 'Monterey Bay, California', 1966,
                         'Dried holdfast, brittle. Smell when the case is opened. Conservation '
                         'suggests a sealed case.'),
    'ZOO-0603': Specimen('Coelacanth', 'Fish', 'Comoros', 1954,
                         'Whole fish in ethanol, 1.2 m. Jar seal needs replacing before display; '
                         'fluid level low. Hazardous material transport rules apply.'),
    'ZOO-0618': Specimen('Narwhal tusk', 'Mammal', 'Baffin Island', 1912,
                         'Spiral tusk, 2.1 m. CITES paperwork in file. Wall mount required. '
                         'Strong medieval unicorn story.'),
    'ZOO-0624': Specimen('Thylacine pelt', 'Mammal', 'Tasmania', 1905,
                         'Flat pelt with stripes clear. Fur fading; display under 50 lux. Very '
                         'high visitor interest; consider a replica for long runs.'),
    'ZOO-0640': Specimen('Platypus', 'Mammal', 'New South Wales', 1799,
                         'Early specimen, the type sent to Britain. Bill skin split, stabilised in '
                         '1990. Not for loan.'),
    'ZOO-0655': Specimen('Glass octopus model', 'Invertebrate', 'Blaschka studio, Dresden', 1885,
                         'Blaschka glass model. Extremely fragile; one tentacle detached and kept '
                         'in a vial. Courier required for any move.'),
    'ZOO-0671': Specimen('Giant clam shell', 'Invertebrate', 'Great Barrier Reef', 1931,
                         'Tridacna gigas valve, 96 kg. Floor display only. Robust.'),
}
IDS = tuple(SPECIMENS)


def title(id):
    return SPECIMENS[id].title


@save
class Exhibit:
    picked = None               # the catalogue number open in the finder
    pinned = []                 # cards kept for comparison, in the order pinned
    shortlist = {}              # {catalogue number: stage}


def export(shortlist):
    with EXPORT.open('w', newline='') as file:
        out = csv.writer(file)
        out.writerow(('catalogue', 'title', 'kind', 'place', 'year', 'stage'))
        for id, stage in shortlist.items():
            s = SPECIMENS[id]
            out.writerow((id, s.title, s.kind, s.place, s.year, stage))
    return f'Exported {len(shortlist)} to {EXPORT.name}'


@gui(scroll=True)
def card(input_value: str, pinned=False, listed=False, width=0.0):
    """One specimen's notes, inset by GAP, scrolled. Returns (True, 'pin' or 'list') on a press."""
    return page(input_value, name='page', pinned=pinned, listed=listed,
                left=GAP, top=GAP, width=max(1.0, width - 2 * GAP))


@gui(height=None)
def page(input_value: str, pinned=False, listed=False):
    s = SPECIMENS[input_value]
    with style(font_size=3, weight=600):
        draw_text(s.title, name='title')
    draw_text(f'{input_value}, {s.kind}, {s.place}, {s.year}', name='meta')
    pin, _ = draw_button('Unpin' if pinned else 'Pin', name='pin', width=None)
    imgui.same_line()
    put, _ = draw_button('Off shortlist' if listed else 'Shortlist', name='list', width=None)
    imgui.dummy(0.0, GAP)
    draw_text(s.notes, name='notes')
    imgui.dummy(0.0, GAP)
    action = 'pin' if pin else 'list' if put else None
    return action is not None, action


@gui(scroll=True)
def compare(input_value: list, picked=None, listed: dict = None, width=0.0, height=0.0, cache=None):
    """The pinned cards, then the picked one if it is not pinned, side by side."""
    shown = [id for id in input_value if id in SPECIMENS]
    if picked in SPECIMENS and picked not in shown:
        shown.append(picked)
    if not shown:
        draw_text('Pick a specimen on the left to read its notes.', name='empty')
        return False, input_value
    step = max(CARD, width / len(shown))
    changed = False
    for at, id in enumerate(shown):
        kept = id in input_value
        back = {'tint': PINNED} if kept else {}         # tint=None is refused, so leave it out
        pressed, action = card(id, key=id, pinned=kept, listed=id in listed, **back,
                               left=at * step, top=0.0, width=step - GAP * (at < len(shown) - 1), height=height)
        if pressed and action == 'pin':
            input_value.remove(id) if id in input_value else input_value.append(id)
            changed = True
        elif pressed:
            listed.pop(id) if id in listed else listed.setdefault(id, STAGES[0])
            cache.invalidate(listed)        # the shortlist pane reads it
    return changed, input_value


@gui(height=None)
def entry(input_value: str, specimen=''):
    """One shortlisted item and its preparation stage. Returns (True, None) when removed."""
    draw_text(f'{title(specimen)}  {specimen}', name='title')
    gone, _ = draw_button('Remove', name='remove', width=None)
    imgui.same_line()
    nudge, _ = draw_button('Next', name='next', width=None)
    imgui.same_line()
    at = STAGES.index(input_value) if input_value in STAGES else 0
    draw_progress(at / (len(STAGES) - 1), name='done', width=None)
    imgui.same_line()
    picked, stage = draw_dropdown(input_value, name='stage', choices=STAGES)
    at = STAGES.index(stage) if stage in STAGES else 0
    if nudge and not picked:
        stage = STAGES[min(at + 1, len(STAGES) - 1)]
    imgui.dummy(0.0, GAP)
    if gone:
        return True, None
    return stage != input_value, stage


class Note:
    def __init__(self):
        self.text = ''


@gui(scroll=True, no_save=('note',))
def shortlist(input_value: dict, note: Note, cache=None):
    """The shortlist in the order items were added, with an export."""
    done = sum(stage == STAGES[-1] for stage in input_value.values())
    exported, _ = draw_button('Export', name='export', width=None)
    if exported:
        note.text = export(input_value)
    imgui.same_line()
    draw_text(note.text or f'{len(input_value)} shortlisted, {done} installed', name='count')
    if not input_value:
        draw_text('Shortlist a card to track its preparation.', name='empty')
    changed = False
    for id, stage in list(input_value.items()):
        if id not in SPECIMENS:
            continue
        edited, stage = entry(stage, key=id, specimen=id)
        if edited:
            changed = True
            note.text = ''
            input_value.pop(id) if stage is None else input_value.__setitem__(id, stage)
    if changed:
        cache.invalidate(input_value)       # the cards show whether they are listed
    return changed, input_value


if __name__ == '__main__':
    @os_window(min_width=760, min_height=420)
    def curator(split: list):
        with columns(('find', 'compare', 'shortlist'), sizes=split or SIZES, mins=(220, 260, 340), padding=6) as panes:
            with panes.cell('find'):
                _, Exhibit.picked = draw_finder(Exhibit.picked, name='finder', options=IDS, label=title)
            with panes.cell('compare'):
                _, Exhibit.pinned = compare(Exhibit.pinned, picked=Exhibit.picked, listed=Exhibit.shortlist)
            with panes.cell('shortlist'):
                _, Exhibit.shortlist = shortlist(Exhibit.shortlist)
            split[:] = panes.sizes()
