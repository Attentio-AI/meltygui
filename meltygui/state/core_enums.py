import itertools
import random

from meltygui.state.model_enums import RelaxedEnum

# Monotonic id source: a per-process random start plus a counter. next() on an
# itertools.count is atomic under the GIL. The random start keeps ids from separate
# runs apart; the counter makes them collision-free within a run.
_id_counter = itertools.count(random.getrandbits(24))


class OffscreenDebugMode(RelaxedEnum):
    OFF = "Off"
    SHOW_LAYERS = "layer"
    SHOW_MASK = "mask"
    SHOW_UV = "uv"
    SHOW_SRC_PX = "srcpx"
    SHOW_CHECKER = "checker"
    SHOW_SOLID = "solid"


class ProfileMode(RelaxedEnum):
    OFF = "Off"
    LIGHT = "Light"
    ON = "On"


def generate_id():
    """A unique id of 6 or more hex characters, stable once saved."""
    return format(next(_id_counter), "06x")
