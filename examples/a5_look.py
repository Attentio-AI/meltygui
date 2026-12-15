"""This private source holds the live controls. Run examples/a5.sh to get an isolated copy."""
from meltygui import save


@save(to_code=True)
class Look:
    mode = 'Fill'
    offset = -12
    parent = 320
    grow = False
    text = True
    width = 160
    minimum = 128
    dangerous = False
