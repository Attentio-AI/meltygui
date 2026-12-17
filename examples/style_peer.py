"""One interactive surface, drawn by its own Python and ImGui binding.

The window process never waits for the other engine. One linear RGBA16F buffer
passes between the render threads. Acknowledge it after the upload so a drag
can replace pending settings without overwriting a frame still being used.
"""
import ctypes
import mmap
import os
import pickle
import queue
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from meltygui import gui, imgui
from meltygui.core.rendering.gui_readers import Readers

ROOT = Path(__file__).resolve().parents[1]
RUNTIMES = {
    "r2b": ROOT,
    "essential": ROOT.parent / "meltygui-essential",
    "flow": ROOT.parent / "meltygui-style-layer-flow-essential"
}
PIXELS = 8192 * 8192 * 8  # Sparse upper bound of one Melty view.


# Match the host's actual ImGui metrics, including scale-dependent spacing.
METRICS = ("item_spacing", "frame_padding", "item_inner_spacing", "window_padding", "frame_rounding",
           "scrollbar_size", "scrollbar_rounding", "grab_min_size", "indent_spacing")


def metrics():
    style = imgui.get_style()
    values = {}
    for name in METRICS:
        value = getattr(style, name)
        values[name] = value if isinstance(value, (float, int)) else tuple(value)
    return values


def pointer(buffer):
    return ctypes.c_void_p(ctypes.addressof(ctypes.c_char.from_buffer(buffer)))


class Peer:
    def __init__(self, role):
        self.last = self.sent = self.frame = self.size = None
        self.error = ""
        self.texture = 0
        self.shown = None
        self.source = None
        self.ignore_press = False
        self.readers = Readers()
        self.outbox = queue.SimpleQueue()
        self.closed = False
        self.sock, child = socket.socketpair()
        fd = os.memfd_create("essential-preview")
        try:
            os.ftruncate(fd, PIXELS)
            self.memory = mmap.mmap(fd, PIXELS)
            os.set_inheritable(fd, True)
            engine = role.removesuffix("-live")
            python = sys.executable if engine == "r2b" else str(RUNTIMES[engine] / ".venv/bin/python")
            self.process = subprocess.Popen(
                [python, "-B", "-u", str(ROOT / "examples/style_compare.py"), role, str(fd)],
                stdin=child, close_fds=False)
        finally:
            os.close(fd)
            child.close()
        threading.Thread(target=self.write, daemon=True).start()
        threading.Thread(target=self.read, daemon=True).start()

    def write(self):
        try:
            while (packet := self.outbox.get()) is not None:
                self.sock.sendall(packet)
        except OSError:
            return

    def send(self, kind, value=None):
        if not self.closed and not self.error:
            self.outbox.put(pickle.dumps((kind, value), protocol=5))

    def read(self):
        try:
            with self.sock.makefile("rb") as stream:
                while not self.closed:
                    result = pickle.load(stream)
                    if isinstance(result, str):
                        self.error = result
                        break
                    self.frame = result
                    self.readers.wake()
        except (OSError, EOFError):
            self.error = "Preview closed. See the launch log."
        finally:
            if not self.closed:
                self.readers.wake()

    def upload(self):
        from OpenGL import GL as gl
        if self.frame is None:
            return
        w, h, revision = self.frame
        self.frame = None
        if not self.texture:
            self.texture = int(gl.glGenTextures(1))
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.texture)
        if self.size != (w, h):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA16F, w, h, 0, gl.GL_RGBA, gl.GL_HALF_FLOAT, None)
            self.size = w, h
        gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, w, h, gl.GL_RGBA, gl.GL_HALF_FLOAT, pointer(self.memory))
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        self.shown = revision
        self.send("shown")

    def close(self):
        from OpenGL import GL as gl
        self.closed = True
        self.outbox.put(None)
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()
        self.memory.close()
        if self.texture:
            gl.glDeleteTextures([self.texture])
        threading.Thread(target=self.process.wait, daemon=True).start()


@gui(no_save=("peer",))
def remote(input_value: int, role: str, state, peer=None, width=0.0, height=0.0, cache=None, event=None, draw_state=None):
    if peer is None or peer.closed:
        draw_state.peer = peer = Peer(role)
        cache.on_retire(cache.current, peer.close)
    peer.readers.note()
    peer.upload()
    size = min(8192, max(1, round(width))), min(8192, max(1, round(height)))
    if peer.sent != (input_value, size):
        peer.sent = input_value, size
        peer.send("state", (input_value, size, state.snapshot(peer.source), metrics()))
        peer.source = state.python
    buttons = event.is_left_mouse_held(), event.is_right_mouse_held(), event.is_middle_mouse_held()
    if not any(buttons):
        peer.ignore_press = False
    elif peer.last is None or not any(peer.last[1]):
        # A click on an outgoing tab must never launch a task in the next one.
        peer.ignore_press |= peer.shown != input_value or peer.size != size
    if peer.ignore_press:
        buttons = False, False, False
    event.left_mouse_drag()
    event.right_mouse_drag()
    event.middle_mouse_drag()
    event.mouse_moved()
    position = (event.x, event.y) if event.is_hovered() or any(buttons) else (-1, -1)
    wheel = event.mouse_wheel(), event.mouse_wheel_horizontal()
    keys, typed = event.keys(), event.text()
    sample = position, buttons, (event.ctrl, event.shift, event.alt)
    if sample != peer.last or any(wheel) or keys or typed:
        peer.send("input", (sample, wheel, keys, typed))
        peer.last = sample
    if peer.error:
        imgui.text_wrapped(peer.error)
    elif peer.texture:
        imgui.get_window_draw_list().add_image(peer.texture, (0, 0), peer.size, (0, 1), (1, 0))
    else:
        imgui.text("Loading Entry Points..." if role.endswith("-live") else "Loading preview...")


def serve(fd, session, apply, view):
    """Drive this engine's retained renderer from the owning window's events."""
    from OpenGL import GL as gl

    from meltygui.core.graphics import scene_target
    from meltygui.core.graphics.overlay_renderer import SplitOverlayRenderer
    from meltygui.core.melty import Melty
    from meltygui.core.rendering.gui_prototype import _window
    from meltygui.core.rendering.gui_window_prototype import _GuiWindow
    from meltygui.core.runtime import app, app_save, app_session
    from meltygui.core.windowing import glfw_utils
    from meltygui.core.windowing import window_api as glfw
    from meltygui.core.windowing.surface_frame import root_background

    memory = mmap.mmap(fd, PIXELS)
    os.close(fd)
    sock = socket.socket(fileno=0)
    sock.set_inheritable(False)
    app.boot(session)
    app._wait_imports()
    app._init_melty()
    io = imgui.get_io()
    renderer = SplitOverlayRenderer(Melty.glfw_window, attach_callbacks=False)
    renderer.tint = None
    host = _GuiWindow(state_registry=Melty.draw_state_registry)
    cache = host.cache
    cache.melty_colors()
    wake = glfw_utils._needs_render
    cache.request_frame = wake.set
    inbox = queue.SimpleQueue()
    available = threading.Event()
    available.set()
    stopped = threading.Event()

    def read():
        try:
            with sock.makefile("rb") as stream:
                while True:
                    kind, value = pickle.load(stream)
                    if kind == "shown":
                        available.set()
                    else:
                        inbox.put((kind, value))
                        wake.set()
        except (OSError, EOFError):
            stopped.set()
            wake.set()
            available.set()

    threading.Thread(target=read, daemon=True).start()
    revision, size = None, None
    previous_keys = []
    then = time.monotonic()
    token = _window.set(host)
    try:
        while not stopped.is_set():
            wake.wait()
            available.wait()
            if stopped.is_set():
                break
            wake.clear()
            glfw.poll_events()
            glfw_utils.drain_wakes()
            for key in previous_keys:
                io.keys_down[key] = False
            previous_keys.clear()
            packet = None
            while not inbox.empty():
                kind, data = inbox.get()
                if kind == "input":
                    packet = data
                    break
                revision, size, state, layout = data
                for attr, value in layout.items():
                    setattr(imgui.get_style(), attr, value)
                apply(state)
            if not inbox.empty():
                wake.set()
            if size is None:
                continue
            w, h = size
            io.display_size = size
            io.display_fb_scale = (1, 1)
            now = time.monotonic()
            io.delta_time, then = min(0.1, max(0.0001, now - then)), now
            if packet:
                (position, buttons, mods), wheel, keys, text = packet
                io.mouse_pos = position
                for i, down in enumerate(buttons):
                    io.mouse_down[i] = down
                io.key_ctrl, io.key_shift, io.key_alt = mods
                io.mouse_wheel, io.mouse_wheel_horizontal = wheel
                for key, flags in keys:
                    cache.imgui_input.key(key, flags)
                    if 0 <= key < len(io.keys_down):
                        io.keys_down[key] = True
                        previous_keys.append(key)
                for ch in text:
                    io.add_input_character(ord(ch))
                    cache.imgui_input.character(ord(ch))
            Melty.apply_ui_scale(renderer)
            host.native.begin_frame(scope=("compare", session), width=w, cache=cache)
            imgui.new_frame()
            imgui.set_next_window_position(0, 0)
            imgui.set_next_window_size(w, h)
            imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
            imgui.begin("preview", flags=imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_BACKGROUND |
                        imgui.WINDOW_NO_SCROLLBAR | imgui.WINDOW_NO_SAVED_SETTINGS | imgui.WINDOW_NO_RESIZE)
            imgui.pop_style_var()
            root_background(renderer, w, h, 0.0)
            if not cache.process_host_input(resizing=size != host.size):
                cache.flush()
            host.size = size
            with cache.frame():
                view(revision, width=w, height=h, left=0, top=0)
            cache.flush()
            cache.present((0, 0))
            host.native.end_frame()
            imgui.end()
            renderer.begin_frame_split()
            imgui.render()
            Melty.font_mgr.dispatch()
            if Melty.font_mgr.waiting():
                wake.set()
            else:
                Melty.font_mgr.booting = False
            scene_target.begin(w, h)
            gl.glClearColor(0.005, 0.006, 0.009, 1.0)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)
            renderer.render(imgui.get_draw_data())
            gl.glReadPixels(0, 0, w, h, gl.GL_RGBA, gl.GL_HALF_FLOAT, pointer(memory))
            available.clear()
            try:
                sock.sendall(pickle.dumps((w, h, revision)))
            except (BrokenPipeError, ConnectionResetError):
                break
    finally:
        _window.reset(token)
        host.close()
        app_session.save(app._state["session"], session)
        app_save.write()
        scene_target.shutdown()
        renderer.shutdown()
        memory.close()
        sock.close()
        glfw.terminate()
