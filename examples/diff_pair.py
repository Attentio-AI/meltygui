"""Edit either Source. Wheel down one side and back up the other, even across a gap."""
from meltygui import Source, os_window
from meltygui.rust import draw_diff


def sample():
    def ramp(name, count):
        return ''.join(f'{name}_{i:02} = {i / count:.4f}\n' for i in range(count))

    shared = ramp('shadow', 26)
    common = ramp('mid', 35)
    tail = ramp('highlight', 49)
    old = '"""Camera response"""\nEXPOSURE = 1.0\n\ndef expose(x):\n    return x * EXPOSURE\n\n'
    new = '"""Camera response"""\nEXPOSURE = 1.5\n\ndef expose(x):\n    y = x * EXPOSURE\n    return max(0, y) ** 1.2\n\n'
    return (Source(old + shared + common + ramp('legacy', 47) + tail, 'before.py'),
            Source(new + shared + ramp('toe', 72) + common + tail, 'after.py'))


if __name__ == '__main__':
    old, new = sample()

    @os_window(name='Revision pair', app_id='meltygui-diff-pair', width=1120, height=710)
    def revisions():
        draw_diff(old, new)
