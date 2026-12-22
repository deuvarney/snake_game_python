"""Steering by touch: swipes and an on-screen d-pad. Plain maths and geometry; no pygame.

Positions are in window pixels. The browser reports a touch as mouse events (marked as touch),
so the app feeds these from the mouse events and a swipe works the same with a mouse drag.
"""

from snake import constants as c
from snake.game import Direction

Point = tuple[float, float]
Rect = tuple[int, int, int, int]

# What the setting can be. "auto" means swipes once a touch screen has been seen.
MODES = ("auto", "swipe", "buttons", "off")
LABELS = {"auto": "Auto", "swipe": "Swipe", "buttons": "Buttons", "off": "Off"}
PAD_SIDES = ("left", "right")  # which bottom corner the arrows sit in
PAD_SIZES = tuple(c.DPAD_SIZES)  # small, medium, large
SWIPE_FEELS = ("low", "medium", "high")  # how sensitive a swipe is: high turns after a short drag


def resolve(choice: str, touch_seen: bool) -> str:
    """What is in force: "swipe", "buttons" or "off". Auto swipes once a touch has been seen."""
    if choice == "auto":
        return "swipe" if touch_seen else "off"
    return choice


def coarse_pointer(window: object) -> bool:
    """Whether a browser says its main pointer is a finger (a phone or tablet). Asked of the
    page's `window`; anything that goes wrong means no."""
    try:
        return bool(window.navigator.maxTouchPoints) and bool(  # type: ignore[attr-defined]
            window.matchMedia("(pointer: coarse)").matches  # type: ignore[attr-defined]
        )
    except Exception:
        return False


class SwipeTracker:
    """Turns a finger dragging across the screen into turns.

    A turn is made as soon as the finger has moved far enough, not when it lifts, so steering
    is quick; then the count starts again from there, so one drag can make several turns (up,
    then left). A movement that is as much sideways as along waits until one way wins.
    """

    def __init__(self, distance: float = c.SWIPE_DISTANCE, dominance: float = c.SWIPE_DOMINANCE):
        self.distance = distance
        self.dominance = dominance
        self._anchor: Point | None = None

    @property
    def active(self) -> bool:
        return self._anchor is not None

    def press(self, pos: Point) -> None:
        self._anchor = pos

    def release(self) -> None:
        self._anchor = None

    def move(self, pos: Point) -> Direction | None:
        """The finger is now at pos: the turn it has made since the anchor, if any."""
        if self._anchor is None:
            return None
        dx, dy = pos[0] - self._anchor[0], pos[1] - self._anchor[1]
        ax, ay = abs(dx), abs(dy)
        if max(ax, ay) < self.distance:
            return None
        if ax >= ay * self.dominance:
            direction = Direction.RIGHT if dx > 0 else Direction.LEFT
        elif ay >= ax * self.dominance:
            direction = Direction.DOWN if dy > 0 else Direction.UP
        else:
            return None  # too diagonal to say; wait for it to settle
        self._anchor = pos
        return direction


# --- the on-screen d-pad ------------------------------------------------------------------------


def dpad_centre(
    screen_size: tuple[int, int], side: str = "right", size: int = c.DPAD_BUTTON
) -> Point:
    """The middle of the d-pad, in the bottom corner on the chosen side of the window."""
    half = (3 * size + 2 * c.DPAD_GAP) / 2
    x = c.DPAD_MARGIN + half if side == "left" else screen_size[0] - c.DPAD_MARGIN - half
    return (x, screen_size[1] - c.DPAD_MARGIN - half)


def dpad_buttons(
    screen_size: tuple[int, int], side: str = "right", size: int = c.DPAD_BUTTON
) -> dict[Direction, Rect]:
    """Where each arrow is drawn: up, left, right and down round an empty middle."""
    cx, cy = dpad_centre(screen_size, side, size)
    step = size + c.DPAD_GAP
    left, top = round(cx - size / 2), round(cy - size / 2)
    return {
        Direction.UP: (left, top - step, size, size),
        Direction.DOWN: (left, top + step, size, size),
        Direction.LEFT: (left - step, top, size, size),
        Direction.RIGHT: (left + step, top, size, size),
    }


def dpad_hit(
    pos: Point, screen_size: tuple[int, int], side: str = "right", size: int = c.DPAD_BUTTON
) -> Direction | None:
    """Which arrow a finger at pos is on. Generous: anywhere in the square the d-pad sits in,
    outside the middle, counts as the nearest arrow's way, so a thumb can slide between them
    and the gaps and corners are not dead."""
    cx, cy = dpad_centre(screen_size, side, size)
    dx, dy = pos[0] - cx, pos[1] - cy
    reach = 1.5 * size + c.DPAD_GAP + c.DPAD_MARGIN / 2
    if max(abs(dx), abs(dy)) > reach or max(abs(dx), abs(dy)) < size / 2:
        return None
    if abs(dx) >= abs(dy):
        return Direction.RIGHT if dx > 0 else Direction.LEFT
    return Direction.DOWN if dy > 0 else Direction.UP
