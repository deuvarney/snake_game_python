"""Little flying specks for effects. Pure motion and timing; no pygame."""

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

Colour = tuple[int, int, int]

MAX_PARTICLES = 400


@dataclass
class Particle:
    x: float
    y: float
    vx: float  # pixels per second
    vy: float
    life_ms: float
    size: float  # radius in pixels at birth
    colour: Colour
    age_ms: float = 0.0

    @property
    def fraction(self) -> float:
        """How far through its life: 0 new, 1 gone."""
        return min(self.age_ms / self.life_ms, 1.0)

    @property
    def radius(self) -> float:
        """Shrinks away over its life."""
        return self.size * (1 - self.fraction) ** 0.7


class Particles:
    def __init__(self, rng: random.Random | None = None, gravity: float = 260.0, drag: float = 2.2):
        self.rng = rng or random.Random()
        self.gravity = gravity  # pixels per second per second, downward
        self.drag = drag  # how quickly they slow down, per second
        self.items: list[Particle] = []

    def burst(
        self,
        x: float,
        y: float,
        colours: Sequence[Colour],
        count: int,
        speed: tuple[float, float] = (50, 170),
        life_ms: tuple[float, float] = (380, 720),
        size: tuple[float, float] = (3.0, 6.5),
        lift: float = 0.0,
    ) -> None:
        """Throw `count` particles out from a point in all directions. lift pushes them up."""
        for _ in range(count):
            angle = self.rng.uniform(0, 2 * math.pi)
            v = self.rng.uniform(*speed)
            self.items.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(angle) * v,
                    vy=math.sin(angle) * v - lift,
                    life_ms=self.rng.uniform(*life_ms),
                    size=self.rng.uniform(*size),
                    colour=self.rng.choice(colours),
                )
            )
        del self.items[:-MAX_PARTICLES]  # keep the newest if somehow there are too many

    def update(self, dt_ms: float) -> None:
        dt = dt_ms / 1000
        slow = math.exp(-self.drag * dt)
        alive = []
        for p in self.items:
            p.age_ms += dt_ms
            if p.age_ms >= p.life_ms:
                continue
            p.vy += self.gravity * dt
            p.vx *= slow
            p.vy *= slow
            p.x += p.vx * dt
            p.y += p.vy * dt
            alive.append(p)
        self.items = alive

    def clear(self) -> None:
        self.items = []
