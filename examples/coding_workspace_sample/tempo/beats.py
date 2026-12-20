"""Beat and bar lengths for a tempo."""


def beat_ms(bpm: float) -> float:
    """Milliseconds per beat at `bpm`."""
    return 60_000.0 / bpm


def bar_ms(bpm: float, beats: int = 4) -> float:
    """Milliseconds per bar of `beats` beats."""
    return beat_ms(bpm) * beats


def swing(bpm: float, ratio: float = 2 / 3) -> tuple[float, float]:
    """The long and short halves of a swung beat."""
    whole = beat_ms(bpm)
    return whole * ratio, whole * (1 - ratio)
