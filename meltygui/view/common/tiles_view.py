"""Tiles: a Blender style tree of splits whose leaves are tiles, split and joined from their corners.

    VIEWS = (draw_scene, draw_notes)        # a module constant: `@gui` views of a tile's dict
    changed, tiles = draw_tiles(tiles, name='tiles', views=VIEWS, width=width, height=height)

Each tile shows one of `views`, picked from the dropdown in its head, and keeps the pick in its
dict as the view's name. With one view there is no head; with none the tiles are blank.

Place and size it like any view, with no cell around it. Its `left` / `top` hold.
- No size, or one that ends on the window's edge: it fills. A divider pushed against that edge
  resizes the window, and the window resized takes the tiles along.
- A number: it holds. A divider pushed past a tile's minimum moves the whole view, and with it
  the window's left / top edge.
- None: it wraps, as small as its tiles can be (every tile across it at `MINS`), and holds like
  a number. A split along that axis adds a tile's width; a join takes one away.

The value is any dict, edited in place. {} is one tile; a dict with 'cells' is a split of them:

    {}                                          # one tile
    {'cells': [{}, {'cells': [{}, {}]}]}        # a tile beside two stacked ones

`mend` fills in the rest on every run, so nothing below has to be written by the caller:

    split = {'id': 0, 'axis': 'x', 'cells': [node, ...], 'sizes': [pixels, ...]}
    tile  = {'id': 1, 'view': 'draw_scene'}     # and whatever its view keeps there

The root is a split (a root without 'cells' is wrapped in one). `id` is the tile's identity across
splits and joins, unique in the tree: a missing or repeated one is replaced. `axis` is 'x' (side by
side) at the root and the other one than the parent's below it. `sizes` are equal shares until a
divider moves, and written back when the drag ends. A split never holds a split of its own axis once it
was edited (`tidy` keeps that). A view is handed its tile's dict, `id` included.

Gestures, from the grips in three corners of a tile (the bottom left stays free):
- A left drag into the tile splits it. The longer direction picks the axis, the new tile is a copy
  on the corner's side, and the new divider follows the pointer until the release.
- A left drag out of the tile, over a neighbouring tile of the same split, joins: the tile under
  the pointer is the one that goes. Back over the tile the drag began in, that one goes instead.
  Anywhere else nothing is joined.

- `draw_tiles`: one columns / rows layout per split, so dividers collide like any others. A
  divider drag runs the resized tiles only; `draw_tiles` runs once when it ends, for the sizes.
- The layout paints the corners alongside the dividers. Each tile view binds to its cell
  directly. With several choices the dropdown gets a fixed row of its own.
- `Hand` takes a press in a corner and follows the divider without running the tree.
  `steer` handles the cut, join and release. `split`, `join`, `tidy` are plain tree edits.
"""
from meltygui import columns, gui, rows
from meltygui.view.common.choice_view import draw_dropdown
from meltygui.view.common.value_view import row

# Levers: sizes in logical pixels, colours.
GAP = 2.0                                   # around each tile, so twice this between two
MINS = (60.0, 40.0)                         # the smallest tile: width, height
GRIP = 14.0                                 # side of a corner's grab square
MARK = 9.0                                  # leg of the triangle drawn in it
INSET = 1.0                                 # from the tile's corner to the triangle
REACH = 8.0                                 # how far a drag goes before it splits or joins
HEAD = 30.0                                 # height of the strip a tile's dropdown sits in
PICK = 160.0                                # the widest that dropdown gets
TINT = (0.16, 0.23, 0.29, 1.0)              # a blank tile
BAR = (0.11, 0.16, 0.20)          # the strip behind the dropdown
IDLE = (1.0, 1.0, 1.0, 0.16)      # a grip
HOT = (1.0, 1.0, 1.0, 0.55)       # a grip under the pointer, or held
GOING = (1.0, 0.55, 0.15, 0.42)   # over the tile a release would remove
TEXT = (1.0, 1.0, 1.0)
NOTE = 'Release to join'
CORNERS = (('nw', True, True), ('ne', False, True), ('se', False, False))   # name, on the left, on the top
AXES = {'x': 0, 'y': 1}


# --- the tree: plain edits ----------------------------------------------------
def find(node, tile):
    """(split, index) of the tile with that id, or None."""
    for index, cell in enumerate(node['cells']):
        if 'cells' not in cell:
            if cell['id'] == tile:
                return node, index
            continue
        found = find(cell, tile)
        if found is not None:
            return found
    return None


def top(node):
    """The highest id in the tree."""
    highest = node['id']
    for cell in node.get('cells', ()):
        highest = max(highest, top(cell))
    return highest


def mend(tree):
    """Make any dict a tree `place` can lay out, in place. A root that is no split ({} too) becomes
    one around a tile that takes what it held. Then, for every node: an id that is missing, no int
    or in the tree already becomes a new one above the highest (the ids are the layout's keys, and
    a tile's view can edit the one in its dict: `draw_any` drags it); a split with no axis gets the
    one its parent does not have, 'x' at the root; a split with no cells gets a blank tile.
    Returns whether anything changed."""
    changed = False
    if 'cells' not in tree:
        tile = dict(tree)
        tree.clear()
        tree['cells'] = [tile]
        changed = True
    seen = set()
    fresh = []
    nodes = [(tree, 'x')]
    while nodes:
        node, axis = nodes.pop()
        if type(node.get('id')) is int and node['id'] not in seen:
            seen.add(node['id'])
        else:
            fresh.append(node)
        if 'cells' not in node:
            continue
        cells = node['cells']
        if not isinstance(cells, list):
            cells = node['cells'] = list(cells) if isinstance(cells, tuple) else []
            changed = True
        if not cells:
            cells.append({})
            changed = True
        if node.get('axis') not in AXES:
            node['axis'] = axis
            changed = True
        other = 'y' if node['axis'] == 'x' else 'x'
        for at, cell in enumerate(cells):
            if not isinstance(cell, dict):
                cell = cells[at] = {}
                changed = True
            nodes.append((cell, other))
    spare = max(seen, default=-1)
    for node in fresh:
        spare += 1
        node['id'] = spare
    return changed or bool(fresh)


def split(tree, parent, index, axis, at, span, before):
    """Cut the tile `parent['cells'][index]`, `span` long on `axis`, at `at` from its near edge.
    The new tile is a copy with an id of its own, before the old one or after it. Returns the
    split that holds the new divider and that divider's index among its edges."""
    old = parent['cells'][index]
    spare = top(tree) + 1
    new = dict(old, id=spare)
    pair = [old, new]
    if before:
        pair = [new, old]
    shares = [at, span - at]
    if AXES[parent['axis']] == axis:
        parent['cells'][index:index + 1] = pair
        parent['sizes'][index:index + 1] = shares
        return parent, index + 1
    inner = {'id': spare + 1, 'axis': 'xy'[axis], 'cells': pair, 'sizes': shares}
    parent['cells'][index] = inner
    return inner, 1


def join(tree, parent, gone, kept):
    """Remove the tile at `gone`; its neighbour at `kept` takes the room."""
    parent['sizes'][kept] += parent['sizes'][gone]
    del parent['cells'][gone]
    del parent['sizes'][gone]
    tidy(tree)


def tidy(node):
    """Restore the shape after an edit: a split left with one cell becomes that cell, and a split
    inside a split of the same axis becomes its cells."""
    cells = node['cells']
    sizes = node['sizes']
    at = 0
    while at < len(cells):
        cell = cells[at]
        if 'cells' not in cell:
            at += 1
            continue
        tidy(cell)
        if len(cell['cells']) == 1:
            cells[at] = cell['cells'][0]            # looked at again: it may be a split of this axis
        elif cell['axis'] == node['axis']:
            scale = sizes[at] / max(sum(cell['sizes']), 1.0)
            cells[at:at + 1] = cell['cells']
            sizes[at:at + 1] = [size * scale for size in cell['sizes']]
        else:
            at += 1
    if len(cells) == 1 and 'cells' in cells[0]:     # the root keeps its dict and id
        only = cells[0]
        node['axis'] = only['axis']
        node['cells'] = only['cells']
        node['sizes'] = only['sizes']


# --- the gesture ----------------------------------------------------------------
class Hand(dict):
    """One corner gesture for the tree. Read the live cells so a divider can move without
    running this view. Keep the tile id through a cut, even when its layout changes."""

    minimum = MINS
    hot = None
    owner = None

    def place(self, layout, index, clip):
        """Use the same owner-relative edges that place the content. Include its optional bar."""
        if layout._header:
            if index == 0:
                return
            layout, index = layout._parent
            left, top, right, bottom = clip
            clip = left, top - HEAD, right, bottom
        self.cells[layout.keys[index]] = clip

    def hit(self, x, y):
        for tile, (left, top, right, bottom) in self.cells.items():
            if left <= x < right and top <= y < bottom:
                west, east = x < left + GRIP, x >= right - GRIP
                north = y < top + GRIP
                if (north and (west or east)) or (east and y >= bottom - GRIP):
                    self.hot = tile, west, north
                    return True
                break
        return False

    def sample(self, x, y, down):
        """Return true when the tree itself needs to run."""
        if 'tile' not in self:
            if down:
                tile, west, north = self.hot
                self.update(tile=tile, on_left=west, on_top=north, sx=x, sy=y, x=x, y=y)
            return False
        if self['tile'] not in self.cells:
            self.clear()
            return False
        wake = False
        if (x, y) != (self['x'], self['y']):
            ox, oy, _, _ = self.cells[self['tile']]
            self.update(x=x, y=y, ox=ox, oy=oy)
            wake = track(self)
        if not down:
            self['released'] = True
            return True
        return wake

    def paint(self, draw_list, dx, dy):
        gone = self.get('gone')
        for tile, (left, top, right, bottom) in self.cells.items():
            x, y = left + dx, top + dy
            right, bottom = right + dx, bottom + dy
            for _, west, north in CORNERS:
                a = x + INSET if west else right - INSET
                b = y + INSET if north else bottom - INSET
                colour = HOT if self.hot == (tile, west, north) else IDLE
                draw_list.add_triangle_filled(a, b, a + (MARK if west else -MARK), b,
                                              a, b + (MARK if north else -MARK), colour)
            if tile == gone:
                draw_list.add_rect_filled(x, y, right, bottom, GOING)
                draw_list.push_clip_rect(x, y, right, bottom, True)
                draw_list.add_text(x + 8., y + 28., TEXT, NOTE)
                draw_list.pop_clip_rect()


def local(hand):
    """The pointer in the cell of the tile the drag began in: from the cell's corner, gap included."""
    return hand['x'] - hand['ox'] + GAP, hand['y'] - hand['oy'] + GAP


def under(hand, axis, sizes, across):
    """Index of the cell the pointer is over, among cells `sizes` long on `axis` and `across` wide:
    the cell the drag began in, a neighbouring tile across the whole shared edge, or None."""
    index = hand['cell']
    point = local(hand)
    if not 0.0 <= point[1 - axis] <= across:
        return None
    along = point[axis]
    if 0.0 <= along <= sizes[index]:
        return index
    other = index - 1
    depth = -along
    if along > 0.0:
        other = index + 1
        depth = along - sizes[index]
    if not 0 <= other < len(sizes):
        return None
    if hand['leaves'][other] is None or depth > sizes[other]:
        return None
    return other


def begin(tree, parent, index, hand, layouts):
    """Decide what a drag from a corner is, once it went `REACH`: into the tile splits it, out of
    it over a neighbour starts a join. Returns whether the tree changed."""
    travel = (hand['x'] - hand['sx'], hand['y'] - hand['sy'])
    if max(abs(travel[0]), abs(travel[1])) < REACH:
        return False
    axis = 1
    if abs(travel[0]) >= abs(travel[1]):
        axis = 0
    layout = layouts[parent['id']]
    sizes = layout.sizes()
    across = layout.across
    before = (hand['on_left'], hand['on_top'])[axis]
    inward = (travel[axis] > 0.0) == before
    if not inward:
        leaves = [None if 'cells' in cell else cell['id'] for cell in parent['cells']]
        hand.update(cell=index, leaves=leaves)
        other = under(hand, layout.axis, sizes, across)
        if other is not None and other != index:
            hand.update(mode='join', layout=layout, other=leaves[other], gone=leaves[other])
        return False
    span = across
    if layout.axis == axis:
        span = sizes[index]
    low = MINS[axis]
    high = span - MINS[axis]
    if high < low:
        if not layout.wraps[axis]:
            return False                            # Fixed and filling axes currently need room for both minima.
        high = low                                  # a view that wraps grows by the new tile
    along = local(hand)[axis]
    at = min(max(along, low), high)
    holder, edge = split(tree, parent, index, axis, at, span, before)
    cell = edge - 1                                 # of the tile the drag began in, in the holder
    if before:
        cell = edge
    # `lag`: how far the pointer is from a divider the minimum held back. The divider waits for it.
    # No `layout` yet: the holder's is declared by the next run of `draw_tiles`.
    hand.update(mode='split', axis=axis, holder=holder['id'], edge=edge, cell=cell, before=before, lag=along - at)
    return True


def follow(hand):
    """Move the divider of a split to the pointer, through the layout's own solver. The divider is
    the near edge of the tile the drag began in when the new tile is before it, else its far edge."""
    layout = hand.get('layout')
    if layout is None:
        return                                      # the cut is not laid out yet
    axis = hand['axis']
    ahead = local(hand)[axis]
    if not hand['before']:
        ahead -= layout.sizes()[hand['cell']]
    if ahead * hand['lag'] > 0.0:
        return                                      # the pointer has not reached the divider yet
    hand['lag'] = 0.0
    if ahead != 0.0:
        layout.move(hand['edge'], ahead)


def aim(hand, axis, sizes, across):
    """Choose the tile a release would remove: the neighbour under the pointer, or the tile the
    drag began in once the pointer is back over it. None anywhere else."""
    at = under(hand, axis, sizes, across)
    if at is None:
        hand['gone'] = None
    elif at != hand['cell']:
        hand['other'] = hand['leaves'][at]
        hand['gone'] = hand['other']
    else:
        hand['gone'] = hand['tile']


def track(hand):
    """Wake the tree once the gesture is decided and on release. Moving a divider and
    changing the join preview only need the layout."""
    if hand.get('released', False):
        return True
    mode = hand.get('mode')
    if mode == 'split':
        follow(hand)
        return False
    if mode == 'join':
        layout = hand['layout']
        aim(hand, layout.axis, layout.sizes(), layout.across)
        return False
    travel = max(abs(hand['x'] - hand['sx']), abs(hand['y'] - hand['sy']))
    return travel >= REACH


def merge(tree, parent, index, hand):
    """Join on the release, if the two tiles are still neighbours. Returns whether the tree changed."""
    cells = parent['cells']
    for other in (index - 1, index + 1):
        if 0 <= other < len(cells) and cells[other]['id'] == hand['other'] and 'cells' not in cells[other]:
            if hand['gone'] == hand['tile']:
                join(tree, parent, index, other)
            else:
                join(tree, parent, other, index)
            return True
    return False


def steer(tree, hand, layouts, cache):
    """The part of the corner gesture that needs the tree: the cut, the join, the end. Runs when
    a grip woke `draw_tiles` (`track`). Returns whether the tree changed."""
    found = find(tree, hand['tile'])
    if found is None:
        hand.clear()
        return False
    parent, index = found
    mode = hand.get('mode')
    released = hand.get('released', False)
    edited = False
    if mode == 'split':
        hand['layout'] = layouts.get(hand['holder'])    # the grip moves its divider from now on
    elif mode == 'join':
        if released and hand['gone'] is not None:
            edited = merge(tree, parent, index, hand)
    elif not released:
        edited = begin(tree, parent, index, hand, layouts)
    if released:
        hand.clear()
    if edited:
        cache.wake_next(cache.current)              # the next frame draws the new tree
    return edited


# --- the views --------------------------------------------------------------------
@gui(listen=(), tint=TINT)
def blank(input_value: dict):
    """What a tile shows when `draw_tiles` is given no views."""


def title(view):
    """What the dropdown calls a view: its function's name without `draw_`, as words."""
    return view.__name__.removeprefix('draw_').replace('_', ' ').capitalize()


def chosen(tile, views):
    """The view the tile names in 'view'. The first one when it names none of them: a new tile,
    or a view that was renamed."""
    for view in views:
        if view.__name__ == tile.get('view'):
            return view
    return views[0]


@gui(listen=(), tint=BAR)
def _header(input_value, views=(), width=0., height=0.):
    room = width - 2.0 * (GRIP + GAP)
    return draw_dropdown(input_value, name='view', choices=views, label=title, left=GRIP + GAP,
                         top=max((height - row(1)) * .5, 0.), width=min(PICK, room))


def pane(tile, views, slot):
    """Keep the old pane's identity for saved state, without a retained parent or capture."""
    ids = slot.layout.manager.cache.identities
    ids.enter(ids.resolve(ids.renderer(f'{__name__}:pane'), key=tile['id'], keyed=True))
    success = False
    try:
        view = chosen(tile, views)
        picked = False
        if len(views) > 1:
            with slot:
                pair = rows(2, key=('header', tile['id']), sizes=(HEAD, None), fixed=(HEAD, None),
                            mins=(HEAD, MINS[1] - HEAD), padding=GAP)
                pair._header = True
                with pair[0]:
                    picked, view = _header(view, views=views)
                    if picked:
                        tile['view'] = view.__name__
                with pair[1]:
                    changed, _ = view(tile, name='tile')
        else:
            with slot:
                changed, _ = view(tile, name='tile')
        success = True
        return picked or changed
    finally:
        ids.leave(success)


def place(node, views, layouts):
    """Declare the layout of one split and the tiles in it. Fills `layouts` (split id: layout)
    and writes the split's `sizes` back.
    Returns whether the tree changed: a tile's view edited its dict, or the sizes are new.
    Asking the layout for its sizes is what runs `draw_tiles` once when a divider drag ends
    (`Layout.sizes`); during the drag only the resized tiles run."""
    axis = AXES[node['axis']]
    cells = node['cells']
    sizes = node.get('sizes')
    if not isinstance(sizes, (list, tuple)) or len(sizes) != len(cells):
        sizes = None                                # equal shares
    make = (columns, rows)[axis]
    keys = [cell['id'] for cell in cells]
    layout = make(keys, key=node['id'], sizes=sizes, mins=MINS[axis], padding=GAP)
    layouts[node['id']] = layout
    changed = False
    for cell, slot in zip(cells, layout):
        if 'cells' in cell:
            with slot:
                changed |= place(cell, views, layouts)
        else:
            changed |= pane(cell, views, slot)
    measured = layout.sizes()
    if measured != sizes:
        # A window resize can run the tree mid-drag. Reporting every intermediate
        # size would run it again to confirm the edit. Layout.sizes wakes it on release.
        drag = layout.manager.gesture
        if sizes is not None and drag and any(owner == layout.owner for _, _, owner in drag['targets'].values()):
            return changed
        node['sizes'] = measured
        changed = True
    return changed


@gui(listen=(), no_save=('hand',))
def draw_tiles(input_value: dict, views=(blank,), hand=None, draw_state=None, cache=None):
    """The tree of tiles over the whole view. `views` are the `@gui` views a tile can show, each
    given the tile's dict: keep them in a module constant, or pass one view bare. Returns (True, tree) when a tile was
    split or joined, another view was picked, a tile's view changed its dict, the sizes of a
    split are new, or `mend` completed the tree."""
    if hand is None:
        hand = Hand()
        draw_state.hand = hand
    if callable(views):
        views = (views,)
    elif not views:
        views = (blank,)
    # The layout commit places every leaf of this tree, including cached ones.
    hand.cells = {}
    hand.owner = cache.current
    cache.geometry.tiles[cache.current] = hand
    # Release before reading sizes so this very frame publishes the final split.
    if hand.get('released') and hand.get('mode') == 'split' and hand.get('layout') is not None:
        hand['layout'].finish()
    layouts = {}
    changed = mend(input_value)
    if place(input_value, views, layouts):
        changed = True
    if hand.get('tile') is not None and steer(input_value, hand, layouts, cache):
        changed = True
    return changed, input_value
