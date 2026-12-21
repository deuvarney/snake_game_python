"""The rules of Snake. Knows nothing about pygame, pixels or timers."""

import random
from collections import deque
from dataclasses import dataclass
from enum import Enum

Position = tuple[int, int]  # (column, row)


class Direction(Enum):
    UP = (0, -1)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)

    @property
    def opposite(self) -> "Direction":
        dx, dy = self.value
        return Direction((-dx, -dy))


# How many turns may wait for the next move. Two lets a quick "up, left" through.
TURN_BUFFER_SIZE = 2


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
        # The snake as it was before the last move, and whether that move grew it. The
        # renderer slides between the two. After a reset they are the same.
        self.previous_snake: list[Position] = list(self.snake)
        self.grew = False
        self.moves = 0  # how many moves have been made
        self.direction = Direction.RIGHT
        self.turns: deque[Direction] = deque()  # turns waiting for the next move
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
        """Queue a turn, to be made on a following move.

        A turn to the direction the snake is already heading, or straight back on
        itself (unless it is a single cell), is ignored, as is one that doesn't fit in
        the buffer.
        """
        if self.status is not Status.PLAYING or len(self.turns) >= TURN_BUFFER_SIZE:
            return
        heading = self.turns[-1] if self.turns else self.direction
        if direction is heading:
            return
        if direction is heading.opposite and len(self.snake) > 1:
            return
        self.turns.append(direction)

    def step(self) -> None:
        """Move the snake one cell in its current direction."""
        if self.status is not Status.PLAYING:
            return
        if self.turns:
            self.direction = self.turns.popleft()
        dx, dy = self.direction.value
        x, y = self.head
        target = (x + dx, y + dy)

        # The tail cell is free to enter: the tail moves on unless the snake is eating,
        # and food is never on the snake.
        if not self.grid.contains(target) or target in self.snake[:-1]:
            self.status = Status.LOST
            return

        self.moves += 1
        self.previous_snake = list(self.snake)
        self.snake.insert(0, target)
        self.grew = target == self.food
        if not self.grew:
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
