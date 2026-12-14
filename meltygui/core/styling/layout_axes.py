"""Measured shares of a fixed span, from the original layout calculation."""
from bisect import bisect_right
from dataclasses import dataclass
from itertools import pairwise
from math import isfinite

from meltygui.core.styling.layout_inverse import _CHECKED, _TOL, _contains


def distributed(slopes, amount):
    """Is the change entirely in the widths, with every internal gap invariant?"""
    far = 0.
    for left, right in slopes:
        if (left is None or right is None or not isfinite(left) or not isfinite(right)
                or abs(left-far) > _TOL or (right-left)*amount < -_TOL):
            return False
        far = right
    return abs(far-amount) <= _TOL


def members(records, targets, axis):
    """Assign each face's paint and controls to its original slot."""
    starts = [records[i].values[axis] for i in targets]
    window = records[targets[0]].window
    result = {}
    for j, r in enumerate(records):
        if r.window != window or r.kind not in _CHECKED:
            continue
        n = bisect_right(starts, r.values[axis]+1) - 1
        if n >= 0 and _contains(records[targets[n]].values, r.values):
            if n and _contains(records[targets[n-1]].values, r.values):
                return
            result[j] = n
    if all(i in result for i in targets):
        return result


def siblings(records, index, ancestors, axis):
    """Outermost faces in the same lane of the nearest containing panel."""
    face = records[index]
    box = face.values
    cross = 1-axis
    parent = min(ancestors, key=lambda j: records[j].values[axis+2]-records[j].values[axis], default=None)
    lane = [i for i, r in enumerate(records)
            if r.kind == "fill" and r.window == face.window and i not in ancestors
            and (parent is None or _contains(records[parent].values, r.values))
            and box[cross] < r.values[cross+2] and box[cross+2] > r.values[cross]]
    outer = [i for i in lane if not any(j != i and _contains(records[j].values, records[i].values) for j in lane)]
    ordered = sorted(outer, key=lambda i: records[i].values[axis])
    if index in ordered and all(records[a].values[axis+2] <= records[b].values[axis]+_TOL for a, b in pairwise(ordered)):
        return ordered, parent
    return (), None


@dataclass
class Budget:
    axis: int
    edges: dict
    parameter: str
    value: float
    slope: float
    targets: tuple

    @classmethod
    def find(cls, tape, dimensions, axis, targets, parent):
        """Only an independent span input can prove the residual allocation."""
        if len(targets) < 2 or not dimensions:
            return
        end = axis+2
        records = tape.records
        span = records[targets[-1]].values[end] - records[targets[0]].values[axis]
        for label, value in dimensions.items():
            slope = tape.forward(**{label: 1.})
            rate = slope[targets[-1]].values[end]
            if rate is None or rate <= _TOL:
                continue
            if parent is not None:
                edge = slope[parent].values
                if None in edge or abs(edge[end]-edge[axis]-rate) > _TOL:
                    continue
            elif abs(rate*value-span) > _TOL:
                continue
            if distributed((slope[i].values[axis::2] for i in targets), rate):
                slots = members(records, targets, axis)
                if slots:
                    return cls(axis, slots, label, value, rate, tuple(targets))

    def sources(self, tape, visual):
        """A shared intermediate can allocate the span even when all written
        gaps are literals. Never edit the caller's extent to buy space."""
        for key, uses in visual.uses.items():
            if key[1] not in visual.arguments or len(uses) != 1:
                continue
            weights = {uses[0][1]: 1.}
            response = tape.forward(**weights)
            rate = response[self.targets[-1]].values[self.axis+2]
            if rate and distributed((response[i].values[self.axis::2] for i in self.targets), rate):
                yield key, weights

    def motion(self, tape, offsets, total, *, linear):
        """Re-evaluate the original allocation at the smaller or larger span.
        A minimum can hand the remaining change to a different sibling."""
        axis = self.axis
        change = -total / self.slope
        if linear:
            measured = tape.forward(**{self.parameter: change})
        else:
            measured = tape.at(**{self.parameter: self.value + change}).records
        motion = {}
        for i, slot in self.edges.items():
            original = tape.records[i].values
            current = measured[i].values
            if None in current:
                return
            dx = tuple(current[k] if linear else current[k]-original[k] for k in (axis, axis+2))
            motion[i] = tuple(x+offsets[slot] for x in dx)
        if not linear:
            delta = [(motion[i][0]-offsets[n], motion[i][1]-offsets[n]) for n, i in enumerate(self.targets)]
            if not distributed(delta, -total):
                return
            for i in self.targets:
                b = tape.records[i].values
                if b[axis+2] + motion[i][1] <= b[axis] + motion[i][0]:
                    return
        return motion
