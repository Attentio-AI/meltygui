"""Rows that a margin pulls into overlap inside an ImGui child window: the row painted on top takes
the hover and the press, the scroll extent follows the advance, and all of it reverses.

The painter is examples/overlap_rows.py as it stands, run as an ordinary @gui and as a gui_module
guest. Painted fills are read from the vertices, independently of what the buttons report.
Levers: STEPS (the gestures), VIEW (the child's height in the painter)."""
import importlib.util
from pathlib import Path

import pytest

from meltygui import gui, gui_module, style

PAINTER = Path(__file__).parents[1] / 'examples' / 'overlap_rows.py'
VIEW = 184
ALL = tuple(range(10))


def painter():
    spec = importlib.util.spec_from_file_location('overlap_rows', PAINTER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lane(view, model, gap, **kwargs):
    with style(margin=[0, (0, 0, 0, gap)]):
        return view(model, width=240, height=VIEW, **kwargs)


class Trial:
    """One hidden host around the painter: `sample` moves, presses and releases, then reads the frame."""

    def __init__(self, hosted):
        from editor_host import Host
        cards = painter()
        self.faces = cards.FACES
        self.view = gui_module(str(PAINTER), background=False, live=False) if hosted else gui(cards.paint)
        self.rows, self.seen, self.order = [], [], ALL

        def observe(index, y, hot, clicked):
            if index is None:
                self.seen.append({'items': self.rows.copy(), 'advance': y, 'maximum': hot, 'scroll': clicked})
                self.rows.clear()
            else:
                self.rows.append((index, y, hot, clicked))

        self.host = Host(lambda model, gap: lane(self.view, model, gap, observe=observe, left=0, top=0),
                         model=(self.order, None, 48, 48), gap=0)
        cache = self.host.cache
        self.node, = [key for key, (_, _, fn) in cache.records.items() if fn is self.view.__gui_definition__[0]]

    def frame(self, **kwargs):
        before = self.host.cache.executor.runs
        self.host.frame(**kwargs)
        return self.host.cache.executor.runs - before

    def painted(self, x=75):
        """(row, top, bottom) of each face painted across `x`, in paint order."""
        from test_layout_styles import fills
        capture = self.host.cache.captures[self.node]
        return [(i, top, bottom) for i in self.order for left, top, right, bottom in fills(capture, self.faces[i])
                if left <= x < right]

    def owner(self, y):
        on = [i for i, top, bottom in self.painted() if top <= y < bottom]
        return on[-1] if on else None

    def hovered(self):
        return [i for i, _, hot, _ in self.seen[-1]['items'] if hot]

    def sample(self, gap, y=91, shared=48, wheel=0.0):
        """Move to (75, y) under `gap`, press and release: (owner painted there, hovered, pressed, the frame)."""
        runs = [self.frame(model=(self.order, None, shared, 48), gap=gap, position=(75, y))]
        if wheel:
            runs.append(self.frame(wheel=wheel))
        runs += [self.frame(), self.frame(down=True), self.frame(down=False)]
        result, shot = self.host.result, self.seen[-1]
        pressed = [i for i, _, _, click in shot['items'] if click]
        hovered = self.hovered()
        owner = self.owner(y)
        assert bool(pressed) == bool(result[0])
        runs.append(self.frame(model=result[1]))
        idle = [self.frame() for _ in range(8)]
        assert not any(idle), f'bodies ran with no input: {idle}'
        assert max(runs) <= 1, f'a body ran twice in one frame: {runs}'
        return owner, hovered, pressed, shot


# (what it is, gap, y, row height, wheel, what happens to the order first)
STEPS = (
    ('base', 0, 91, 48, 0, None), ('expand', 8, 91, 48, 0, None),
    *(('overlap', -4, y, 48, 0, None) for y in (87, 88, 89, 90, 92, 91)),
    ('removed', -4, 91, 48, 0, 'remove'), ('reverse', -4, 91, 48, 0, 'reverse'),
    ('source boundary', -4, 46, 48, 0, None), ('safe', -4, 106, 48, 0, None),
    ('taller', -4, 106, 58, 0, None), ('undo', -4, 106, 48, 0, None),
    ('open', 8, 91, 48, 0, None), ('return', -4, 91, 48, 0, None),
    ('bottom', -4, 165, 48, -20.0, None), ('back', -4, 91, 48, 20.0, None),
    ('empty', -4, 91, 48, 0, 'empty'), ('reset', 0, 91, 48, 0, 'reset'),
    ('edge', -4, 43, 48, 0, None), ('boundary', -4, 44, 48, 0, None),
    ('shared to proof', -4, 138, 48, -20.0, None), ('proof at bottom', -4, 143, 48, 0, None),
    ('top', -4, 91, 48, 20.0, None),
)


@pytest.mark.parametrize('hosted', (False, True), ids=('ordinary', 'hosted'))
def test_front_row_takes_input_through_overlap(hosted):
    trial = Trial(hosted)
    wrong, picked = [], []
    try:
        for name, gap, y, shared, wheel, edit in STEPS:
            if edit == 'remove':
                trial.order = tuple(i for i in trial.order if i not in picked)
            elif edit == 'reverse':
                trial.order = trial.order[::-1]
            elif edit:
                trial.order = () if edit == 'empty' else ALL
            owner, hovered, pressed, shot = trial.sample(gap, y, shared, wheel)
            picked = pressed
            want = [] if owner is None else [owner]
            if hovered != want or pressed != want:
                wrong.append(f'{name} gap {gap} y {y}: painted {want}, hovered {hovered}, pressed {pressed}')
            if shot['maximum'] != max(0, shot['advance'] - VIEW):
                wrong.append(f'{name} gap {gap}: scrolls {shot["maximum"]} for an advance of {shot["advance"]}')
    finally:
        trial.host.close()
    assert not wrong, '\n'.join(wrong)


@pytest.mark.parametrize('hosted', (False, True), ids=('ordinary', 'hosted'))
def test_hover_follows_rows_that_move_under_a_still_pointer(hosted):
    """The order reverses and the gap closes with the pointer at rest: the hover shown once the
    frames settle is the row painted there, with one body run in any frame and none when idle."""
    trial = Trial(hosted)
    try:
        for gap, order in ((-4, ALL), (-4, ALL[::-1]), (8, ALL[::-1]), (-12, ALL), (0, ALL)):
            trial.order = order
            runs = [trial.frame(model=(order, None, 48, 48), gap=gap, position=(75, 90))]
            runs += [trial.frame() for _ in range(4)]
            owner = trial.owner(90)
            assert trial.hovered() == [owner], f'gap {gap} order {order[:3]}: painted {owner}, hovered {trial.hovered()}'
            assert max(runs) <= 1 and not any(runs[-2:]), runs
    finally:
        trial.host.close()
