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

# Variants (all off by default). Obstacles are a share of the board's cells; a bonus appears after
# every BONUS_EVERY foods, stays for BONUS_MOVES moves and is worth BONUS_POINTS.
OBSTACLE_SHARE = {"off": 0.0, "few": 0.05, "many": 0.10}
BONUS_EVERY = 4
BONUS_MOVES = 16
BONUS_POINTS = 3
CLEAR_BEHIND, CLEAR_AHEAD, CLEAR_SIDE = 1, 4, 1  # the start's neighbourhood, kept free of obstacles


class Status(Enum):
    READY = "ready"
    PLAYING = "playing"
    PAUSED = "paused"
    LOST = "lost"
    WON = "won"


class Event(Enum):
    """Things that happen during a move, for the sound and effects to react to."""

    TURNED = "turned"
    ATE = "ate"
    DIED = "died"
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
    def __init__(
        self,
        grid: Grid,
        start: Position,
        rng: random.Random | None = None,
        wrap: bool = False,
        obstacles: str = "off",
        bonus: bool = False,
    ):
        """wrap: the walls are not deadly, the snake comes out of the opposite side. obstacles
        ("off", "few", "many"): blocks that are deadly, made at the start of each game. bonus: a
        timed extra food now and then. All of these only change what a move does; the rest is the
        same game."""
        self.grid = grid
        self.start_position = start
        self.rng = rng or random.Random()
        self.wrap = wrap
        self.obstacle_level = obstacles if obstacles in OBSTACLE_SHARE else "off"
        self.bonus_on = bonus
        self.reset()

    def reset(self) -> None:
        """Back to a fresh board, waiting to start."""
        self.snake: list[Position] = [self.start_position]  # head first
        # The snake as it was before the last move, and whether that move left the tail where
        # it was (so the snake grew). The renderer slides between the two. After a reset they
        # are the same.
        self.previous_snake: list[Position] = list(self.snake)
        self.grew = False
        # Food that has been eaten and is working its way down the body, as the index of the
        # cell each is in (0 is the head). The snake grows when one reaches the tail.
        self.meals: list[int] = []
        # The food eaten on the last move, so the renderer can show it being swallowed.
        self.last_eaten: Position | None = None
        self.direction = Direction.RIGHT
        self.turns: deque[Direction] = deque()  # turns waiting for the next move
        self.score = 0
        self.status = Status.READY
        self.events: list[Event] = []
        self.obstacles: frozenset[Position] = frozenset()
        self.bonus: Position | None = None  # the timed extra food, while there is one
        self.bonus_left = 0  # moves it has left
        self.bonus_eaten = False  # the food eaten on the last move was the bonus
        self._foods_eaten = 0
        self.food: Position | None = self._random_free_cell()

    def start(
        self,
        snake: list[Position] | None = None,
        direction: Direction = Direction.RIGHT,
        food: Position | None = None,
    ) -> None:
        """Begin a new game. Normally on the start cell and with food anywhere; a snake (head
        first, each cell next to the one before, all on the board), the way it faces and a cell
        for the food can be given to start from somewhere else, for testing and development.
        Raises ValueError for a snake or food that does not fit."""
        self.reset()
        if snake is not None:
            self._place(snake, direction, food)
        elif food is not None:
            self._place([self.start_position], direction, food)
        self._build_obstacles()
        self.status = Status.PLAYING

    @property
    def open_cells(self) -> int:
        """How many cells the snake could ever fill (the board less the obstacles)."""
        return self.grid.columns * self.grid.rows - len(self.obstacles)

    def _neighbours(self, position: Position) -> list[Position]:
        x, y = position
        cells = [(x + dx, y + dy) for dx, dy in (d.value for d in Direction)]
        if self.wrap:
            cells = [(a % self.grid.columns, b % self.grid.rows) for a, b in cells]
        return [p for p in cells if self.grid.contains(p)]

    def _connected(self, blocked: set[Position]) -> bool:
        """Whether every cell that is not blocked can be reached from the start cell."""
        free = {p for p in self.grid.positions() if p not in blocked}
        start = self.start_position
        if start not in free:
            return False
        seen, stack = {start}, [start]
        while stack:
            for near in self._neighbours(stack.pop()):
                if near in free and near not in seen:
                    seen.add(near)
                    stack.append(near)
        return len(seen) == len(free)

    def _build_obstacles(self) -> None:
        """Scatter blocks over the board, never on the snake, the food or the start's
        neighbourhood, and never so that a part of the board is cut off from the rest (the food
        could land where the snake cannot go)."""
        want = round(self.grid.columns * self.grid.rows * OBSTACLE_SHARE[self.obstacle_level])
        if want <= 0:
            return
        sx, sy = self.start_position
        kept = set(self.snake) | {p for p in (self.food, self.bonus) if p is not None}
        kept |= {
            (x, y)
            for x in range(sx - CLEAR_BEHIND, sx + CLEAR_AHEAD + 1)
            for y in range(sy - CLEAR_SIDE, sy + CLEAR_SIDE + 1)
        }
        candidates = [p for p in self.grid.positions() if p not in kept]
        self.rng.shuffle(candidates)
        placed: set[Position] = set()
        for cell in candidates:
            if len(placed) >= want:
                break
            if self._connected(placed | {cell}):
                placed.add(cell)
        self.obstacles = frozenset(placed)

    def _place(self, snake: list[Position], direction: Direction, food: Position | None) -> None:
        cells = set(snake)
        pairs = zip(snake, snake[1:], strict=False)
        joined = all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in pairs)
        if not snake or len(cells) != len(snake) or not joined:
            raise ValueError("a snake is a list of different cells, each next to the one before")
        if not all(self.grid.contains(p) for p in snake):
            raise ValueError("the snake must be on the board")
        if food is not None and (not self.grid.contains(food) or food in cells):
            raise ValueError("the food must be on a free cell of the board")
        self.snake = list(snake)
        self.previous_snake = list(snake)
        self.direction = direction
        self.food = self._random_free_cell() if food is None else food

    @property
    def head(self) -> Position:
        return self.snake[0]

    @property
    def running(self) -> bool:
        return self.status is Status.PLAYING

    @property
    def paused(self) -> bool:
        return self.status is Status.PAUSED

    def pause(self) -> None:
        if self.status is Status.PLAYING:
            self.status = Status.PAUSED

    def resume(self) -> None:
        if self.status is Status.PAUSED:
            self.status = Status.PLAYING

    def toggle_pause(self) -> None:
        if self.status is Status.PLAYING:
            self.pause()
        else:
            self.resume()

    def take_events(self) -> list[Event]:
        """The events since this was last called, oldest first."""
        events, self.events = self.events, []
        return events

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
            self.events.append(Event.TURNED)
        dx, dy = self.direction.value
        x, y = self.head
        target = (x + dx, y + dy)
        if self.wrap:
            target = (target[0] % self.grid.columns, target[1] % self.grid.rows)

        # The tail moves on each step unless a meal is in its cell, in which case the snake
        # grows and the tail stays put. A cell the tail is leaving is safe to enter.
        tail_stays = (len(self.snake) - 1) in self.meals
        blocked = self.snake if tail_stays else self.snake[:-1]
        if not self.grid.contains(target) or target in blocked or target in self.obstacles:
            self.status = Status.LOST
            self.events.append(Event.DIED)
            return

        self.previous_snake = list(self.snake)
        self.snake.insert(0, target)
        self.meals = [i + 1 for i in self.meals]  # every meal is one cell further down
        self.grew = tail_stays
        if tail_stays:
            self.meals.remove(len(self.snake) - 1)  # the one in the tail's cell has been digested
        else:
            self.snake.pop()

        self.last_eaten = None
        self.bonus_eaten = False
        if self.bonus is not None:
            self.bonus_left -= 1
            if self.bonus_left <= 0 and target != self.bonus:
                self.bonus = None  # gone before it was reached
        if target == self.bonus:
            self.bonus_eaten = True
            self.bonus = None
            self._eat(target, BONUS_POINTS)
        elif target == self.food:
            self._foods_eaten += 1
            self._eat(target, 1)
            if self.status is Status.PLAYING:
                self.food = self.rng.choice(self._free_cells())
                if self.bonus_on and self.bonus is None and self._foods_eaten % BONUS_EVERY == 0:
                    self._spawn_bonus()

    def _eat(self, target: Position, points: int) -> None:
        """Score what was eaten and put a meal at the head."""
        self.score += points
        self.last_eaten = target
        self.events.append(Event.ATE)
        self.meals.insert(0, 0)
        # The snake will fill every open cell once this meal has been digested: that is a win.
        if len(self.snake) + len(self.meals) >= self.open_cells:
            self.status = Status.WON
            self.events.append(Event.WON)

    def _spawn_bonus(self) -> None:
        free = [p for p in self._free_cells() if p != self.food]
        if free:
            self.bonus = self.rng.choice(free)
            self.bonus_left = BONUS_MOVES

    def _free_cells(self) -> list[Position]:
        taken = set(self.snake) | self.obstacles
        if self.bonus is not None:
            taken.add(self.bonus)
        return [p for p in self.grid.positions() if p not in taken]

    def _random_free_cell(self) -> Position | None:
        free = self._free_cells()
        return self.rng.choice(free) if free else None
