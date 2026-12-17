"""A curator's desk: find specimens, compare the notes of a few, shortlist them for an exhibition
and track each one's preparation.

    .venv/bin/python examples/curator.py

Three panes, one divider between each (`columns`):
- Find: `draw_finder` over the sample collection below. Compare adds the chosen one to the
  comparison, Shortlist adds it to the exhibition.
- Compare: the candidates side by side, their fields and notes, one column each.
- Shortlist: each item's preparation stage (`draw_enum`), and the share of the exhibition ready.

The collection is the module constant `SPECIMENS`; what the curator decides is `Desk`, a `@save`
class kept in Desk.pkl beside this file. Levers: `STAGES` names the preparation steps, `FIELDS`
the facts a comparison lines up, `MOST` how many candidates are compared at once.
"""
from enum import StrEnum

from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_enum, draw_finder, draw_progress, draw_text


class Stage(StrEnum):
    """The preparation steps of a shortlisted specimen, in order: the last one is ready to hang."""
    REQUESTED = 'Requested'
    CHECKED = 'Condition checked'
    CONSERVED = 'Conserved'
    MOUNTED = 'Mounted'
    LABELLED = 'Labelled'
    READY = 'Ready'


STAGES = tuple(Stage)
FIELDS = ('taxon', 'locality', 'collected', 'drawer', 'condition')
MOST = 3                            # candidates compared side by side; a fourth drops the oldest
DIM = (0.62, 0.66, 0.72)

SPECIMENS = {
    'NH-0412': {'name': 'Ammonite, polished section', 'taxon': 'Dactylioceras commune',
                'locality': 'Whitby, Yorkshire', 'collected': 1887, 'drawer': 'F-12', 'condition': 'Good',
                'notes': 'Sectioned and polished in 1902. Chambers infilled with calcite; one hairline crack '
                         'across the outer whorl, stable. Popular with school groups.'},
    'NH-0413': {'name': 'Ammonite, whole', 'taxon': 'Dactylioceras commune',
                'locality': 'Whitby, Yorkshire', 'collected': 1887, 'drawer': 'F-12', 'condition': 'Fair',
                'notes': 'Companion to NH-0412 from the same block. Pyrite decay spots on the venter, '
                         'treated 1998. Keep below 50% RH.'},
    'NH-0520': {'name': 'Trilobite', 'taxon': 'Calymene blumenbachii',
                'locality': 'Dudley, West Midlands', 'collected': 1841, 'drawer': 'F-03', 'condition': 'Excellent',
                'notes': 'Enrolled specimen, complete. Old label in copperplate. Exhibited 1951 and 1999.'},
    'NH-0611': {'name': 'Fern frond in shale', 'taxon': 'Alethopteris serlii',
                'locality': 'Radstock, Somerset', 'collected': 1903, 'drawer': 'P-07', 'condition': 'Good',
                'notes': 'Part and counterpart. Shale flakes at the lower edge; consolidated 2011.'},
    'NH-0702': {'name': 'Ichthyosaur paddle', 'taxon': 'Ichthyosaurus communis',
                'locality': 'Lyme Regis, Dorset', 'collected': 1830, 'drawer': 'V-01', 'condition': 'Fragile',
                'notes': 'Plaster backing from the 19th century is failing. Needs a new cradle before travel. '
                         'Strong story for an early collectors theme.'},
    'NH-0703': {'name': 'Ichthyosaur vertebrae', 'taxon': 'Ichthyosaurus communis',
                'locality': 'Lyme Regis, Dorset', 'collected': 1832, 'drawer': 'V-01', 'condition': 'Good',
                'notes': 'Five articulated centra. Pairs well with NH-0702. Light surface dust.'},
    'NH-0810': {'name': 'Mammoth molar', 'taxon': 'Mammuthus primigenius',
                'locality': 'Ilford, Essex', 'collected': 1864, 'drawer': 'Q-02', 'condition': 'Good',
                'notes': 'Heavy, 3.4 kg. Root fragments loose in the box. Enamel plates clear for counting.'},
    'NH-0811': {'name': 'Woolly rhino horn', 'taxon': 'Coelodonta antiquitatis',
                'locality': 'Ilford, Essex', 'collected': 1864, 'drawer': 'Q-02', 'condition': 'Fair',
                'notes': 'Keratin delaminating at the base. Loan request from another museum pending.'},
    'MN-0101': {'name': 'Amethyst geode', 'taxon': 'Quartz var. amethyst',
                'locality': 'Artigas, Uruguay', 'collected': 1978, 'drawer': 'M-04', 'condition': 'Excellent',
                'notes': 'Large half geode, 22 kg. Needs a two person lift and a plinth with a lip.'},
    'MN-0144': {'name': 'Native copper', 'taxon': 'Copper',
                'locality': 'Keweenaw, Michigan', 'collected': 1912, 'drawer': 'M-09', 'condition': 'Good',
                'notes': 'Dendritic growth, some green patina. Do not clean: patina is part of the story.'},
    'MN-0150': {'name': 'Fluorite cubes', 'taxon': 'Fluorite',
                'locality': 'Weardale, Durham', 'collected': 1955, 'drawer': 'M-09', 'condition': 'Excellent',
                'notes': 'Strong blue fluorescence under UV. Would suit a UV case.'},
    'EN-0033': {'name': 'Morpho butterfly', 'taxon': 'Morpho menelaus',
                'locality': 'Pará, Brazil', 'collected': 1921, 'drawer': 'E-15', 'condition': 'Fair',
                'notes': 'Light sensitive: limit to 50 lux, 3 months. One antenna missing.'},
    'EN-0090': {'name': 'Stag beetle', 'taxon': 'Lucanus cervus',
                'locality': 'Epping Forest, Essex', 'collected': 1899, 'drawer': 'E-02', 'condition': 'Good',
                'notes': 'Male, mandibles intact. Pin corroded; re-pin before mounting.'},
    'BO-0007': {'name': 'Pressed orchid', 'taxon': 'Ophrys apifera',
                'locality': 'Box Hill, Surrey', 'collected': 1876, 'drawer': 'H-21', 'condition': 'Fragile',
                'notes': 'Herbarium sheet with collector annotations. Paper acidic; display only in facsimile '
                         'or for a short run.'},
    'ZO-0218': {'name': 'Great auk egg', 'taxon': 'Pinguinus impennis',
                'locality': 'Funk Island, Newfoundland', 'collected': 1840, 'drawer': 'Z-01', 'condition': 'Good',
                'notes': 'Extinct species. Insurance valuation required before any move. Highlight piece.'},
    'ZO-0301': {'name': 'Coelacanth scale', 'taxon': 'Latimeria chalumnae',
                'locality': 'Comoros', 'collected': 1954, 'drawer': 'Z-05', 'condition': 'Excellent',
                'notes': 'Single scale in a glass vial. Small; needs a magnifier in the case.'},
}


def title(record):
    """A specimen as the finder lists it."""
    return f"{record['name']}  {record['taxon']}"


@save
class Desk:
    """What the curator decided, kept between runs: the chosen specimen, the candidates compared
    (a tuple, replaced on change), the shortlist {id: stage name} in order, the panes' widths."""
    picked = None
    compare = ()
    shortlist = {}
    split = []


def compared(candidates, specimen):
    """`candidates` with `specimen` added at the end, the oldest dropped past MOST."""
    if specimen is None or specimen in candidates:
        return candidates
    return (*candidates, specimen)[-MOST:]


def ready(shortlist):
    """The share of the shortlist at the last stage, 0 for an empty one."""
    return sum(stage == Stage.READY for stage in shortlist.values()) / len(shortlist) if shortlist else 0.0


# --- the panes -----------------------------------------------------------------
def listed(desk, specimen):
    """Put `specimen` on the shortlist at the first stage, once; a new dict, so its views run."""
    if specimen is not None and specimen not in desk.shortlist:
        desk.shortlist = {**desk.shortlist, specimen: str(Stage.REQUESTED)}


@gui
def find(input_value: type):
    """The finder over the collection, with Compare and Shortlist for the chosen specimen.
    Edits the `Desk` it is given and returns (True, it) in the run anything changed."""
    add, _ = draw_button('Compare', name='compare', width=None)
    imgui.same_line()
    pick, _ = draw_button('Shortlist', name='shortlist', width=None)
    chose, input_value.picked = draw_finder(input_value.picked, name='finder', options=SPECIMENS, label=title)
    if add:
        input_value.compare = compared(input_value.compare, input_value.picked)
    if pick:
        listed(input_value, input_value.picked)
    return chose or add or pick, input_value


@gui
def candidate(input_value: type, specimen=''):
    """One compared specimen of the `Desk` given: its facts, its notes, and buttons to shortlist
    or drop it. Returns (True, the desk) in the run one is pressed."""
    record = SPECIMENS[specimen]
    draw_text(record['name'], name='name')
    draw_text(specimen, name='id', color=DIM)
    for field in FIELDS:
        draw_text(f'{field.capitalize()}: {record[field]}', key=field)
    draw_text(record['notes'], name='notes', color=DIM)
    shortlisted = False
    if specimen not in input_value.shortlist:
        shortlisted, _ = draw_button('Shortlist', name='shortlist', width=None)
        imgui.same_line()
    dropped, _ = draw_button('Drop', name='drop', width=None)
    if shortlisted:
        listed(input_value, specimen)
    if dropped:
        input_value.compare = tuple(other for other in input_value.compare if other != specimen)
    return shortlisted or dropped, input_value


@gui(scroll=True)
def shortlist(input_value: dict):
    """The exhibition's items in order, each with its stage; Remove takes one off. Edits the dict
    it is given in place and returns (True, it) in the run something changed."""
    draw_text(f'{ready(input_value):.0%} of {len(input_value)} ready' if input_value else
              'Nothing shortlisted yet', name='summary', color=DIM)
    draw_progress(ready(input_value), name='ready')
    changed, removed = False, None
    for specimen, stage in input_value.items():
        draw_text(f"{SPECIMENS[specimen]['name']}  ({specimen})", key=('name', specimen))
        gone, _ = draw_button('Remove', key=('remove', specimen), width=None)
        imgui.same_line()
        moved, stage = draw_enum(Stage(stage), key=('stage', specimen))
        if moved:
            input_value[specimen] = str(stage)
            changed = True
        if gone:
            removed = specimen
    if removed is not None:
        del input_value[removed]
        changed = True
    return changed, input_value


def curator(width=None, height=None):
    """The root: three panes side by side. It only composes; the model is `Desk`."""
    with columns(('find', 'compare', 'shortlist'), sizes=Desk.split or None, mins=240, padding=8) as panes:
        with panes.cell('find'):
            find(Desk, name='find')
        with panes.cell('compare'):
            if not Desk.compare:
                draw_text('Pick a specimen and press Compare', name='empty', color=DIM)
            else:
                with columns(Desk.compare, key='candidates', padding=6) as sides:
                    for specimen in Desk.compare:
                        with sides.cell(specimen):
                            candidate(Desk, key=specimen, specimen=specimen)
        with panes.cell('shortlist'):
            shortlist(Desk.shortlist, name='shortlist')
        Desk.split[:] = panes.sizes()


if __name__ == '__main__':
    # Decorated here: an @os_window opens when the main module's top level ends, so an import
    # (a test) declares the views and opens nothing.
    os_window(min_width=900, min_height=480)(curator)
