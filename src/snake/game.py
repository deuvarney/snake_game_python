"""The rules of Snake. Knows nothing about pygame, pixels or timers."""

import random
from dataclasses import dataclass
from enum import Enum

Position = tuple[int, int]  # (column, row)


class Direction(Enum):
    UP = (0, -1)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)


class Status(Enum):
    READY = "ready"
    PLAYING = "playing"
    LOST = "lost"
    WON = "won"


@dataclass(frozen=True)
class Grid:
    columns: int
    rows: int

    def contains(self, position: Position) -> bool:
        x, y = position
        return 0 <= x < self.columns and 0 <= y < self.rows

    def positions(self) -> list[Position]:
        """Every cell, row by row."""
        return [(x, y) for y in range(self.rows) for x in range(self.columns)]


class Game:
    def __init__(self, grid: Grid, start: Position, rng: random.Random | None = None):
        self.grid = grid
        self.start_position = start
        self.rng = rng or random.Random()
        self.reset()

    def reset(self) -> None:
        """Back to a fresh board, waiting to start."""
        self.snake: list[Position] = [self.start_position]  # head first
        self.direction = Direction.RIGHT
        self.score = 0
        self.status = Status.READY
        self.food: Position | None = self._random_free_cell()

    def start(self) -> None:
        """Begin a new game."""
        self.reset()
        self.status = Status.PLAYING

    @property
    def head(self) -> Position:
        return self.snake[0]

    @property
    def running(self) -> bool:
        return self.status is Status.PLAYING

    def steer(self, direction: Direction) -> None:
        self.direction = direction

    def step(self) -> None:
        """Move the snake one cell in its current direction."""
        if self.status is not Status.PLAYING:
            return
        dx, dy = self.direction.value
        x, y = self.head
        target = (x + dx, y + dy)

        # The tail cell is free to enter: the tail moves on unless the snake is eating,
        # and food is never on the snake.
        if not self.grid.contains(target) or target in self.snake[:-1]:
            self.status = Status.LOST
            return

        self.snake.insert(0, target)
        if target != self.food:
            self.snake.pop()
            return

        self.score += 1
        free = self._free_cells()
        if free:
            self.food = self.rng.choice(free)
        else:
            self.status = Status.WON

    def _free_cells(self) -> list[Position]:
        taken = set(self.snake)
        return [p for p in self.grid.positions() if p not in taken]

    def _random_free_cell(self) -> Position | None:
        free = self._free_cells()
        return self.rng.choice(free) if free else None
