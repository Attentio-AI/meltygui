"""Views of one layout recording. Keep the recorder's elements and edge addresses.

An element is a record index in this submission. The record carries the original
bounds, window, scope and optional native paint identity. Native groups describe
ownership. Only a measured response relates an edge to an input, and only a
replay verifies a finite change. Build joins and projections on demand.
"""
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
from math import isfinite

from meltygui import imgui
from meltygui.core.styling.layout_trace import _Delta

# Order follows visual::Kind. Outlines track a face but have no leaf.
PAINT = ("text", "image", "fill", "line", "graphic")
ITEMS = ("invisible", "button", "child")
CHECKED = (*PAINT, *ITEMS, "outline")
TOL = 1e-3


def contains(a, b):
    """The native hierarchy allows one pixel of rounding."""
    return a[0] <= b[0]+1 and a[1] <= b[1]+1 and a[2] >= b[2]-1 and a[3] >= b[3]-1


def containment(parent, child, placed_parent, placed_child):
    """Only an originally contained interval can establish an outward crossing."""
    if any(v is None or not isfinite(v) for pair in (parent, child, placed_parent, placed_child) for v in pair):
        return None
    if child[0] < parent[0]-TOL or child[1] > parent[1]+TOL:
        return None
    return placed_parent[0]-TOL <= placed_child[0] and placed_child[1] <= placed_parent[1]+TOL


@dataclass(slots=True)
class Face:
    index: int
    bounds: tuple
    members: set
    parents: set
    paint: list

    def allocation(self, records, hits, axis):
        """Paint can extend past the submitted hit. A separate dummy can
        reserve the rest. Neither observation establishes a clip rectangle."""
        box, cross, end = self.bounds, 1-axis, axis+2
        bounds = [i for i in hits if records[i].kind == "invisible"
                  and abs(records[i].values[axis] - box[axis]) <= TOL
                  and records[i].values[cross] <= box[cross] + 1
                  and records[i].values[cross+2] >= box[cross+2] - 1]
        if len(bounds) != 1 or records[bounds[0]].values[end] >= box[end]:
            return box[end], None
        limit = records[bounds[0]].values[end]
        window = records[self.index].window
        separate = any(d.kind == "dummy" and d.window == window
                       and abs(d.values[axis] - limit) < TOL for d in records)
        return limit, None if separate else bounds[0]


class Elements:
    def __init__(self, records):
        self.records = records

    @cached_property
    def leaves(self):
        # The margin resolver returns these IDs as indices into the tape.
        return tuple((i, PAINT.index(r.kind), *r.values)
                     for i, r in enumerate(self.records) if r.kind in PAINT)

    def groups(self, *, linked=True, window=None):
        """Join native membership by position. Leaf IDs are local to a window."""
        batches = defaultdict(list)
        for leaf in self.leaves:
            r = self.records[leaf[0]]
            if (window is None or r.window == window) and (not linked or r.leaf is not None):
                batches[r.window].append(leaf)
        for batch in batches.values():
            leaves = [(self.records[i].leaf, *rest) for i, *rest in batch] if linked else batch
            _, members = imgui.core._visual_groups(leaves)
            for group in members:
                yield {batch[j][0] for j in group}

    def face(self, target):
        records = self.records
        row = records[target]
        if row.kind not in PAINT:
            return
        linked = row.leaf is not None
        paint = [i for i, *_ in self.leaves if records[i].window == row.window
                 and (not linked or records[i].leaf is not None)]
        groups = self.groups(linked=linked, window=row.window)
        path = sorted((g for g in groups if target in g), key=len)
        face = target
        group = {face}
        if path and not any(records[i].kind == "fill" for i in path[0]):
            group = path[0]
        else:
            for g in path:
                fills = [i for i in g if records[i].kind == "fill" and
                         all(contains(records[i].values, records[j].values) for j in g)]
                if fills and (records[target].kind != "fill" or target in fills):
                    face, group = fills[0], g
                    break
        ancestors = {i for g in path if group < g for i in g - group if records[i].kind == "fill"
                     and contains(records[i].values, records[face].values)}
        bounds = records[face].values
        if records[face].kind != "fill":
            bounds = tuple((min if k < 2 else max)(records[i].values[k] for i in group) for k in range(4))
        return Face(face, bounds, group, ancestors, paint)


@dataclass(slots=True, eq=False)
class Direction:
    """A signed tape query and the matching edits at (site, owner) pairs."""
    source: object
    weights: dict
    offsets: dict
    entry: int | None = None

    @property
    def shared(self):
        return self.entry is None and not isinstance(self.source, _Delta)

    @property
    def contribution(self):
        return isinstance(self.source, _Delta) and self.source.contribution

    @classmethod
    def weighted(cls, source, active, amounts, site=None):
        weights, offsets = {}, {}
        for (token, uses), amount in zip(active, amounts, strict=True):
            if amount:
                for at, label in uses:
                    if site is None or site == at:
                        weights[label] = offsets[at, token] = amount
        return cls(source, weights, offsets)


class Measurements:
    """Join paint to reproducible measurement sites by object identity."""

    def __init__(self, records, visual):
        self.owners = {}
        for kind, tokens in visual.paint.items():
            leaves = [i for i, r in enumerate(records) if r.kind == kind]
            if len(leaves) == len(tokens):
                self.owners.update(zip(leaves, tokens, strict=True))
        # A repeated site on the same object cannot be addressed individually.
        self.uses = {key: uses for key, uses in visual.uses.items()
                     if len(uses) == 1 or len({site for site, _ in uses}) == len(uses)}
        self.arguments = visual.arguments

    def local(self, group=()):
        """A helper can paint only a label. Retain the caller's own field reads."""
        local = {token for i in group for token in self.owners.get(i, ())}
        seen = set()
        for (source, token), uses in self.uses.items():
            if local and token not in local and not (isinstance(source, int) and token in self.arguments):
                continue
            labels = tuple(label for _, label in uses)
            if labels not in seen:
                seen.add(labels)
                yield (source, token), Direction.weighted(source, [(token, uses)], [1.])

    @cached_property
    def by_owner(self):
        result = defaultdict(dict)
        for (source, token), uses in self.uses.items():
            result[token][source] = uses
        return result

    def repeated(self, targets):
        """Match the same source across distinct owners, in visual order."""
        if not targets:
            return
        rows = []
        for index in targets:
            row = {}
            for token in self.owners.get(index, ()):
                for source, uses in self.by_owner.get(token, {}).items():
                    if source not in row or len(uses) > len(row[source][1]):
                        row[source] = token, uses
            if not row:
                return
            # Field node IDs are local to each object. Match their sites.
            rows.append({tuple(site for site, _ in uses) if isinstance(source, int) else source:
                         (source, token, uses) for source, (token, uses) in row.items()})
        for key, (source, _, _) in rows[0].items():
            if all(key in row for row in rows):
                active = [row[key][1:] for row in rows]
                if len({token for token, _ in active}) == len(active):
                    yield source, active


class Rates:
    """Sparse directional evidence at the recording. Only queried omissions are zero."""

    def __init__(self, tape, measures, directions):
        self.measures = measures
        self.directions = directions
        self.curves = tape.sweep([{}], measures, directions)

    def __getitem__(self, key):
        measure, direction = key
        if measure not in self.measures or direction not in self.directions:
            return None
        value = self.curves.get(key, (0.,))[0]
        return value if value is not None and isfinite(value) else None
