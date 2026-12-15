"""A2. Resolve a measured edge back to a writable class member by container identity."""
import ast
import importlib.util
import itertools
import sys
from pathlib import Path

from meltygui.core.runtime.app_save import _tree_edit
from meltygui.core.styling.layout_basis import prepare
from meltygui.core.styling.layout_trace import _Submission
from meltygui.model.source_model import Source


def load(folder, moved=False):
    path = Path(folder) / ('nested.py' if moved else 'direct.py')
    path.parent.mkdir(exist_ok=True, parents=True)
    if not path.exists():
        text = Path(__file__).with_name('look.py').read_text()
        if moved:
            text = text.replace('gap = 8.0', "metrics = {'row': {'space': 8.0}}")
            text = text.replace('Look.gap', "Look.metrics['row']['space']")
        path.write_text(text)
    name = f'a2_{path.stem}_{id(path)}'
    spec = importlib.util.spec_from_file_location(name, path)
    module = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def paths(value, owner, path=(), seen=()):
    if value is owner:
        yield path
    if id(value) in seen or not (isinstance(value, type) or type(value) is dict):
        return
    for name, child in (vars(value) if isinstance(value, type) else value).items():
        if isinstance(name, str) and not name.startswith('_'):
            yield from paths(child, owner, path + (name,), seen + (id(value),))


def gaps(records):
    buttons = [r.values for r in records if r.kind == 'button']
    return tuple(b[1] - a[3] for a, b in itertools.pairwise(buttons))


class Inputs:
    def __init__(self, module):
        self.module = module
        self.look = module.Look
        self.source = Source(self.look)
        self.tree = self.source.tree
        self.head = self.source.file.head
        self.plan = prepare(module.stack)

    def observe(self):
        # The normal measurement compiler, keeping the executed field keys until this return.
        if not self.plan._current():
            self.plan._build()
        run = _Submission({})
        run.external = self.plan.external
        draw = run.bind(self.plan.root, {}, root=True)
        with run.tape:
            draw()
        directions = {}
        for key, (label, _) in run.seeds.items():
            if key[0] != 'field':
                continue
            _, token, member, _item = key
            found = list(paths(self.look, run.owners[token]))
            if len(found) == 1:
                directions[found[0] + (member,)] = gaps(run.tape.forward(**{label: 1}))
        self.boxes = [r.values for r in run.tape.records if r.kind == 'button']
        self.gaps = gaps(run.tape.records)
        self.directions = directions
        if not hasattr(self, 'contributors'):
            self.contributors = [set() for _ in self.gaps]
        for i, entries in enumerate(self.contributors):
            entries.update(path for path, column in directions.items() if column[i])
        return run.tape.records

    def read(self, path):
        node = getattr(self.look, path[0])
        for name in path[1:]:
            node = node[name]
        return node

    def write(self, path, value):
        branch = self.source.tree
        for name in path[:-1]:
            branch = branch[name]
        branch[path[-1]] = value
        self.head = self.source.file.head

    def apply_editor(self):
        # File-backed tree edits already run _tree_edit. Text needs a host for live updates.
        file = self.source.file
        if self.head == file.head:
            return
        self.head = file.head
        try:
            root = ast.parse(file.text)
        except SyntaxError:
            return
        for cls in root.body:
            if not isinstance(cls, ast.ClassDef) or cls.name != self.look.__name__:
                continue
            for assignment in cls.body:
                if not isinstance(assignment, ast.Assign):
                    continue
                name = assignment.targets[0]
                if not isinstance(name, ast.Name) or name.id not in vars(self.look):
                    continue
                try:
                    value = ast.literal_eval(assignment.value)
                except (ValueError, TypeError):
                    continue
                if getattr(self.look, name.id) != value:
                    _tree_edit(file, (cls.name,), name.id, repr(value))
