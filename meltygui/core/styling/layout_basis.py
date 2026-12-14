"""Opt-in layout analysis. Only a submission draws, all subsequent probes use its tape."""
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from meltygui import imgui
from meltygui.core.styling.layout_trace import Plan

if TYPE_CHECKING:
    from meltygui_imgui.layout import Recorder


def prepare(draw, *, per_item=None, helpers=None, visual=False):
    """Compile one drawing path. Call the plan with ordinary arguments inside an ImGui frame.

    By default follow source functions in the drawing file's directory. Use
    helpers to select an explicit set instead. A per_item mapping associates a
    scalar helper with a callable that selects a stable key from its caller's locals.
    """
    return Plan(draw, _Probe, per_item, helpers, visual)


def trace(draw, /, *args, **kwargs):
    """Compile and submit once. Reuse prepare(draw) for repeated submissions."""
    return prepare(draw)(*args, **kwargs)


@dataclass(frozen=True)
class _Step:
    values: dict
    geometry: tuple
    basis: tuple
    singular_values: tuple
    unknown: int
    nonsmooth: int


@dataclass(frozen=True)
class _Report:
    steps: tuple
    recapture: tuple


class _QR:
    """Keep just R as additional rows arrive. Orthogonal transforms preserve column geometry."""

    def __init__(self, names):
        self.names = names
        self.r = np.empty((0, len(names)))

    def update(self, rows, priority):
        if len(rows):
            self.r = np.linalg.qr(np.vstack((self.r, rows)), mode="r")
        if not self.r.size:
            return (), ()
        lengths = np.linalg.norm(self.r, axis=0)
        work = self.r / np.where(lengths > 0, lengths, 1)
        spectrum = np.linalg.svd(work, compute_uv=False)
        threshold = 1e-8 * spectrum[0]
        # Column-pivoted QR on the small, unit-scaled R. Prefer a local
        # measurement when two remaining columns explain the same movement.
        chosen = []
        for _ in range(np.count_nonzero(spectrum > threshold)):
            norms = np.linalg.norm(work, axis=0)
            best = norms.max()
            if best <= threshold:
                break
            pivot = min(np.flatnonzero(norms >= best * (1 - 1e-10)), key=priority)
            chosen.append(self.names[pivot])
            q = work[:, pivot] / norms[pivot]
            for _ in range(2):
                work -= np.outer(q, q @ work)
            work[:, pivot] = 0
        return tuple(chosen), tuple(map(float, spectrum))


def _regions(records):
    """Use the original visual groups as a locality preference, never as proof of dependence."""
    windows = defaultdict(list)
    kinds = ("text", "image", "fill", "line", "graphic")
    for i, r in enumerate(records):
        if r.leaf is not None and r.kind in kinds:
            windows[r.window].append((i, kinds.index(r.kind), *r.values))
    groups = []
    for leaves in windows.values():
        _, members = imgui.core._visual_groups(leaves)
        groups.extend({leaves[i][0] for i in group} for group in members)
    return groups


def _features(records, measures):
    if measures is not None:
        for (i, a), (j, b) in measures.values():
            x, y = records[i].values[a], records[j].values[b]
            yield None if x is None or y is None else y - x
        return
    # Sizes and offsets from the preceding rectangle preserve translations
    # without repeating every ancestor's motion throughout a stack.
    previous = {}
    for r in records:
        if len(r.values) != 4:
            continue
        x, y, right, bottom = r.values
        left, top = previous.get(r.window, (0, 0))
        for start, end in ((left, x), (top, y), (x, right), (y, bottom)):
            yield None if start is None or end is None else end - start
        previous[r.window] = (right, bottom)


def _smooth(columns):
    # A tie can have a different derivative on each side. Such a row
    # cannot be used as a linear map, even if all its components are known.
    positive, negative = np.asarray(columns, dtype=float).transpose(1, 2, 0)
    known = np.isfinite(positive).all(axis=1) & np.isfinite(negative).all(axis=1)
    smooth = np.isclose(positive, -negative, rtol=1e-8, atol=1e-10).all(axis=1)
    return positive[known & smooth], int(sum(~known)), int(sum(known & ~smooth))


def _signs(gates):
    return tuple(None if g is None else (g > 0) - (g < 0) for g, _ in gates.values())


def _crossings(values, bounds, gaps, slopes):
    """Walk along a bounded input to just past a predicted switch."""
    for name, (lo, hi) in bounds.items():
        for sign, end, rates in ((1, hi, slopes[name][0]), (-1, lo, slopes[name][1])):
            room = sign * (end - values[name])
            if room <= 0:
                continue
            distances = sorted({-gap / rate for gap, rate in zip(gaps, rates, strict=True)
                                if gap is not None and rate and 0 <= -gap / rate < room})
            for distance, following in zip(distances, [*distances[1:], room]):
                # Stay inside a narrow interval between two nearby switches.
                step = distance + min((hi - lo) * .001, (following - distance) / 2)
                yield {**values, name: values[name] + sign * step}


@dataclass
class _Probe:
    tape: "Recorder"
    inputs: dict
    visual: object = None

    def solve(self, record, *, bottom=0, height=0, right=0, width=0):
        """Find a verified placement for the visual group containing a recorded leaf."""
        if self.visual is None:
            raise ValueError("Use prepare(draw, visual=True) to record independent measurements")
        return self.visual.solve(self.tape, record, bottom, height, right, width)

    def explore(self, bounds, measures=None, *, limit=12):
        """Find independent directions for selected edges, including latent switches.

        Bounds control exploration only. Each input remains an independent
        candidate. A Python guard crossing is a request for a new submission.
        """
        if limit < 1:
            raise ValueError("At least one configuration is required")
        for name, (lo, hi) in bounds.items():
            if not np.isfinite([lo, hi]).all() or not lo <= self.inputs[name] <= hi:
                raise ValueError(f"Bounds must include the recorded {name}")
        names = tuple(self.inputs)
        if not names:
            return _Report((_Step({}, (), (), (), 0, 0),), ())
        edges = None if measures is None else [end for pair in measures.values() for end in pair]
        groups = _regions(self.tape.records)
        affected = [set() for _ in names]

        def locality(i):
            visible = affected[i]
            span = min((len(group) for group in groups if visible <= group), default=np.inf)
            return (not visible, span, len(visible), i)

        geometry, joint = _QR(names), _QR(names)
        steps, recapture = [], []
        seen, signatures = set(), set()
        queue = deque([(self.inputs.copy(), True)])
        for side in (0, 1):
            queue.append(({**self.inputs, **{k: b[side] for k, b in bounds.items()}}, True))
        guards = None
        while queue and len(steps) < limit:
            values, endpoint = queue.popleft()
            key = tuple(values.values())
            if key in seen:
                continue
            seen.add(key)
            point = self.tape.at(**values)
            gates = point.boundaries(edges)
            signs = _signs(gates)
            current = [sign for (kind, _), sign in zip(gates, signs, strict=True) if kind == "guard"]
            if guards is None:
                guards = current
            if current != guards:
                # After the first changed guard, later signs are unknown. Two
                # original thresholds can therefore have identical signatures.
                if not endpoint or signs not in signatures:
                    recapture.append(values)
                signatures.add(signs)
                continue
            if not endpoint and signs in signatures:
                continue
            signatures.add(signs)

            columns, slopes = [], {}
            for i, name in enumerate(names):
                local, rates = [], []
                for sign in (1, -1):
                    direction = {name: sign}
                    records = point.forward(**direction)
                    local.append(list(_features(records, measures)))
                    rates.append([v for _, v in point.boundaries(edges, **direction).values()])
                    affected[i].update(j for j, r in enumerate(records)
                                       if r.leaf is not None and any(r.values))
                columns.append(local)
                slopes[name] = rates
            observed, unknown, ties = _smooth(columns)
            decisions, missing, corners = _smooth(list(slopes.values()))
            active, _ = geometry.update(observed, locality)
            basis, spectrum = joint.update(np.vstack((observed, decisions)), locality)
            steps.append(_Step(values, active, basis, spectrum, unknown + missing, ties + corners))
            gaps = [g for g, _ in gates.values()]
            proposals = list(_crossings(values, bounds, gaps, slopes))
            queue.extendleft((candidate, False) for candidate in reversed(proposals))
        return _Report(tuple(steps), tuple(recapture))
