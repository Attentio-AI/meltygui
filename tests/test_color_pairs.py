"""Color pair positions come from drawing, including repeated values at different places."""
from examples.color_pairs import pairs
from meltygui.core.rendering.retained_gui_prototype import RetainedGui


def test_same_color_twice_with_reordered_rows():
    cache = RetainedGui(graphics=False)
    blue, white, gray = (0., 0., 1.), (1., 1., 1.), (.3, .3, .3)
    inks = {"one": blue, "two": blue}
    papers = {"two": gray, "one": white}
    seen = []

    @cache.gui(width=12, height=9)
    def chip(input_value):
        return False, input_value

    @cache.gui
    def bank(input_value):
        for i, (name, color) in enumerate(reversed(input_value.items())):
            chip(color, name=name, top=i * 20)

    @cache.gui
    def compare(input_value, other):
        seen.extend(pairs(input_value, other, cache))

    @cache.gui
    def root():
        bank(inks, top=5)
        bank(papers, top=10)
        compare(inks, papers, top=3)

    try:
        for _ in range(3):
            with cache.frame():
                root()
            cache.flush()
        assert seen == [
            ("one", blue, white, (22., 31.), (7., 16.)),
            ("two", blue, gray, (2., 11.), (27., 36.)),
        ]
    finally:
        cache.close()


def test_presentations_idle_and_switch_in_a_real_host():
    from editor_host import Host
    from examples.color_pairs import study

    host = Host(study, width=760., height=570.)
    cache = host.cache

    def state(name):
        return next(cache.states[n] for n, rec in cache.records.items() if rec[2].__name__ == name)

    def runs():
        return {n: cache.graph.info(n)["executions"] for n in cache.records}

    def idle():
        for _ in range(4):
            host.frame()
        before = runs()
        for _ in range(5):
            host.frame()
        assert runs() == before
        assert not cache.graph.settle()

    try:
        idle()
        before = state("blend").settings["t"]
        host.click(575., 245.)
        assert state("blend").settings["t"] > before
        host.click(91., 24.)
        assert state("study").mode == "proof"
        host.click(365., 140.)
        assert state("proof").settings["reversed"] == ["Oslo"]
        assert state("study").save_state()[0]["settings"]["blend"]["t"] > before
        idle()
        host.click(21., 24.)
        assert state("blend").settings["t"] > before
        idle()
    finally:
        host.close()
