LEFT = {"gain": 12, "bias": 12}
RIGHT = {"gain": 12, "bias": 12}

LIMIT = 12

class Palette:
    size = 12
    offset = (0.5, 0.5, 0.5)


def normalize(n):
    return n / LIMIT
