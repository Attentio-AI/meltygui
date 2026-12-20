from tempo import bar_ms, beat_ms


def test_beat():
    assert beat_ms(120) == 500.0


def test_bar():
    assert bar_ms(90, 3) == 2000.0
