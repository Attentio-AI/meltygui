"""F11, Disclosure with a locked header: plain, the closest stock edit and the candidate, side by side.

    python examples/disclosure_demo.py

Three columns draw the same Camera dictionary and the same ordinary ImGui controls, each on its own
copy of the data. The radio buttons on top edit `Hold` below, which `@save(to_code=True)` writes
back into this file as literals: `expanded = True` is what the edit writes.

- plain: no style. Every branch is the user's.
- stock closest: what the reference can say today. `expand=` for the dictionary (a default the
  user's own flips win over) and `set_next_item_open` on every frame for the ImGui controls (which
  overwrites what the user chose).
- candidate: `with style(expanded=...)` around the same calls. Run with the reference's Python
  this column says that the keyword is missing, and draws plain.

The gesture: open Camera and Folder by hand in every column, press "held shut", click the headers,
press "held open", then "the user decides". Only the candidate returns to what you opened.
"Everything open" under "held shut" then back is the Expand all case.

Levers: SCOPES (which branches a hold reaches), the sizes at the top.
"""
import copy

from meltygui import gui, imgui, os_window, save, style
from meltygui.rust import draw_any

WIDE, TALL, PAD, TOP = 330.0, 250.0, 12.0, 96.0
DATA = {'Scene': 'Blue hour',
        'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
        'Grade': {'Exposure': 0.65}}
HOLDS = {'the user decides': None, 'held open': True, 'held shut': False}
try:
    style(expanded=True)
    CANDIDATE = True
except TypeError:
    CANDIDATE = False        # the reference: `expanded` is no keyword of style there
# Lever: what a hold reaches, label -> the style for one direction.
SCOPES = {
    'every branch': lambda held: style(expanded=held),
    "only 'Focus'": lambda held: style(inside={'Focus': style(expanded=held)}),
    "'Camera' and the dicts in it": lambda held: style(inside={'Camera': style(expanded=held)}),
}
LOOKS = {}                   # (scope, direction) -> its style, made once: the same block every frame


@save(to_code=True)
class Hold:
    expanded = None             # None: the user decides. True: held open. False: held shut.
    scope = 'every branch'      # one of SCOPES


class Shot:
    """Each column's own copy of the data, and the models of its ImGui controls."""
    data = {name: copy.deepcopy(DATA) for name in ('plain', 'stock', 'candidate')}
    tasks = {name: {'Today': True, 'Later': False, 'done': False} for name in ('plain', 'stock', 'candidate')}


def look():
    key = Hold.scope, Hold.expanded
    if key not in LOOKS:
        LOOKS[key] = SCOPES[Hold.scope](Hold.expanded)
    return LOOKS[key]


@gui(height=None)
def draw_levers(input_value: type):
    """`Hold`, edited in place."""
    picked = False
    for label, held in HOLDS.items():
        if imgui.radio_button(label, input_value.expanded is held):
            picked, input_value.expanded = True, held
        imgui.same_line()
    imgui.new_line()
    for label in SCOPES:
        if imgui.radio_button(label, input_value.scope == label):
            picked, input_value.scope = True, label
        imgui.same_line()
    imgui.new_line()
    return picked, input_value


@gui(listen=())
def caption(input_value: str, width=0.0, height=0.0):
    imgui.get_window_draw_list().add_text(0.0, 0.0, (0.75, 0.78, 0.82), input_value)


@gui
def controls(input_value: dict, asked=None, everything=0, width=0.0, height=0.0):
    """Ordinary ImGui calls. Two headers whose app keeps the open bit and asks with it on every frame
    (gauntlet 136), a tree whose open state only ImGui keeps, a leaf and an unrelated checkbox.
    `asked`: the closest stock edit, an ask of its own on every frame."""
    for title in ('Today', 'Later'):
        imgui.set_next_item_open(input_value[title] if asked is None else asked)
        input_value[title], _ = imgui.collapsing_header(title, None)
        if input_value[title]:
            imgui.text(f'  tasks of {title.lower()}')
    if asked is not None:
        imgui.set_next_item_open(asked)
    if imgui.tree_node('Folder'):
        imgui.tree_node('notes.txt', imgui.TREE_NODE_LEAF | imgui.TREE_NODE_NO_TREE_PUSH_ON_OPEN)
        if asked is not None:
            imgui.set_next_item_open(asked)
        if imgui.tree_node('Inner'):
            imgui.tree_node('deep.txt', imgui.TREE_NODE_LEAF | imgui.TREE_NODE_NO_TREE_PUSH_ON_OPEN)
            imgui.tree_pop()
        imgui.tree_pop()
    _, input_value['done'] = imgui.checkbox('Unrelated', input_value['done'])
    if imgui.button('Everything open'):         # the app's own edit of its model, as Expand all is
        input_value['Today'] = input_value['Later'] = True
    imgui.same_line()
    if imgui.button('Everything shut'):
        input_value['Today'] = input_value['Later'] = False
    imgui.text_disabled(f"model  Today {input_value['Today']}  Later {input_value['Later']}")
    if hasattr(imgui, 'tree_choice'):
        saved, kept = imgui.tree_choice('Folder')
        imgui.text_disabled(f'Folder saved {saved}')
        imgui.text_disabled(f"kept  Today {imgui.tree_choice('Today')[1]}  Later {imgui.tree_choice('Later')[1]}")
    return False, input_value


def column(name, at, title, held=None, closest=None):
    left = PAD + at * (WIDE + PAD)
    caption(title, name=f'{name} title', left=left, top=TOP - 22.0, width=WIDE, height=20.0)
    expand = 1 if closest is None else 3 if closest else 0
    if held is None:
        draw_any(Shot.data[name], name=f'{name} shot', expand=expand, left=left, top=TOP, width=WIDE, height=TALL)
        controls(Shot.tasks[name], name=f'{name} controls', asked=closest, left=left, top=TOP + TALL + PAD, width=WIDE, height=TALL)
    else:
        with held:
            draw_any(Shot.data[name], name=f'{name} shot', expand=expand, left=left, top=TOP, width=WIDE, height=TALL)
            controls(Shot.tasks[name], name=f'{name} controls', asked=closest, left=left, top=TOP + TALL + PAD, width=WIDE, height=TALL)


@os_window(name='F11 Disclosure: locked header', app_id='melty-w1-f11-disclosure', width=1040, height=640)
def app():
    draw_levers(Hold, name='levers', left=PAD, top=PAD, width=1000.0)
    column('plain', 0, 'plain')
    column('stock', 1, 'stock closest: expand= and set_next_item_open', closest=Hold.expanded)
    if CANDIDATE:
        column('candidate', 2, f'candidate: style(expanded={Hold.expanded})', held=look() if Hold.expanded is not None else None)
    else:
        column('candidate', 2, 'candidate: style(expanded=...) is no keyword here')
