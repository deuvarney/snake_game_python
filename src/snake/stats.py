"""Frame timing for the on-screen readout: how fast frames come and how long drawing takes.
No pygame."""

from collections import deque


class FrameStats:
    """Keeps the last `window` frames and reports on them every `refresh` frames, so the
    numbers on screen hold still long enough to read."""

    def __init__(self, window: int = 120, refresh: int = 30):
        self._periods: deque[float] = deque(maxlen=window)
        self._draws: deque[float] = deque(maxlen=window)
        self._refresh = refresh
        self._frames = 0
        self.fps = 0.0
        self.draw_avg_ms = 0.0
        self.draw_worst_ms = 0.0

    def add(self, period_ms: float, draw_ms: float) -> None:
        """One frame: the time since the last frame, and how long drawing took."""
        self._periods.append(period_ms)
        self._draws.append(draw_ms)
        self._frames += 1
        if (self._frames - 1) % self._refresh == 0:  # the first frame, then every `refresh`
            self._report()

    def _report(self) -> None:
        total = sum(self._periods)
        self.fps = 1000 * len(self._periods) / total if total > 0 else 0.0
        self.draw_avg_ms = sum(self._draws) / len(self._draws)
        self.draw_worst_ms = max(self._draws)

    def text(self, snake_length: int) -> str:
        return (
            f"{self.fps:.0f} fps   draw {self.draw_avg_ms:.1f} ms (worst {self.draw_worst_ms:.1f})"
            f"   snake {snake_length}"
        )
