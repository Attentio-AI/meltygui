"""Baseline: does `return child(same dict)` run the child twice in a frame when it edits in place?"""
import sys
sys.path.insert(0, sys.argv[1] + '/tests')
from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui

RUNS = []
EDIT = [False]

@gui(width=200, height=40)
def rows(input_value: dict, cache=None):
    RUNS.append('rows')
    if EDIT[0]:
        EDIT[0] = False
        input_value['a'] += 1
        return True, input_value
    return False, input_value

@gui(width=200, height=40)
def outer(input_value: dict):
    RUNS.append('outer')
    return rows(input_value)

DATA = {'a': 1}
def app():
    outer(DATA, name='outer', left=0.0, top=0.0)

host = Host(app)
host.frame()
cache = host.cache
node = [n for n, r in cache.records.items() if r[2] is rows.__gui_definition__[0]][0]
RUNS.clear(); EDIT[0] = True
cache.graph.invalidate_node(node)
host.frame()
print('frame with an in-place edit:', RUNS)
RUNS.clear(); host.frame(); print('next frame:', RUNS)
host.close()
