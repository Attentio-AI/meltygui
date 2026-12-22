"""What places cost on large inputs (core/rendering/places.py), on a reserved desktop:

    .venv/bin/python tests/benchmark_places.py [--lines 1000,100000] [--entries 100000]

For each size: the lens of a text (`Tree.find`, `Tree.locate`), the diff of two versions (the
first comparison, an edit carried over the pairs, the comparison after it), and one frame's
overlay with two editors and the pointer on a changed line. Then a dict of `--entries` numbers in
two collections: the place under the pointer and where the other shows it.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))

BLOCK = '''
def step_{n}(value, rate={r}, bias=0.5):
    """Scale a number."""
    total = value * rate + bias
    return total

LEVEL_{n} = {n}
'''


def timed(call, repeat=200):
    start = time.perf_counter()
    for _ in range(repeat):
        found = call()
    return (time.perf_counter() - start) / repeat * 1e6, found


class Ink:
    def __getattr__(self, name):
        return lambda *arguments: None


def text_of(lines):
    return ''.join(BLOCK.format(n=at, r=at % 7 + 1) for at in range(max(lines // 7, 1)))


def texts(lines, host_of):
    from meltygui.core.rendering import places
    from meltygui.model import diff_model
    from meltygui.model.source_model import Source
    from meltygui.state.editor_state import EditorState
    from meltygui.view.common.editor_view import draw_editor
    old = text_of(lines)
    blocks = max(lines // 7, 1)
    new = old
    for at in sorted({blocks // 5, blocks // 2, blocks - 1}):
        new = new.replace(f'LEVEL_{at} = {at}\n', f'LEVEL_{at} = {at + 1}\nEXTRA_{at} = 1\n')
    a, b = Source(old, 'old.py'), Source(new, 'new.py')
    tree = a.tree
    grown = a.grown
    wait = time.perf_counter()
    while grown.shape is None and time.perf_counter() - wait < 30.:
        grown.sync()
        time.sleep(.01)
    middle = old.index(f'LEVEL_{blocks // 2} = ') + len(f'LEVEL_{blocks // 2} = ')
    find, found = timed(lambda: grown.find(middle))
    locate, _ = timed(lambda: grown.locate(found[0]))
    start = time.perf_counter()
    first = diff_model.compare(old, new)
    compared = (time.perf_counter() - start) * 1e3
    diff = diff_model.Diff(a, b)
    diff.found, diff.read, diff.fresh = first, (a.head, b.head), (a.head, b.head)
    a.splice(middle, middle, '9')
    start = time.perf_counter()
    diff.follow((a.head, b.head))
    carried = (time.perf_counter() - start) * 1e6
    start = time.perf_counter()
    copied = a.text, b.text
    copy = (time.perf_counter() - start) * 1e3

    def view(source=None, state=None, other=None, new=None):
        draw_editor(source, name='old', state=state, left=0., top=0., width=400., height=560., fold_defaults=False)
        draw_editor(new, name='new', state=other, left=400., top=0., width=400., height=560., fold_defaults=False)

    host = host_of(view, source=a, state=EditorState(), other=EditorState(), new=b)
    host.frame()
    host.cache.places.auto[(id(a), id(b))] = diff
    diff.read = diff.fresh = (a.head, b.head)
    diff.found = diff_model.compare(*copied) if len(copied[0]) < 400000 else first
    ink = Ink()
    host.frame(position=(200., 100.))
    paint, _ = timed(lambda: host.cache.places.paint(ink, (0., 0.)), 100)
    what, place = timed(lambda: host.cache.places.what(200., 100.), 100)
    where, _ = timed(lambda: host.cache.places.where(place[0]), 100)
    host.close()
    a.close()
    b.close()
    print(f'{lines:>7} lines  find {find:6.1f} us  locate {locate:5.1f} us  compare {compared:8.1f} ms ({len(first)} pairs)  '
          f'carry {carried:6.1f} us  copy both {copy:5.2f} ms  what {what:6.1f} us  where {where:6.1f} us  paint {paint:6.1f} us')


def entries(count, host_of):
    from meltygui.core.rendering.gui_any import draw_any
    from meltygui.view.common.dict_view import Tree
    data = {f'item {at}': at * .5 for at in range(count)}
    data['nested'] = {'rate': .5, 'deep': {'last': 1.}}

    def view(data=None, rows=None, other=None):
        draw_any(data, name='one', tree=rows, expand=1, left=0., top=0., width=380., height=560.)
        draw_any(data, name='two', tree=other, expand=1, left=400., top=0., width=380., height=560.)

    host = host_of(view, data=data, rows=Tree(), other=Tree())
    host.frame()
    places = host.cache.places
    line = host.arguments['rows'].rows.line
    what, found = timed(lambda: places.what(100., line * 2.5), 100)
    where, spots = timed(lambda: places.where(found[0]), 100)
    from meltygui.core.rendering.places import home
    far = home(data, (f'item {count - 1}',))
    last, spots = timed(lambda: places.where(far), 20)
    inner = home(data, ('nested', 'deep', 'last'))
    held, _ = timed(lambda: places.where(inner), 20)
    ink = Ink()
    host.frame(position=(100., line * 2.5))
    paint, _ = timed(lambda: places.paint(ink, (0., 0.)), 100)
    host.close()
    print(f'{count:>7} entries  what {what:6.1f} us  where (in sight) {where:6.1f} us  where (last key) {last:8.1f} us  '
          f'where (closed branch) {held:8.1f} us  paint {paint:6.1f} us  spots {[spot.state for spot in spots]}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--lines', default='1000,10000,100000')
    parser.add_argument('--entries', default='1000,100000')
    arguments = parser.parse_args()
    from editor_host import Host
    from meltygui.editor import syntax
    syntax.tools()
    for lines in map(int, arguments.lines.split(',')):
        texts(lines, Host)
    for count in map(int, arguments.entries.split(',')):
        entries(count, Host)
