"""Trace native Wayland presentation timing or measure a series of fixed guards."""
import argparse
import statistics
import time

from meltygui import glfw_window, imgui
from meltygui.core.windowing import glfw_utils
from meltygui.core.windowing.backends import native_wayland

GUARDS = (6., 5., 4.5, 4., 3.5, 3., 2.5, 2., 1.5, 1., .5)
parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--calibrate", action="store_true", help="sweep fixed guards instead of tracing")
mode.add_argument("--plain", action="store_true", help="trace with late frame starts disabled")
parser.add_argument("seconds", type=float, nargs="?", help="duration of a trace or one calibration step")
args = parser.parse_args()
seconds = args.seconds if args.seconds is not None else (4 if args.calibrate else 20)

native_wayland.LATE = not args.plain
if args.calibrate:
    native_wayland.ADAPT = False

Backend = native_wayland.Backend
presented, frame_done, swap_buffers = Backend.presented, Backend.frame_done, Backend.swap_buffers
asked, handed, frames = [], [], []
state = {"step": -1, "until": 0., "line": 0., "backend": None}


def on_presented(self, proxy, *feedback):
    window, _, aim = self.feedbacks.get(proxy, (None, 0., None))
    before = window.shown if window is not None else 0.
    result = presented(self, proxy, *feedback)
    if window is not None:
        period = self.period(window)
        if args.calibrate:
            if aim is not None and state["step"] >= 0:
                gap = window.shown - before
                off_grid = abs(gap - round(gap / period) * period) * 1000
                frames.append((window.latency_ms, 1.5 * period < gap < 2.5 * period, off_grid))
        else:
            frames.append((window.latency_ms, aim is not None and window.shown - aim > .5 * period))
    return result


def on_frame_done(self, proxy, stamp):
    asked.append(time.clock_gettime(self.clock))
    return frame_done(self, proxy, stamp)


def on_swap(self, window):
    handed.append(time.clock_gettime(self.clock))
    state["backend"] = self
    return swap_buffers(self, window)


Backend.presented = on_presented
if not args.calibrate:
    Backend.frame_done, Backend.swap_buffers = on_frame_done, on_swap


def lead(times, shown, period):
    """Median milliseconds from the callback or swap to the following refresh."""
    return statistics.median((shown - at) % period for at in times) * 1000 if times and shown else 0.


def report(guard):
    latency = [frame[0] for frame in frames] or [0.]
    missed = sum(frame[1] for frame in frames)
    line = (f"{guard:6.1f} ms {len(frames):7d} {missed:7d} {missed / max(len(frames), 1):6.1%} "
            f"{statistics.mean(latency):8.1f} ms {max(latency):6.1f} ms")
    if args.calibrate:
        offsets = sorted(f[2] for f in frames) or [0.]
        print(f"{line} {offsets[int(len(offsets) * .95)]:10.2f} ms", flush=True)
    else:
        backend = state["backend"]
        window = max(backend.windows, key=lambda w: w.shown, default=None) if backend else None
        shown, period = (window.shown, backend.period(window)) if window else (0., 1 / 120)
        print(f"{line} {lead(asked, shown, period):7.1f} ms {lead(handed, shown, period):7.1f} ms", flush=True)
        asked.clear()
        handed.clear()
    frames.clear()


@glfw_window(name="Frame pacing", width=900, height=420)
def app():
    now = time.monotonic()
    if not state["until"]:
        columns = "off grid p95" if args.calibrate else "   asked     handed"
        print(f"   guard  frames  missed      %    latency     worst   {columns}", flush=True)
        state["line"] = now + 1
        state["until"] = now if args.calibrate else now + seconds
    if args.calibrate:
        if now >= state["until"]:
            if state["step"] >= 0:
                report(GUARDS[state["step"]])
            state["step"] += 1
            if state["step"] == len(GUARDS):
                raise SystemExit
            native_wayland.GUARD = GUARDS[state["step"]] / 1000
            state["until"] = now + seconds
        label = f"Guard {GUARDS[state['step']]:.1f} ms   Step {state['step'] + 1} of {len(GUARDS)}"
    else:
        if now >= state["line"] or now >= state["until"]:
            report(state["backend"].guard * 1000 if state["backend"] else 0.)
            state["line"] = now + 1
        if now >= state["until"]:
            raise SystemExit
        label = "Tracing frame pacing" if not args.plain else "Tracing without late starts"

    imgui.set_cursor_pos((30, 60))
    imgui.text(label)
    x = 30 + (now * 400) % 800
    imgui.get_window_draw_list().add_rect_filled(x, 120, x + 40, 160, imgui.get_color_u32_rgba(.9, .5, .2, 1.))
    glfw_utils.request_render()
