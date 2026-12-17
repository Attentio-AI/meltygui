"""Window input backends: ImGuiBackend reads Dear ImGui's IO state, GlfwQueueBackend
queues GLFW callbacks so no press, release or keystroke is lost between frames.
Both feed InputHandler (input_handler.py)."""

from __future__ import annotations
from typing import TYPE_CHECKING
import time

import meltygui.core.windowing.window_api as glfw


try:
    import meltygui_imgui as imgui

    HAS_IMGUI = True
except ImportError:
    HAS_IMGUI = False
    imgui = None

if TYPE_CHECKING:
    from meltygui.core.input.input_handler import InputHandler

# Bare modifiers never count as "typing" for Melody._keys_down / typing_hold.
_MODIFIER_KEYS = {glfw.KEY_LEFT_SHIFT, glfw.KEY_RIGHT_SHIFT,
                  glfw.KEY_LEFT_CONTROL, glfw.KEY_RIGHT_CONTROL,
                  glfw.KEY_LEFT_ALT, glfw.KEY_RIGHT_ALT,
                  glfw.KEY_LEFT_SUPER, glfw.KEY_RIGHT_SUPER,
                  glfw.KEY_CAPS_LOCK, glfw.KEY_NUM_LOCK}


# =============================================================================
# ImGui Backend (State-Based)
# =============================================================================

class ImGuiBackend:
    """
    Backend that reads Dear ImGui's IO state.

    ImGui maintains input state rather than emitting events, so this backend
    tracks state changes between frames and generates corresponding events.

    Usage:
        handler = InputHandler()
        backend = ImGuiBackend(handler)

        while running:
            imgui.new_frame()  # ImGui updates IO state here

            handler.begin_frame()
            handler.register_hovered(...)

            backend.pump()  # Read IO state, generate events

            events = handler.process_frame()

            # ... render imgui ...
            imgui.render()
    """

    # ImGui mouse button indices
    MOUSE_BUTTONS = {
        0: "left_mouse",
        1: "right_mouse",
        2: "middle_mouse",
        3: "mouse_4",
        4: "mouse_5",
    }

    # ImGui key indices (imgui.KEY_*)
    # This mapping covers common keys; extend as needed
    KEY_NAMES = {
        glfw.KEY_TAB: "tab",
        glfw.KEY_LEFT: "left",
        glfw.KEY_RIGHT: "right",
        glfw.KEY_UP: "up",
        glfw.KEY_DOWN: "down",
        glfw.KEY_PAGE_UP: "page_up",
        glfw.KEY_PAGE_DOWN: "page_down",
        glfw.KEY_HOME: "home",
        glfw.KEY_END: "end",
        glfw.KEY_INSERT: "insert",
        glfw.KEY_DELETE: "delete",
        glfw.KEY_BACKSPACE: "backspace",
        glfw.KEY_SPACE: "space",
        glfw.KEY_ENTER: "enter",
        glfw.KEY_ESCAPE: "escape",
        glfw.KEY_A: "a",
        glfw.KEY_B: "b",
        glfw.KEY_C: "c",
        glfw.KEY_V: "v",
        glfw.KEY_F: "f",
        glfw.KEY_X: "x",
        glfw.KEY_Y: "y",
        glfw.KEY_S: "s",
        glfw.KEY_Z: "z",
        glfw.KEY_SLASH: "slash",
        # -/= - draw_text's scope-fold shortcuts (Ctrl[+Shift]+Minus/Equal)
        # subscribe to these; Ctrl+Equal doubles as "Ctrl+Plus" (plus IS
        # shift+equal, so the shifted variant arrives as ctrl_shift_equal).
        glfw.KEY_MINUS: "minus",
        glfw.KEY_EQUAL: "equal",
        # Arrows - navigation undo/redo (Ctrl+Shift+Left/Right) subscribes to
        # these; the text editor keeps reading its arrows from frame_key_events.
        glfw.KEY_LEFT: "left_arrow",
        glfw.KEY_RIGHT: "right_arrow",
        # Main-row digits - Ctrl+Shift+3 (region screenshot) subscribes via
        # on_action("ctrl_shift_3")"); numeric keys feed as "key_<code>".
        glfw.KEY_0: "0", glfw.KEY_1: "1", glfw.KEY_2: "2", glfw.KEY_3: "3",
        glfw.KEY_4: "4", glfw.KEY_5: "5", glfw.KEY_6: "6", glfw.KEY_7: "7",
        glfw.KEY_8: "8", glfw.KEY_9: "9",
        # Numpad - Blender-style viewport hotkeys (voxel views) live on these.
        glfw.KEY_KP_0: "kp_0",
        glfw.KEY_KP_1: "kp_1",
        glfw.KEY_KP_2: "kp_2",
        glfw.KEY_KP_3: "kp_3",
        glfw.KEY_KP_4: "kp_4",
        glfw.KEY_KP_5: "kp_5",
        glfw.KEY_KP_6: "kp_6",
        glfw.KEY_KP_7: "kp_7",
        glfw.KEY_KP_8: "kp_8",
        glfw.KEY_KP_9: "kp_9",
        glfw.KEY_KP_DECIMAL: "kp_decimal",
        glfw.KEY_KP_DIVIDE: "kp_divide",
        glfw.KEY_KP_MULTIPLY: "kp_multiply",
        glfw.KEY_KP_SUBTRACT: "kp_subtract",
        glfw.KEY_KP_ADD: "kp_add",
        glfw.KEY_KP_ENTER: "kp_enter",
    } if HAS_IMGUI else {}

    def __init__(self, handler: InputHandler):
        if not HAS_IMGUI:
            raise ImportError("pip install imgui[glfw]  # or imgui[sdl2], pyimgui")

        self.handler = handler

        # Previous frame state for change detection
        self._prev_mouse_pos = (0.0, 0.0)
        self._prev_mouse_down = [False] * 5
        self._prev_keys_down: set[int] = set()
        self._prev_scroll = (0.0, 0.0)

    def pump(self):

        """
        Read ImGui IO state and generate events for state changes.
        Call once per frame after imgui.new_frame().
        """
        io = imgui.get_io()
        t = time.perf_counter()

        # --- Mouse Position ---
        mx, my = io.mouse_pos
        px, py = self._prev_mouse_pos

        if (mx, my) != (px, py) and mx >= 0 and my >= 0:
            dx, dy = mx - px, my - py
            self.handler.feed_move(mx, my, dx, dy, t)

        self._prev_mouse_pos = (mx, my)

        # --- Mouse Buttons ---
        for i in range(5):
            input_id = self.MOUSE_BUTTONS.get(i, f"mouse_{i}")
            is_down = io.mouse_down[i]
            was_down = self._prev_mouse_down[i]

            if is_down and not was_down:
                self.handler.feed_down(input_id, mx, my, t)
            elif not is_down and was_down:
                self.handler.feed_up(input_id, mx, my, t)

            self._prev_mouse_down[i] = is_down

        # --- Mouse Wheel ---
        wheel_x = io.mouse_wheel_horizontal
        wheel_y = io.mouse_wheel

        if wheel_y != 0:
            self.handler.feed_change("scroll_y", wheel_y, t)
        if wheel_x != 0:
            self.handler.feed_change("scroll_x", wheel_x, t)

        # --- Keyboard ---
        current_keys: set[int] = set()

        for key_index, key_name in self.KEY_NAMES.items():
            if io.keys_down[key_index]:
                current_keys.add(key_index)

        # Keys pressed this frame
        for key_index in current_keys - self._prev_keys_down:
            key_name = self.KEY_NAMES.get(key_index, f"key_{key_index}")
            self.handler.feed_down(key_name, mx, my, t)

        # Keys released this frame
        for key_index in self._prev_keys_down - current_keys:
            key_name = self.KEY_NAMES.get(key_index, f"key_{key_index}")
            self.handler.feed_up(key_name, mx, my, t)

        self._prev_keys_down = current_keys

        # --- Modifiers ---
        self.handler.set_modifiers(
            shift=io.key_shift,
            ctrl=io.key_ctrl,
            alt=io.key_alt,
            meta=io.key_super,
        )

    @property
    def allow_hovering(self) -> bool:
        """True if ImGui allows hovering (not blocking input)."""
        return not imgui.is_window_hovered()


# =============================================================================
# GLFW Callback Backend (event-queued, frame-rate independent)
# =============================================================================

# input_id -> GLFW button index (ImGuiBackend.MOUSE_BUTTONS inverted).
_BUTTON_INDEX = {name: i for i, name in ImGuiBackend.MOUSE_BUTTONS.items()}


class GlfwQueueBackend:
    """Feeds the InputHandler from GLFW callbacks instead of sampling state once
    per frame.

    GLFW callbacks fire for *every* event during glfw.poll_events/wait_events,
    even when rendering is slow, so nothing is dropped between frames — fixing
    missed keystrokes, hard-to-click buttons, and skipped drags under load.

    Callbacks are chained: any previously-registered callback (the imgui
    GlfwRenderer's) is preserved and still called, so imgui keeps working.

    Keyboard down/up and mouse buttons/scroll are fed to the handler queue
    (consumed via on_action). Raw key presses/repeats are also recorded on
    Melty.frame_key_events so the text editor can drain them in order rather
    than polling imgui.is_key_pressed (which only sees the current frame).

    Cursor position and modifiers stay sampled in pump() — they're level state,
    so per-frame sampling loses nothing and avoids queue churn from raw motion.
    """

    def __init__(self, handler, window):
        if not HAS_IMGUI:
            raise ImportError("pip install imgui[glfw]")
        self.handler = handler
        self.window = window
        self._prev_mouse_pos = (0.0, 0.0)
        # Register our callbacks, chaining whatever was registered pre
        # (imgui's GlfwRenderer). glfw.set_*_callback returns the prior callback.
        self._prev_key = glfw.set_key_callback(window, self._on_key)
        self._prev_char = glfw.set_char_callback(window, self._on_char)
        self._prev_button = glfw.set_mouse_button_callback(window, self._on_button)
        self._prev_scroll = glfw.set_scroll_callback(window, self._on_scroll)
        # Mouse motion (for hover/drag) - only used to defer the background parse
        # while the mouse is busy; chains to whatever imgui registered (if any).
        self._prev_cursor = glfw.set_cursor_pos_callback(window, self._on_move)
        # Pointer inside / outside our window - the GC backend's "is anybody
        # reading?" bit (an unfocused window with the pointer over it is being
        # read, not left).
        self._prev_enter = glfw.set_cursor_enter_callback(window, self._on_enter)
        # The handler asks this before emitting HELD/DRAGGED each frame.
        from meltygui.core.input.input_handler import set_button_probe
        set_button_probe(self.button_really_down)

    def button_really_down(self, input_id):
        """The REAL level state of a mouse button, or None for anything that
        isn't one. Three sources, any of which saying UP wins — after a
        freeze every single one can be stale on its own:
          - glfw.get_mouse_button: fed by the same event stream as our
            callbacks, so it misses the same lost release;
          - wayland_move.button_masked: a compositor grab (xdg move/resize)
            swallowed the release and GLFW still reads PRESS;
          - wayland_move's own wl_pointer `held` set: cleared by the release
            AND by a pointer `leave` while buttons are held (the compositor
            broke the implicit grab — the release goes elsewhere, the freeze
            case), which GLFW never reflects in its button state."""
        button = _BUTTON_INDEX.get(input_id)
        if button is None:
            return None
        try:
            if glfw.get_mouse_button(self.window, button) == glfw.RELEASE:
                return False
        except Exception:
            pass
        try:
            import meltygui.core.windowing.wayland_move as wayland_move
            if wayland_move.button_masked(button):
                return False
            held = wayland_move.button_held(button)
            if held is False:
                return False
        except Exception:
            pass
        return True

    @staticmethod
    def _content_cursor(window):
        """GLFW's cursor in imgui/content coordinates: the frameless
        window's shadow margin (Melty.frame_inset) sits outside imgui's
        display, so the handler's press positions must shift like io.mouse_pos."""
        x, y = glfw.get_cursor_pos(window)
        try:
            from meltygui.core.melty import Melty
            ox, oy = getattr(Melty, "frame_origin", None) or (0, 0)
        except Exception:
            ox, oy = 0, 0
        return x - ox, y - oy

    @staticmethod
    def _chain(prev, *args):
        if prev is not None:
            try:
                prev(*args)
            except Exception:
                pass

    @staticmethod
    def _set_mods(handler, mods):
        handler.set_modifiers(
            shift=bool(mods & glfw.MOD_SHIFT), ctrl=bool(mods & glfw.MOD_CONTROL),
            alt=bool(mods & glfw.MOD_ALT), meta=bool(mods & glfw.MOD_SUPER))

    @staticmethod
    def _stamp_input():
        # Recency signal for the cst→dict parse's cooperative UI yield: key (incl.
        # held-key auto-repeat), mouse button, DRAG (held button), or scroll defers
        # the background parse so the render thread stays smooth. Bare hover does
        # NOT (it's cheap and would stall the parse indefinitely - see _on_move).
        try:
            from meltygui.core.melty import Melty
            Melty._last_input_time = time.monotonic()
        except Exception:
            pass

    def _on_key(self, window, key, scancode, action, mods):
        try:
            from meltygui.core.melty import Melty
            from meltygui.core.windowing.glfw_utils import request_render
            self._stamp_input()   # key activity (press/repeat/release) defers the parse
            self._set_mods(self.handler, mods)
            x, y = self._content_cursor(window)
            name = ImGuiBackend.KEY_NAMES.get(key, f"key_{key}")
            if action == glfw.PRESS or action == glfw.REPEAT:
                # Orchestrator funnel: records the keystroke for a replayable
                # take, or consumes it while a replay is driving (Esc aborts
                # there). Consumed = imgui never sees it either (chain skipped).
                from meltygui.core.input.input_handler import input_tap
                if input_tap("key", key, mods):
                    return
                # Ordered record for the text editor (preserves typed order, and
                # repeats so a held key still inserts/navigates).
                Melty.frame_key_events.append((key, mods))
                # Key-only recency stamp (mouse doesn't touch this) - read by
                # RenderHost.typing_hold to defer host draws while typing.
                Melty._last_key_time = time.monotonic()
                if action == glfw.PRESS:
                    # Held-key set for typing_hold: repeats don't arrive
                    # reliably (Wayland gaps, OS repeat delay), so the hold
                    # rides on this press until RELEASE. Bare modifiers stay out
                    # - holding Ctrl while focused isn't typing and would
                    # starve host draws indefinitely.
                    if key not in _MODIFIER_KEYS:
                        Melty._keys_down.add(key)
                    self.handler.feed_down(name, x, y)
                request_render()
            elif action == glfw.RELEASE:
                Melty._keys_down.discard(key)
                # The typing-debounce tail starts at release, not the last
                # press - a long hold shouldn't end with an already-expired
                # window.
                Melty._last_key_time = time.monotonic()
                self.handler.feed_up(name, x, y)
                request_render()
        except Exception:
            pass
        self._chain(self._prev_key, window, key, scancode, action, mods)

    def _on_char(self, window, codepoint):
        # imgui consumes this for its own text editor; the app's text input
        # uses frame_key_events. Just chain so imgui still gets the character.
        # The Orchestrator tap records the char for replay (injected back via
        # io.add_input_character) and mutes real typing while replaying.
        from meltygui.core.input.input_handler import input_tap
        if input_tap("char", codepoint):
            return
        self._chain(self._prev_char, window, codepoint)

    def _on_button(self, window, button, action, mods):
        try:
            from meltygui.core.windowing import melty_windows
            melty_windows.capture_move_press(window, button, action)
        except Exception:
            pass  # Optional native handoff must never interrupt normal input.
        try:
            from meltygui.core.windowing.glfw_utils import request_render
            self._stamp_input()   # mouse button press/release defers the parse
            self._set_mods(self.handler, mods)
            x, y = self._content_cursor(window)
            name = ImGuiBackend.MOUSE_BUTTONS.get(button, f"mouse_{button}")
            if action == glfw.PRESS:
                self.handler.feed_down(name, x, y)
            elif action == glfw.RELEASE:
                self.handler.feed_up(name, x, y)
            request_render()
        except Exception:
            pass
        self._chain(self._prev_button, window, button, action, mods)

    def _on_scroll(self, window, x_offset, y_offset):
        try:
            from meltygui.core.windowing.glfw_utils import request_render
            self._stamp_input()   # scrolling defers the parse
            if y_offset:
                self.handler.feed_change("scroll_y", y_offset)
            if x_offset:
                self.handler.feed_change("scroll_x", x_offset)
            request_render()
        except Exception:
            pass
        self._chain(self._prev_scroll, window, x_offset, y_offset)

    def _on_move(self, window, x, y):
        # Mouse motion. Bare HOVER does NOT defer the cst→dict parse; it's cheap to
        # render, and previously stamping on every move kept the parse from ever
        # resuming (e.g. moving the cursor over a freshly-loaded page stalled it
        # indefinitely, the slow initial load). A DRAG still defers via its held
        # mouse button (pump()'s _any_input_held), so no stamp is needed here.
        # Fires often, so keep it minimal and chain imgui's own cursor callback.
        # It DOES stamp presence for the GC watchdog (gc_manager.tick): a
        # return to the studio starts with the pointer crossing the window.
        # The loop renders only on request (LSDStudio's render loop gates
        # on _needs_render - a wait_events wake alone is no frame), so a
        # new move here triggers the frame that answers it.
        try:
            from meltygui.core.melty import Melty
            from meltygui.core.windowing.glfw_utils import request_render
            Melty._last_presence_time = time.monotonic()
            request_render()
        except Exception:
            pass
        self._chain(getattr(self, "_prev_cursor", None), window, x, y)

    def _on_enter(self, window, entered):
        try:
            from meltygui.core.melty import Melty
            from meltygui.core.windowing.glfw_utils import request_render
            Melty._pointer_inside = bool(entered)
            if entered:
                Melty._last_presence_time = time.monotonic()
            request_render()      # hover state changes either way (see _on_move)
        except Exception:
            pass
        self._chain(getattr(self, "_prev_enter", None), window, entered)

    def pump(self):
        """Per-frame: feed the latest cursor position (level state), refresh
        modifiers, and refresh the cst→dict cooperative-yield recency signal
        while any input is HELD.

        The GLFW edge callbacks (PRESS/REPEAT/RELEASE) don't fire every frame —
        GLFW REPEAT is sparse or absent (e.g. on Wayland), and the editor's
        held-key repeat is driven by imgui's own auto-repeat — so stamping only in
        _on_key let _last_input_time go stale mid-hold and the parse stopped
        yielding. imgui's io.keys_down / mouse_down ARE per-frame level state, so
        stamp from them here every frame the input is held. pump() is re-resolved
        each frame, so this path also hotswaps without a restart."""
        io = imgui.get_io()
        mx, my = io.mouse_pos
        px, py = self._prev_mouse_pos
        moved = (mx, my) != (px, py) and mx >= 0 and my >= 0
        if moved:
            self.handler.feed_move(mx, my, mx - px, my - py)
        self._prev_mouse_pos = (mx, my)
        # Missed-release guard: the handler's drag capture latches on is_down,
        # and is_down only clears via feed_up. See button_really_down for the
        # sources of truth; the handler's own process_frame runs the same
        # probe (button_probe) right before it emits HELD/DRAGGED, so a
        # phantom drag can't outlive the frame the button is seen up.
        for i, name in ImGuiBackend.MOUSE_BUTTONS.items():
            if self.handler.is_down(name) and self.button_really_down(name) is False:
                # io.mouse_pos is -FLT_MAX with the cursor off-window; fall
                # back to the handler's last known position.
                ux, uy = (mx, my) if mx >= 0 and my >= 0 else self.handler.cursor()
                self.handler.feed_up(name, ux, uy)
        self.handler.set_modifiers(
            shift=io.key_shift, ctrl=io.key_ctrl, alt=io.key_alt, meta=io.key_super)
        # Only a HELD key/button (typing or a drag) defers the parse; NOT bare
        # hover (`moved` alone), which would stall the parse continuously while the
        # cursor wanders (the slow initial load). Scroll/click/keypress edges still
        # stamp via their own callbacks.
        if self._any_input_held(io):
            self._stamp_input()

    @staticmethod
    def _any_input_held(io):
        """True if any key or mouse button is currently down (imgui per-frame
        level state) — so a held key/button keeps deferring the parse each frame,
        regardless of how often GLFW delivers REPEAT edges."""
        if io.key_ctrl or io.key_shift or io.key_alt or io.key_super:
            return True
        # A resize/selection drag already proves input is held. Reading
        # keys_down materializes the keyboard array; avoid that work while
        # a mouse button is down, without changing keyboard-only behavior.
        for i in range(5):
            if imgui.is_mouse_down(i):
                return True
        kd = io.keys_down
        for i in range(len(kd)):
            if kd[i]:
                return True
        return False

    @property
    def allow_hovering(self) -> bool:
        return not imgui.is_window_hovered()
