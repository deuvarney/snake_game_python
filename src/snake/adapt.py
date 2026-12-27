"""Picking a drawing quality to suit the device, from how long drawing takes. Plain maths; no pygame.

Experimental (a setting, off by default). Quality steps down quickly when drawing is slow and back
up slowly when it is comfortably quick, with a gap between the two limits so it does not flicker.
Only how the picture is drawn changes, never the rules.
"""

from snake import constants as c


class AutoQuality:
    """Levels run from 0 (the cheapest) to `top` (what the player chose). Feed it the time each
    drawn frame took; read `level`."""

    def __init__(
        self,
        top: int = 2,
        down_ms: float = c.AUTO_DOWN_MS,
        up_ms: float = c.AUTO_UP_MS,
        window_ms: float = c.AUTO_WINDOW_MS,
        up_after: int = c.AUTO_UP_AFTER,
    ):
        self.top = top
        self.level = top
        self.down_ms = down_ms
        self.up_ms = up_ms
        self.window_ms = window_ms
        self.up_after = up_after
        self._reset()
        self._calm = 0  # windows in a row that were quick enough to go up

    def _reset(self) -> None:
        self._time = 0.0
        self._drawn = 0.0
        self._count = 0
        self._settling = False

    def restart(self, top: int | None = None) -> None:
        """Start again at the top (the setting was turned on, or the player's choice changed)."""
        if top is not None:
            self.top = top
        self.level = self.top
        self._calm = 0
        self._reset()

    def add(self, period_ms: float, draw_ms: float) -> bool:
        """One drawn frame: the time it took in all, and the time drawing took. True if the level
        changed. After a change the next window is thrown away, so the old level's last frames
        do not count against the new one."""
        self._time += period_ms
        self._drawn += draw_ms
        self._count += 1
        if self._time < self.window_ms:
            return False
        average = self._drawn / self._count
        settling = self._settling
        self._reset()
        if settling:
            return False
        if average > self.down_ms and self.level > 0:
            self.level -= 1
            self._calm = 0
            self._settling = True
            return True
        if average < self.up_ms and self.level < self.top:
            self._calm += 1
            if self._calm >= self.up_after:
                self.level += 1
                self._calm = 0
                self._settling = True
                return True
        else:
            self._calm = 0
        return False
