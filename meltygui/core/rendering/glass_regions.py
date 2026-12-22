"""Sample resolved window textures in place. Only a reader replays when its sources change."""
from array import array
from contextlib import contextmanager
from ctypes import string_at
from math import floor
from struct import pack

from OpenGL import GL as gl


class Regions:
    def __init__(self):
        self.map = 0
        self.readers = set()
        self.stack = []
        self.revision = None
        self.frames = {}

    def close(self):
        if self.map:
            gl.glDeleteTextures([self.map])
            self.map = 0

    @staticmethod
    def layers(gpu, lower):
        if len(lower) <= 12:
            return lower[::-1]
        # Keep the root and ten nearest windows as direct samples. One
        # spare target covers just the union bounds of the excess windows.
        middle = lower[1:-10]
        left = min(box[0] for _, _, box in middle)
        top = min(box[1] for _, _, box in middle)
        width = max(x + w for _, _, (x, y, w, h) in middle) - left
        height = max(y + h for _, _, (x, y, w, h) in middle) - top
        texture = gpu.target(0, width, height)
        gpu.begin_packet(0)
        indices = pack('6I', 0, 1, 2, 0, 2, 3)
        for _, source, (x, y, w, h) in middle:
            x, y = x - left, y - top
            clip = x, y, x + w, y + h
            points = ((x, y, 0, 1), (x+w, y, 1, 1), (x+w, y+h, 1, 0), (x, y+h, 0, 0))
            vertices = b''.join(pack('4fI', *point, 0xffffffff) for point in points)
            gpu.add_packet(0, vertices, indices, [(source, 6, clip, 0, 0)])
        gpu.render(0)
        return [*reversed(lower[-10:]), (0, texture, (left, top, width, height)), lower[0]]

    @contextmanager
    def bind(self, origin, layers):
        active = int(gl.glGetIntegerv(gl.GL_ACTIVE_TEXTURE))
        saved = []
        try:
            # Unit 0 draws the packet, 1 holds the local backdrop. The following
            # units describe only layers below this portal, nearest first.
            # The tag distinguishes the table from host textures of the same size.
            data = array('f', (*origin, len(layers), 0x474C53))
            for unit, (_, texture, box) in enumerate(layers, 3):
                data.extend(box)
                gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
                saved.append((unit, gl.GL_TEXTURE_2D, int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D)),
                              int(gl.glGetIntegerv(gl.GL_SAMPLER_BINDING))))
                gl.glBindSampler(unit, 0)
                gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
            gl.glActiveTexture(gl.GL_TEXTURE2)
            saved.append((2, gl.GL_TEXTURE_1D, int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_1D)),
                          int(gl.glGetIntegerv(gl.GL_SAMPLER_BINDING))))
            gl.glBindSampler(2, 0)
            if not self.map:
                self.map = int(gl.glGenTextures(1))
                gl.glBindTexture(gl.GL_TEXTURE_1D, self.map)
                gl.glTexParameteri(gl.GL_TEXTURE_1D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
                gl.glTexImage1D(gl.GL_TEXTURE_1D, 0, gl.GL_RGBA32F, 13, 0, gl.GL_RGBA, gl.GL_FLOAT, None)
            gl.glBindTexture(gl.GL_TEXTURE_1D, self.map)
            gl.glTexSubImage1D(gl.GL_TEXTURE_1D, 0, 0, len(layers) + 1, gl.GL_RGBA, gl.GL_FLOAT, data.tobytes())
            yield
        finally:
            for unit, target, texture, sampler in saved:
                gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
                gl.glBindTexture(target, texture)
                gl.glBindSampler(unit, sampler)
            gl.glActiveTexture(active)

    def frame(self, cache, node, width, height, title):
        """Reuse the presentation drawing at a local origin. A move only shifts its box."""
        import meltygui_imgui as imgui
        gpu = cache.gpu
        target = (1 << 63) | node
        size = width, height, title, cache.bakes
        if self.frames.get(node) != size:
            with cache.capture_frame():
                capture = imgui.DrawCapture(f'glass-frame-{node}')
                try:
                    capture.begin(width + 5, height + 5)
                    try:
                        cache._window_frame(imgui.get_window_draw_list(), 0, 0, width, height, title)
                    finally:
                        capture.end()
                    gpu.target(target, width + 5, height + 5)
                    gpu.begin_packet(target)
                    for dl in capture.draw_lists:
                        commands = []
                        offset = 0
                        for cmd in dl.commands:
                            commands.append((int(cmd.texture_id), cmd.elem_count, tuple(cmd.clip_rect), offset, 0))
                            offset += cmd.elem_count
                        gpu.add_packet(target, string_at(dl.vtx_buffer_data, dl.vtx_buffer_size * 20),
                                       string_at(dl.idx_buffer_data, dl.idx_buffer_size * 4), commands)
                    gpu.render(target)
                finally:
                    capture.close()
            self.frames[node] = size
        return target, gpu.texture(target)

    def release_frames(self, gpu, keep):
        for node in self.frames.keys() - keep:
            gpu.remove((1 << 63) | node)
            del self.frames[node]

    def compose(self, cache):
        graph, gpu = cache.graph, cache.gpu
        readers = set()
        if cache._auto_cache:
            for node in cache.levels.glass:
                while node and not graph.is_portal(node):
                    node = graph.parent(node)
                if node:
                    readers.add(node)

        for node in self.readers - readers:
            if node in cache.backgrounds:
                graph.request_composition(node)
        if not readers:
            if self.readers and gpu.texture(0) is not None:
                gpu.remove(0)
            self.readers.clear()
            self.release_frames(gpu, set())
            self.stack.clear()
            return graph.compose(gpu, cache.backgrounds, cache.stack)

        dirty = set(graph.composition_order())
        revision = graph.visibility_revision(), cache.origin
        if not dirty and readers == self.readers and self.revision == revision:
            return []
        waiting = list(readers)
        touched = graph.compose(gpu, cache.backgrounds, [*cache.stack, *waiting])
        roots = [n for n in sorted(cache.root_ids) if not graph.is_portal(n)]
        lower, frames = [], set()
        changed = False
        for node in [*roots, *graph.windows()]:
            x, y = cache._position(node)
            x += cache.origin[0]
            y += cache.origin[1]
            w, h = graph.rect(node)[2:]
            title = cache.title_height(node) if graph.is_portal(node) else 0
            top = floor(y - title + .5)
            x, y, right, bottom = (floor(v + .5) for v in (x, y, x + w, y + h))
            decorated = title and len(waiting) > int(node in readers)
            index = len(lower) + bool(decorated)
            layer = node, gpu.texture(node), (x, y, right - x, bottom - y)
            changed |= node in dirty or index >= len(self.stack) or layer != self.stack[index]
            if node in readers:
                waiting.remove(node)
                # An arbitrary q can land outside the window. Restrict at each
                # sample, never assume a blur halo bounds all possible offsets.
                if changed or node not in self.readers:
                    graph.request_composition(node)
                    with self.bind((x, y), self.layers(gpu, lower)):
                        touched.extend(graph.compose(gpu, cache.backgrounds, [*cache.stack, *waiting]))
                    changed = True
            if decorated:
                frames.add(node)
                target, texture = self.frame(cache, node, right - x, bottom - top, title)
                decoration = target, texture, (x, top, right - x + 5, bottom - top + 5)
                changed |= len(lower) >= len(self.stack) or decoration != self.stack[len(lower)]
                lower.append(decoration)
            lower.append(layer)
        if len(lower) <= 13 and gpu.texture(0) is not None:
            gpu.remove(0)
        self.release_frames(gpu, frames)
        self.readers, self.stack, self.revision = readers, lower, revision
        return touched
