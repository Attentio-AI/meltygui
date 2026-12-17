"""A curator's bench: find specimens, compare a few candidates' notes, shortlist them for an
exhibition and track each shortlisted item's preparation.

    .venv/bin/python examples/curator.py

Left: search the sample collection (title, taxon, locality or ID); a pick puts the specimen
beside the other candidates. Middle: the candidates side by side, each with Shortlist and Remove.
Right: the shortlist, each item's preparation stage and the exhibition's overall progress.
What the curator keeps (candidates, shortlist, stages, the split) is `Bench`, saved in Bench.pkl
beside this file. The collection is `SPECIMENS`, a module constant: edit it to add records.
"""
from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button, draw_dropdown, draw_finder, draw_progress, draw_text
from meltygui.view.common.value_view import box_row

# Levers: the preparation stages in order (the last one is "ready"), colours, sizes.
STAGES = ('Selected', 'Condition checked', 'Conserved', 'Mounted', 'Labelled', 'Installed')
DIM = (0.62, 0.66, 0.72)
WARN = (1.3, 0.7, 0.25)                 # extended sRGB: a fragile specimen's condition
STAGE_WIDTH = 160.0
MINS = (220.0, 280.0, 260.0)            # find, compare, shortlist

SPECIMENS = {
    'NH-0012': dict(title='Ammonite', taxon='Dactylioceras commune', locality='Whitby, England', year=1898,
                    condition='Good', notes='Pyritised whorls, complete aperture. Classic Jurassic index '
                    'fossil; strong teaching piece. Mounted on a 1920s wooden plinth that is cracking.'),
    'NH-0047': dict(title='Ammonite', taxon='Asteroceras obtusum', locality='Charmouth, England', year=1931,
                    condition='Fragile', notes='Calcite-filled chambers visible on the cut face. Pyrite decay '
                    'spots near the umbilicus: keep below 45% RH. Sister half held as NH-0048.'),
    'NH-0048': dict(title='Ammonite (counterpart)', taxon='Asteroceras obtusum', locality='Charmouth, England',
                    year=1931, condition='Good', notes='Counterpart of NH-0047. Polished face, no decay. '
                    'Displays well as a pair.'),
    'NH-0103': dict(title='Trilobite', taxon='Calymene blumenbachii', locality='Dudley, England', year=1854,
                    condition='Good', notes='Enrolled specimen, the "Dudley Locust". Historic label in the '
                    'collector\'s hand survives and should be shown.'),
    'NH-0110': dict(title='Trilobite', taxon='Phacops rana', locality='Ohio, USA', year=1977, condition='Excellent',
                    notes='Fully prepared, eyes intact with visible lenses. Small (3 cm); needs a magnifier '
                    'or a raised mount.'),
    'NH-0221': dict(title='Fern frond', taxon='Pecopteris sp.', locality='Mazon Creek, USA', year=1962,
                    condition='Good', notes='Carbonised frond in an ironstone nodule, both halves. Light '
                    'sensitive label only, specimen is stable.'),
    'NH-0305': dict(title='Ichthyosaur vertebra', taxon='Ichthyosaurus sp.', locality='Lyme Regis, England',
                    year=1840, condition='Fragile', notes='Single centrum, early collection. Consolidant from '
                    'the 1950s is yellowing; conservation assessment recommended before display.'),
    'NH-0412': dict(title='Shark tooth', taxon='Otodus megalodon', locality='South Carolina, USA', year=1988,
                    condition='Excellent', notes='14 cm, serrations complete. Popular with visitors; handle '
                    'replica available for the touch table.'),
    'NH-0518': dict(title='Amber with insect', taxon='Diptera indet.', locality='Baltic coast', year=1903,
                    condition='Fragile', notes='Gnat inclusion, crazing on one face. UV exposure must stay low; '
                    'show under filtered light only.'),
    'NH-0620': dict(title='Mammoth molar', taxon='Mammuthus primigenius', locality='North Sea, dredged', year=1996,
                    condition='Good', notes='Heavy (4.2 kg). Enamel plates clear in side view. Requires a '
                    'load-rated shelf.'),
    'MN-0031': dict(title='Quartz cluster', taxon='Quartz', locality='Minas Gerais, Brazil', year=1972,
                    condition='Excellent', notes='Water-clear points to 12 cm. Backlighting shows phantoms.'),
    'MN-0078': dict(title='Malachite', taxon='Malachite', locality='Katanga, DR Congo', year=1958, condition='Good',
                    notes='Banded slab, polished. Pairs with the azurite nodule MN-0079 for a copper case.'),
    'MN-0079': dict(title='Azurite nodule', taxon='Azurite', locality='Bisbee, USA', year=1911, condition='Good',
                    notes='Deep blue rosette. Slight malachite alteration on the base.'),
    'MN-0140': dict(title='Meteorite slice', taxon='Pallasite', locality='Imilac, Chile', year=2004,
                    condition='Fragile', notes='Olivine in iron-nickel. Rusting at the edge: keep dry, check '
                    'monthly. Strong centrepiece candidate.'),
    'ZO-0204': dict(title='Butterfly drawer', taxon='Morpho spp.', locality='Amazonas, Brazil', year=1925,
                    condition='Fragile', notes='Twelve pinned specimens, iridescence intact. Pest check needed '
                    'before any move; light limit 50 lux.'),
    'ZO-0330': dict(title='Bird skull', taxon='Bubo bubo', locality='Bavaria, Germany', year=1934, condition='Good',
                    notes='Eagle owl, sclerotic rings preserved. Comparative anatomy series with ZO-0331.'),
}
LABEL = lambda record: f"{record['title']}  {record['taxon']}  {record['locality']}"   # what the finder searches


@save
class Bench:
    """The curator's work, kept in Bench.pkl. `compare` is IDs in order, `shortlist` {id: stage}."""
    picked = None
    compare = []
    shortlist = {}
    split = []


def tally(shortlist):
    """The exhibition's share prepared: the mean of each item's stage, 0 when empty."""
    if not shortlist:
        return 0.0
    last = len(STAGES) - 1
    return sum(STAGES.index(stage) / last for stage in shortlist.values()) / len(shortlist)


@gui(height=None)
def actions(input_value: str = ''):
    """A candidate's buttons: returns (True, 'list') or (True, 'drop') in the run one is pressed."""
    listed, _ = draw_button('Shortlist', name='list', width=None)
    imgui.same_line()
    dropped, _ = draw_button('Remove', name='drop', width=None)
    action = 'list' if listed else 'drop' if dropped else input_value
    return action != input_value, action


@gui(height=None)
def card(input_value: dict, width=0.0):
    """One candidate's record and notes, wrapped at the column's width."""
    draw_text(input_value['title'], name='title')
    draw_text(input_value['taxon'], name='taxon', color=DIM)
    draw_text(f"{input_value['locality']}, {input_value['year']}", name='where', color=DIM)
    fragile = input_value['condition'] == 'Fragile'
    draw_text(f"Condition: {input_value['condition']}", name='condition', color=WARN if fragile else None)
    draw_text(input_value['notes'], name='notes')


@gui(height=None)
def prep(input_value: str, title='', width=0.0):
    """One shortlisted item: its title, then its stage and a bar of how far it is."""
    draw_text(title, name='title')
    moved, stage = draw_dropdown(input_value, name='stage', choices=STAGES, width=STAGE_WIDTH)
    imgui.same_line()
    draw_progress(STAGES.index(stage) / (len(STAGES) - 1), name='bar')
    return moved, stage


@gui(scroll=True)
def shortlist(input_value: dict, width=0.0, height=0.0):
    """The exhibition list: overall progress, then one `prep` per item, each with a Drop button."""
    ready = sum(stage == STAGES[-1] for stage in input_value.values())
    draw_text(f'{len(input_value)} items, {ready} installed', name='count', width=None)
    imgui.same_line()
    draw_progress(tally(input_value), name='total')
    changed = False
    for id in list(input_value):
        dropped, _ = draw_button('Drop', key=('drop', id), width=None)
        imgui.same_line()
        moved, input_value[id] = prep(input_value[id], key=id, title=f"{id}  {SPECIMENS[id]['title']}")
        if dropped:
            del input_value[id]
        changed |= dropped or moved
    return changed, input_value


def curator(width=None, height=None, cache=None):
    with columns(('find', 'compare', 'shortlist'), sizes=Bench.split or None, mins=MINS) as panes:
        with panes.cell('find'):
            picked, Bench.picked = draw_finder(Bench.picked, options=SPECIMENS, label=LABEL, name='finder')
            if picked and Bench.picked in SPECIMENS and Bench.picked not in Bench.compare:
                Bench.compare.append(Bench.picked)      # a pick is a candidate: compare it beside the others
        with panes.cell('compare'):
            ids = tuple(id for id in Bench.compare if id in SPECIMENS)
            if not ids:
                draw_text('Pick specimens to compare them', name='empty', color=DIM)
            with columns(ids or ('none',), key='cards', mins=140.0) as cards:
                for id in ids:
                    with cards.cell(id), rows(('tools', 'card'), key=('stack', id), fixed=(box_row(), None),
                                              padding=0) as stack:
                        with stack.cell('tools'):
                            acted, action = actions('', key=id)
                        with stack.cell('card'):
                            card(SPECIMENS[id], key=id)
                        if action == 'list':
                            Bench.shortlist.setdefault(id, STAGES[0])
                            cache.invalidate(Bench.shortlist)
                        if action == 'drop':
                            Bench.compare.remove(id)
        with panes.cell('shortlist'):
            shortlist(Bench.shortlist, name='shortlist')
        Bench.split[:] = panes.sizes()


if __name__ == '__main__':
    # The decoration boots the app and opens the window: here, so importing this file draws nothing.
    os_window(curator, min_width=800, min_height=360)
