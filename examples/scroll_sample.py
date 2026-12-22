"""Two in-memory versions of one Python file for the synchronized-scroll trials."""


def points(name, n):
    return [f'{name}_{i+1:02} = {(i + 1) / (n + 1):.4f}' for i in range(n)]


def revisions():
    head = ['"""Camera response"""', 'EXPOSURE = 1.0', 'GAMMA = 1.2', 'WHITE = 4.0', '']
    first = ['', 'def exposure(signal):', '    return signal * EXPOSURE', '', '']
    second = ['', 'def exposure(signal):', '    scaled = signal * EXPOSURE',
              '    return max(0, scaled) ** GAMMA', '', '']
    gate = ['SHADOW_END = 0.25', '']
    bridge = ['', 'def blend(a, b, f):', '    return a + f * (b - a)', '', 'MID_START = 0.3']
    common = bridge + points('mid', 34) + ['MID_END = 0.68', '']
    tail = ['', 'HIGHLIGHT_START = 0.7'] + points('highlight', 39) + [
        '', 'def finish(signal):', '    return min(WHITE, exposure(signal))', '', 'OUTPUT = finish(1.0)']
    old = head + first + points('shadow', 23) + gate + common + points('legacy', 47) + tail
    new = head + second + points('shadow', 23) + gate + points('toe', 72) + common + tail
    new[1] = 'EXPOSURE = 1.5'
    return '\n'.join(old) + '\n', '\n'.join(new) + '\n'
