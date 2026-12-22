"""Equal numeric results need occurrence names. The switches must follow displayed equations."""
from editor_host import Host
from examples.color_pairs import subjects
from examples.signal_power import patch
from meltygui.core.rendering.retained_gui_prototype import RetainedGui


def test_bare_square_counterexample():
    cache = RetainedGui(graphics=False)
    found = []

    @cache.gui
    def result(input_value):
        pass

    @cache.gui
    def check(input_value):
        found.extend(subjects(input_value, cache))

    @cache.gui
    def root():
        for x in (-2, 2):
            y = x * x
            result(y)
        check(4)

    try:
        with cache.frame():
            root()
        assert len(set(found)) == 2  # 4 alone finds both displays
    finally:
        cache.close()


def test_stock_editor_and_tree_match_the_source_but_do_not_name_its_literals():
    from meltygui import Source, gui
    from meltygui.rust import draw_any, draw_editor
    from examples.color_pairs import shown

    text = 'LEFT = {"gain": 12, "bias": 12}\nRIGHT = {"gain": 12, "bias": 12}\n'
    source = Source(text, "pairs.py")
    source.settle()
    seen = []

    @gui
    def relations(input_value, cache=None):
        seen.append((len(list(subjects(input_value, cache))), dict(shown(input_value, cache))))

    @gui
    def root():
        draw_editor(source, width=350.)
        draw_any(source, left=360., top=0., width=300., expand=3)
        relations(source, left=670., top=0., width=80.)

    host = Host(root, width=750., height=360.)
    try:
        for _ in range(3):
            host.frame()
        count, names = seen[-1]
        assert count == 2
        assert not names.keys() & {"gain", "bias", "LEFT.gain", "RIGHT.gain"}
        assert sum(rec[2].__name__ == "draw_int" for rec in host.cache.records.values()) == 4
    finally:
        host.close()
        source.close()

def test_a_sign_switch_follows_the_displayed_equation():
    host = Host(patch, width=780., height=490.)
    cache = host.cache

    def node(name):
        return next(n for n, rec in cache.records.items() if rec[2].__name__ == name)

    def parts(parent):
        target = node(parent)
        x, y = cache.position(target)
        return [(cache.invocations[n][0], x + a + w / 2, y + b + h / 2)
                for n, a, b, w, h in cache.graph.visible_children(target)]

    def settle():
        for _ in range(5):
            host.frame()

    try:
        settle()
        bass, keys = parts("levels")[:2]
        assert (bass[0], keys[0]) == (-2, 2)
        assert [n for n, _, _ in parts("ranking")] == [16, 9, 4, 4, 1]
        cards = {v.split()[0]: (x, y) for v, x, y in parts("equations") if "²" in v}
        assert cards["Bass"][1] > cards["Keys"][1]

        host.click(*cards["Bass"])
        settle()
        [card] = [row for row in parts("equations") if "²" in row[0]]
        [switch] = parts("polarity")
        assert switch[2] == card[2] != cards["Bass"][1]
        host.click(*switch[1:])
        settle()
        assert [v for v, _, _ in parts("levels")][:2] == [2, 2]
        assert [v for v, _, _ in parts("ranking")].count(4) == 2

        host.click(*card[1:])
        settle()
        assert len(parts("polarity")) == 5
        host.frame(bass[1:], True)
        host.frame((bass[1] + 12., bass[2]), True)
        host.frame((bass[1] + 12., bass[2]), False)
        settle()
        assert parts("levels")[0][0] == 5
        assert parts("ranking")[0][0] == 25
        card = next(s for s in parts("equations") if s[0].startswith("Bass"))
        assert card[2] == parts("ranking")[0][2]
        before = sum(cache.graph.info(n)["executions"] for n in cache.records)
        settle()
        assert sum(cache.graph.info(n)["executions"] for n in cache.records) == before
        assert not cache.graph.settle()
    finally:
        host.close()
