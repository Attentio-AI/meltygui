"""Shared axis constraints for a selection, a repeated flow and a hosted partition."""
from bisect import bisect_right
from dataclasses import dataclass
from itertools import pairwise
from math import isfinite

import numpy as np

from meltygui.core.styling.layout_relations import (
    CHECKED,
    TOL,
    Direction,
    Rates,
    containment,
    contains,
)


def _ordered(records, indices, axis):
    ordered = sorted(indices, key=lambda i: records[i].values[axis])
    if all(records[a].values[axis+2] <= records[b].values[axis]+TOL for a, b in pairwise(ordered)):
        return tuple(ordered)
    return ()


def _sequence(peers, records):
    for axis in (1, 0):
        end = axis + 2
        if not any(sides[axis] or sides[end] for sides in peers.values()):
            continue
        targets = _ordered(records, peers, axis)
        if not targets:
            continue
        if max(records[i].values[1-axis] for i in targets) >= min(records[i].values[3-axis] for i in targets):
            continue
        return axis, targets, tuple((peers[i][axis], peers[i][end]) for i in targets)


def families(groups, records):
    """Native parent indices are distinct from the leaf borrowed by an implied group."""
    by_parent = {}
    for i, (_, parent, _) in enumerate(groups):
        by_parent.setdefault(parent, []).append(i)
    leaves = [i for i in range(len(groups)) if i not in by_parent]

    def sequence(indices):
        peers = {groups[i][0]: groups[i][2] for i in indices}
        if len(peers) == len(indices):
            return _sequence(peers, records)

    single = sequence(leaves) if len({groups[i][1] for i in leaves}) == 1 else None
    result = []
    for parent, siblings in by_parent.items():
        if len(siblings) < 2:
            continue
        family = single if siblings == leaves else sequence(siblings)
        if family is not None:
            panel = groups[parent][0] if parent >= 0 else None
            if panel in family[1] or (panel is not None and records[panel].kind != "fill"):
                panel = None
            result.append((*family, panel))
    return single, result


def spacing(amounts):
    """Charge a shared leading edge to the preceding stride, including overlaps."""
    if amounts[0][0]:
        return [a+b for a, b in amounts]
    return [b + (amounts[i+1][0] if i+1 < len(amounts) else 0.) for i, (_, b) in enumerate(amounts)]


def anchored(columns, desired, origin, panels, *, sizing=False, aligned=()):
    """Infer motion in the selected element's moving frame. A shared input
    must explain every requested relative displacement with one gain. An
    independent total can supply only a translation and the parent edges."""
    inner = [i for i in range(len(desired)) if i not in panels]
    responses, summaries = [], []
    for direction, gain, column in columns:
        if not np.isfinite(column).all():
            continue
        parent_moves = column[panels].any()
        if direction.contribution and parent_moves and np.all(np.abs(column[inner]-column[origin]) < TOL):
            summary = desired + column
            summary[panels] = column[panels]
            summaries.append(summary)
        if not direction.shared or not (sizing or parent_moves) or gain is None or abs(gain) < TOL:
            continue
        motion = column / gain
        relative = motion - motion[origin]
        if all(abs(relative[i] - desired[i]) < TOL or (i in aligned and abs(relative[i]-1) < TOL)
               for i in inner):
            responses.append(motion)
    evidence = responses or summaries
    if evidence and np.ptp(evidence, axis=0).max() < TOL:
        return evidence[0]
    return desired


def distributed(slopes, amount):
    """Is the change entirely in the widths, with every internal gap invariant?"""
    far = 0.
    for left, right in slopes:
        if (left is None or right is None or not isfinite(left) or not isfinite(right)
                or abs(left-far) > TOL or (right-left)*amount < -TOL):
            return False
        far = right
    return abs(far-amount) <= TOL


def allocation(original, placed, amount):
    """Check the residual partition before adding any signed margins. With
    the outer edges pinned and gaps preserved each slot must still fit."""
    before = original[0][0], original[-1][1]
    after = before[0], before[1]+amount
    previous = float("-inf")
    motion = []
    for old, new in zip(original, placed, strict=True):
        if containment(before, old, after, new) is not True:
            return False
        if old[0] < previous-TOL or old[0] >= old[1] or new[0] >= new[1]:
            return False
        previous = old[1]
        motion.append((new[0]-old[0], new[1]-old[1]))
    return distributed(motion, amount)


def members(records, targets, axis):
    """Assign each face's paint and controls to its original slot."""
    starts = [records[i].values[axis] for i in targets]
    window = records[targets[0]].window
    result = {}
    for j, r in enumerate(records):
        if r.window != window or r.kind not in CHECKED:
            continue
        n = bisect_right(starts, r.values[axis]+1) - 1
        if n >= 0 and contains(records[targets[n]].values, r.values):
            if n and contains(records[targets[n-1]].values, r.values):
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
            and (parent is None or contains(records[parent].values, r.values))
            and box[cross] < r.values[cross+2] and box[cross+2] > r.values[cross]]
    outer = [i for i in lane if not any(j != i and contains(records[j].values, records[i].values) for j in lane)]
    ordered = _ordered(records, outer, axis)
    if index in ordered:
        return ordered, parent
    return (), None


def _edges(indices, axis):
    return {(i, k): (None, (i, k)) for i in indices for k in (axis, axis+2)}


def _shares(tape, axis, targets, inputs, parent=None):
    """Probe only the edges needed to establish a shared span."""
    edges = _edges(targets, axis)
    if parent is not None:
        edges["parent"] = ((parent, axis), (parent, axis+2))
    rates = Rates(tape, edges, inputs)
    for key in inputs:
        rate = rates[(targets[-1], axis+2), key]
        if not rate:
            continue
        if parent is not None:
            change = rates["parent", key]
            if change is None or abs(change-rate) > TOL:
                continue
        if distributed(((rates[(i, axis), key], rates[(i, axis+2), key]) for i in targets), rate):
            yield key, rate


@dataclass(slots=True)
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
        inputs = {label: {label: 1.} for label in dimensions}
        for label, rate in _shares(tape, axis, targets, inputs, parent):
            value = dimensions[label]
            if rate <= TOL or (parent is None and abs(rate*value-span) > TOL):
                continue
            slots = members(records, targets, axis)
            if slots:
                return cls(axis, slots, label, value, rate, tuple(targets))

    def sources(self, tape, measured):
        """A shared intermediate can allocate the span even when all written
        gaps are literals. Never edit the caller's extent to buy space."""
        inputs = {key: {uses[0][1]: 1.} for key, uses in measured.uses.items()
                  if key[1] in measured.arguments and len(uses) == 1}
        for key, _ in _shares(tape, self.axis, self.targets, inputs):
            site, _ = measured.uses[key][0]
            yield key, Direction(key[0], inputs[key], {(site, key[1]): 1.})

    def motion(self, tape, offsets, total, *, linear):
        """Re-evaluate the original allocation at the smaller or larger span.
        A minimum can hand the remaining change to a different sibling."""
        axis = self.axis
        change = -total / self.slope
        if linear:
            rates = Rates(tape, _edges(self.edges, axis), {self.parameter: {self.parameter: change}})
        else:
            measured = tape.at(**{self.parameter: self.value + change}).records
            if not allocation([tape.records[i].values[axis::2] for i in self.targets],
                              [measured[i].values[axis::2] for i in self.targets], -total):
                return
        motion = {}
        for i, slot in self.edges.items():
            if linear:
                dx = rates[(i, axis), self.parameter], rates[(i, axis+2), self.parameter]
                if None in dx:
                    return
            else:
                current = measured[i].values
                if None in current:
                    return
                dx = tuple(current[k]-tape.records[i].values[k] for k in (axis, axis+2))
            motion[i] = tuple(x+offsets[slot] for x in dx)
        return motion
