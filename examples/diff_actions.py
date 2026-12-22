"""Try a per-change action in place of ribbon drawing. In-memory documents only."""
from meltygui import Source, os_window
from meltygui.rust import draw_button, draw_diff

before = Source("gain = 2\n\ndef response(x):\n    return gain * x\n", "left.py")
after = Source("gain = 4\n\ndef response(x):\n    y = gain * x\n    return y ** 2\n", "right.py")


def take(kind, old, new):
    x = (old.box[0] + old.box[2] + new.box[0]) / 2
    y = (old.top + old.bottom + new.top + new.bottom) / 4
    if draw_button("Use >", key=(old.first, new.first), left=x-27, top=y-11, width=54, height=22)[0]:
        a, b = (s.source.text.split('\n') for s in (old, new))
        b[new.first:new.stop] = a[old.first:old.stop]
        new.source.put('\n'.join(b))


@os_window(name='Compare changes', app_id='meltygui-diff-actions', width=920, height=340)
def code():
    draw_diff(before, after, mark=take)
