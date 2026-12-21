"""The snake's face: where it looks, when it blinks, when its mouth opens and its tongue flicks.

Pure state and timing; no pygame. The renderer reads the values and draws them.
"""

import math
import random

Vector = tuple[float, float]

BLINK_MS = 140
FLICK_MS = 520
BLINK_EVERY_MS = (2000, 6000)
FLICK_EVERY_MS = (2500, 6000)
FLICK_EVERY_NEAR_FOOD_MS = (900, 2200)
DOUBLE_BLINK_CHANCE = 0.2
NEAR_FOOD = 4.0  # cells: closer than this and the tongue flicks more
MOUTH_RANGE = 2.2  # cells: the mouth starts to open when food is this far ahead
LOOK_MS = 90  # how quickly the eyes catch up with the food
MOUTH_MS = 70


def _unit(v: Vector, fallback: Vector) -> Vector:
    length = math.hypot(*v)
    return (v[0] / length, v[1] / length) if length > 1e-9 else fallback


class Face:
    def __init__(self, rng: random.Random | None = None):
        self.rng = rng or random.Random()
        self.look: Vector = (1.0, 0.0)  # unit vector the eyes point along
        self.mouth = 0.0  # 0 closed, 1 wide open
        self.time_ms = 0.0
        self._blink_in = self.rng.uniform(*BLINK_EVERY_MS) / 2
        self._blink_t: float | None = None
        self._flick_in = self.rng.uniform(*FLICK_EVERY_MS) / 2
        self._flick_t: float | None = None

    @property
    def blink(self) -> float:
        """How closed the eyes are: 0 open, 1 shut."""
        if self._blink_t is None:
            return 0.0
        return math.sin(math.pi * self._blink_t / BLINK_MS)

    @property
    def tongue(self) -> float:
        """How far out the tongue is: 0 in, 1 fully out. Quick out, slower back."""
        if self._flick_t is None:
            return 0.0
        t = self._flick_t / FLICK_MS
        return math.sin(math.pi * t**0.6)

    def flick(self) -> None:
        """Flick the tongue now (if it isn't already out)."""
        if self._flick_t is None:
            self._flick_t = 0.0

    def update(self, dt_ms: float, heading: Vector, to_food: Vector | None) -> None:
        """Advance by dt_ms. to_food is the vector from the head to the food, in cells."""
        self.time_ms += dt_ms
        distance = math.hypot(*to_food) if to_food else None

        # Eyes: look at the food, or straight ahead if there is none.
        target = _unit(to_food, heading) if to_food else heading
        k = 1 - math.exp(-dt_ms / LOOK_MS)
        self.look = _unit(
            (
                self.look[0] + (target[0] - self.look[0]) * k,
                self.look[1] + (target[1] - self.look[1]) * k,
            ),
            target,
        )

        # Mouth: opens as food comes up in front of the snake.
        want = 0.0
        if to_food and distance:
            ahead = (heading[0] * to_food[0] + heading[1] * to_food[1]) / distance
            if ahead > 0.6:
                want = min(1.0, max(0.0, (MOUTH_RANGE - distance) / 1.4))
        self.mouth += (want - self.mouth) * (1 - math.exp(-dt_ms / MOUTH_MS))

        self._advance_blink(dt_ms)
        self._advance_flick(dt_ms, near_food=distance is not None and distance < NEAR_FOOD)

    def _advance_blink(self, dt_ms: float) -> None:
        if self._blink_t is not None:
            self._blink_t += dt_ms
            if self._blink_t >= BLINK_MS:
                self._blink_t = None
                double = self.rng.random() < DOUBLE_BLINK_CHANCE
                self._blink_in = 90 if double else self.rng.uniform(*BLINK_EVERY_MS)
            return
        self._blink_in -= dt_ms
        if self._blink_in <= 0:
            self._blink_t = 0.0

    def _advance_flick(self, dt_ms: float, near_food: bool) -> None:
        if self._flick_t is not None:
            self._flick_t += dt_ms
            if self._flick_t >= FLICK_MS:
                self._flick_t = None
                self._flick_in = self.rng.uniform(
                    *(FLICK_EVERY_NEAR_FOOD_MS if near_food else FLICK_EVERY_MS)
                )
            return
        self._flick_in -= dt_ms
        if self._flick_in <= 0:
            self._flick_t = 0.0
