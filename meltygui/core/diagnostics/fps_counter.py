"""Per-surface render cost and completed display cadence, excluding idle time."""
from collections import deque
import time


# Average this many completed renders; idle time never advances the window.
FPS_SAMPLE_COUNT = 60
PRESENTATION_SAMPLE_COUNT = 12  # About 100 ms at 120 Hz, updated every frame.


class FpsCounter:
    fps = 0.0
    _samples = None

    def __init__(self):
        self.frame_ms = 0.0
        self.render_times = deque(maxlen=FPS_SAMPLE_COUNT)

    @property
    def potential(self):
        total_ms = sum(self.render_times)
        return 1000.0 * len(self.render_times) / total_ms if total_ms > 0 else 0.0

    def frame_started(self):
        return time.perf_counter()

    def frame_finished(self, started, *, swapped=True):
        finished = time.perf_counter()
        self.frame_ms = (finished - started) * 1000.0
        self.render_times.append(self.frame_ms)
        if swapped:
            self.presented(started, finished)

    def presented(self, started, shown):
        """One sample per distinct frame, including every callback between draws."""
        run, count, last = self._samples[-1] if self._samples else (0, 0, 0.)
        # A pause before drawing starts a new run. A slow draw still counts in full.
        if started - last > .25:
            run += 1
        self.record_presentation((run, count + 1, shown))

    def reset_presentation(self):
        self._samples = deque(maxlen=PRESENTATION_SAMPLE_COUNT + 1)

    def record_presentation(self, sample):
        """Measure frames per elapsed second over the latest presentation intervals."""
        run, count, timestamp = sample
        if count <= 0 or timestamp <= 0:
            return
        if self._samples:
            old_run, old_count, old_time = self._samples[-1]
            if count <= old_count or timestamp <= old_time:
                return
            if run != old_run:
                self.reset_presentation()
        elif self._samples is None:
            self.reset_presentation()
        self._samples.append(sample)
        _, first_count, first_time = self._samples[0]
        if timestamp > first_time:
            self.fps = (count - first_count) / (timestamp - first_time)


class PresentationFpsCounter(FpsCounter):
    """UIKit supplies its own display-link runs, counts and presentation times."""

    def frame_finished(self, started):
        super().frame_finished(started, swapped=False)
