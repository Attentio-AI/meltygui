"""Experiment (glass-replay): a floating window whose effect reads `behind` sees the live app under it.

A `melty_window=True` view is a pass of its own, so `behind` held only its own pixels. Two ways
to give it the layers under it (the root, then the windows below it in stacking order):

- `quads` (the default): the window's packet begins with one image
  quad per layer, drawn into its pass by the raster's retained replay (shared_replay.rs:
  `expand`), moved in place with `place_child`. Tradeoff: `behind` reads the window's own pass, so
  it stops at the window's rectangle. A sample past it is the pixel at the edge: a lens that
  looks 300 px to its left from a 280 px window does not see a window that lies there. The
  window's texture is also an opaque copy of what is under it.
- `native` (MELTY_GLASS_UNDERLAY=native, and a raster built with `underlay`): the raster composes
  the layers into a texture of the window's own, larger than it by a margin that reaches the
  root's edges up to `REACH` pixels (texture.rs: `compose_under`), and `behind` reads it under
  what the window drew (effect.py: `GIVEN`). The window's texture holds only its own pixels, no
  body runs for a move, and nested views read the same backdrop. Only retained window content
  is sampled. Host-drawn titles and dividers are absent. Build with tools/build_gui_prototype.py
  and run tests/test_glass_underlay.py to check both paths.

Both read real pixels in the pass's linear half-float format, with any GLSL and no readback. A
move, a resize or a redraw of a layer below replays the window's pass, bottom-up after the
ordinary composition (`compose`).

Levers: MELTY_GLASS_UNDERLAY=0 (or `MODE = None`) is the original isolated window, and so is
`Toggles.Rust.auto_cache = False`. `Underlay.renders` counts the extra window passes.
"""
import math
import os

MODE = {'0': None, 'native': 'native'}.get(os.environ.get('MELTY_GLASS_UNDERLAY', ''), 'quads')
REACH = 512     # the raster's own ceiling (texture.rs: `underlay`)
NONE = (0., 0., 0., 0.)


def snap(x, y, w, h):
    """Where an image is presented (retained_gui_prototype.py: `_draw_image`)."""
    return tuple(math.floor(v + .5) for v in (x, y, x + w, y + h))


class Underlay:
    def __init__(self, owner):
        self.owner = owner
        self.captured = {}      # window -> the layers its packet holds a quad of, in drawing order
        self.applied = {}       # window -> the placements last written into its packet
        self.asked = set()      # windows whose body this flush already ran for a stale packet
        self.native = set()     # windows the raster holds layers for
        self.renders = 0

    def mode(self):
        """None, 'quads' or 'native': what the levers and the raster that is loaded allow."""
        owner = self.owner
        if MODE is None or not owner._toggles.Rust.auto_cache:
            return None
        return MODE if MODE == 'quads' or hasattr(owner.gpu, 'underlay') else 'quads'

    def active(self):
        return self.mode() == 'quads'

    def roots(self):
        owner = self.owner
        return [node for node in sorted(owner.root_ids) if not owner.graph.is_portal(node)]

    def readers(self, windows):
        owner = self.owner
        glass = owner.levels.glass
        return [node for node in windows if node in glass and node in owner.backgrounds]

    def begin(self, scope):
        """A window's body is about to draw: the layers under it come first in its draw list."""
        owner, node = self.owner, scope.node
        if not self.active() or node not in owner.levels.glass or owner.gpu is None:
            self.captured.pop(node, None)
            return
        self.applied.pop(node, None)
        dl = owner.imgui.get_window_draw_list()
        layers = []
        for layer in self.roots() + [other for other in owner.graph.windows() if other != node]:
            image = owner.gpu.image(layer)
            if image is None:
                continue
            texture, w, h = image
            dl.add_image(texture, (0, 0), (w, h), (0, 1), (1, 0))     # placed by `compose`
            layers.append(layer)
        self.captured[node] = tuple(layers)

    def below(self, node, windows):
        gpu = self.owner.gpu
        layers = self.roots() + windows[:windows.index(node)]
        return [layer for layer in layers if gpu.image(layer) is not None]

    def stale(self):
        """Run again the windows whose packet does not hold the layers now under them, in order."""
        owner = self.owner
        if owner.gpu is None or not (self.captured or owner.levels.glass):
            return False
        graph = owner.graph
        if not self.active():
            late = [node for node in self.captured if node not in self.asked]
        else:
            windows = graph.windows()
            late = []
            for node in self.readers(windows):
                needed = self.below(node, windows)
                held = self.captured.get(node, ())
                if [layer for layer in held if layer in needed] != needed and node not in self.asked:
                    late.append(node)
        for node in late:
            self.asked.add(node)
            graph.invalidate_node(node)
        return bool(late)

    def compose(self):
        """The ordinary composition, then each reading window bottom-up over what is under it now."""
        self.asked.clear()
        if self.mode() == 'native' or self.native:
            return self.compose_native()
        return self.compose_quads()

    def compose_native(self):
        owner = self.owner
        graph, gpu, backgrounds, stack = owner.graph, owner.gpu, owner.backgrounds, list(owner.stack)
        windows = graph.windows() if self.mode() == 'native' and owner.levels.glass else []
        # A nested lens replays in its containing window's pass.
        portals = {graph.portal_owner(node) for node in owner.levels.glass} if windows else set()
        readers = [node for node in windows if node in portals and node in backgrounds and node not in stack]
        for node in self.native.difference(readers):            # no longer read, or the lever went off
            if node not in stack:
                gpu.underlay(node)
                graph.request_composition(node)
                self.native.discard(node)
                self.applied.pop(node, None)
        if not readers:
            return graph.compose(gpu, backgrounds, stack)
        pending = set(graph.composition_order())
        touched = graph.compose(gpu, backgrounds, stack + readers)
        changed = pending.difference(readers)
        rects = {node: snap(*graph.rect(node)) for node in self.roots()}
        for node in windows:
            x, y = owner._position(node)
            _, _, w, h = graph.rect(node)
            left, top, right, bottom = rects[node] = snap(x, y, w, h)
            if node not in readers:
                continue
            want, redraw = [], node in pending
            below = self.below(node, windows)
            # As far as the root goes on each side, so a body can read any of it.
            margin = 0
            for root in self.roots():
                l, t, r, b = rects[root]
                margin = max(margin, left - l, top - t, r - right, b - bottom)
            margin = int(min(margin, REACH))
            for layer in below:
                l, t, r, b = rects[layer]
                clip = (max(l, left - margin) - left, max(t, top - margin) - top,
                        min(r, right + margin) - left, min(b, bottom + margin) - top)
                if clip[2] > clip[0] and clip[3] > clip[1]:
                    want.append((layer, l - left, t - top, clip))
                    redraw = redraw or layer in changed
            want = (margin, want)
            if want != self.applied.get(node):
                gpu.underlay(node, margin, want[1])
                self.applied[node] = want
                self.native.add(node)
                redraw = True
            if redraw:
                graph.request_composition(node)
                graph.compose(gpu, backgrounds, stack + [other for other in readers if other != node])
                changed.add(node)
                self.renders += 1
        return touched

    def compose_quads(self):
        owner = self.owner
        graph, gpu, backgrounds, stack = owner.graph, owner.gpu, owner.backgrounds, list(owner.stack)
        windows = graph.windows() if self.active() and owner.levels.glass else ()
        readers = [node for node in self.readers(windows) if node not in stack and node in self.captured]
        if not readers:
            return graph.compose(gpu, backgrounds, stack)
        pending = set(graph.composition_order())
        touched = graph.compose(gpu, backgrounds, stack + readers)
        changed = pending.difference(readers)
        rects = {node: snap(*graph.rect(node)) for node in self.roots()}
        for node in windows:
            x, y = owner._position(node)
            _, _, w, h = graph.rect(node)
            left, top, right, bottom = rects[node] = snap(x, y, w, h)
            if node not in readers:
                continue
            under = set(self.below(node, windows))
            want, redraw = [], node in pending
            for layer in self.captured[node]:
                l, t, r, b = rects.get(layer, NONE)
                clip = (max(l, left) - left, max(t, top) - top, min(r, right) - left, min(b, bottom) - top)
                if layer not in under or clip[2] <= clip[0] or clip[3] <= clip[1]:
                    want.append((layer, NONE, NONE))
                    continue
                want.append((layer, (l - left, t - top, r - l, b - t), clip))
                redraw = redraw or layer in changed
            want = tuple(want)
            if want != self.applied.get(node):
                for layer, rect, clip in want:
                    gpu.place_child(node, layer, rect, clip)
                self.applied[node] = want
                redraw = True
            if redraw:
                graph.request_composition(node)
                graph.compose(gpu, backgrounds, stack + [other for other in readers if other != node])
                changed.add(node)
                self.renders += 1
        return touched
