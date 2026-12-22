"""Review inputs kept separate from the implementations."""
from scroll_sample import revisions


def boundary():
    # Entire additions above and below a short original.
    core = [f'keep_{i:03} = {i}' for i in range(42)]
    before = core[:20] + ['    # removed'] + core[20:]
    after = [f'open_{i:03} = {i}' for i in range(128)] + core + [f'close_{i:03} = {i}' for i in range(144)]
    return '\n'.join(before) + '\n', '\n'.join(after) + '\n'


def repeated():
    first = [f'lead_{i:02} = {i}' for i in range(35)]
    run = ['signal += 1'] * 120
    tail = [f'tail_{i:02} = {i}' for i in range(64)]
    old = first + run + ['ANCHOR = 10'] + run + tail
    new = first + ['extra = 7'] + run + ['ANCHOR = 10'] + run + ['other = 2'] + tail
    return '\n'.join(old) + '\n', '\n'.join(new) + '\n'


def sparse():
    doc = [f'field_{i:05} = {i}' for i in range(4000)]
    updated = doc.copy()
    for i in range(33, len(doc), 46):
        updated[i] = f'field_{i:05} = {-i}'
    updated[220:220] = [f'added_{i:03} = {i}' for i in range(320)]
    return '\n'.join(doc) + '\n', '\n'.join(updated) + '\n'


def deep():
    old = [f'entry_{i:05} = {i}' for i in range(1100)]
    added = [f'new_{i:05} = {i}' for i in range(925)]
    new = old[:91] + added + old[91:]
    return '\n'.join(old) + '\n', '\n'.join(new) + '\n'


def empty():
    return '', '\n'.join(f'new_row_{i:03} = {i}' for i in range(160)) + '\n'


def equal():
    data = '\n'.join(f'shared_{i:03} = {i}' for i in range(150)) + '\n'
    return data, data
