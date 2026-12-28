"""Offline candidate for evaluate.py and temporal.py in visual-hierarchy-benchmark.zip.

    .venv/bin/python tests/visual_hierarchy.py inputs.json predictions.json

IDs live for one sequence. Each delta adds or replaces a rectangle, or removes it
with None. Keep previous snapshots usable for the evaluator's independent probes.
"""
import argparse
import json
import math
from pathlib import Path

from meltygui import imgui

KINDS = ('text', 'image', 'fill', 'line', 'graphic')


def update(state, delta):
    if not delta and state:
        return state, state['groups']
    live = state.get('live', {}).copy()
    serial = state.get('serial', 0)
    for key, value in delta.items():
        if value is None:
            live.pop(key, None)
            continue
        kind, left, top, right, bottom = value
        if not all(map(math.isfinite, (left, top, right, bottom))) or left > right or top > bottom:
            raise ValueError(f'Invalid rectangle for {key!r}')
        if key in live:
            identity = live[key][0]
        else:
            serial += 1
            identity = serial
        live[key] = (identity, KINDS.index(kind), left, top, right, bottom)
    tree, members = imgui.core._visual_groups(live.values(), state.get('tree'))
    keys = list(live)
    groups = tuple(tuple(keys[i] for i in group) for group in members if 1 < len(group) < len(keys))
    return {'live': live, 'serial': serial, 'tree': tree, 'groups': groups}, groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path)
    parser.add_argument('predictions', type=Path)
    args = parser.parse_args()
    scenes = json.loads(args.inputs.read_text())
    results = {}
    for key, leaves in scenes.items():
        _, results[key] = update({}, dict(enumerate(leaves)))
    args.predictions.write_text(json.dumps(results))


if __name__ == '__main__':
    main()
