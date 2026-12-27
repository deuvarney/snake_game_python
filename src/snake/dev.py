"""Developer options: a repeatable game, a chosen start, slow motion and a debug overlay. No pygame.

They come from the command line on the desktop (`python src/main.py --seed 1 --length 30`) and
from the page's address in a browser (`?seed=1&length=30`), and change nothing about how the game
is played when none is given. They exist so the win condition, digestion and the tail can be
looked at without ten minutes of play.
"""

import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs

from snake.game import Direction, Grid, Position

MAX_SLOW = 50.0  # slow motion no slower than this, so a typo does not leave the game still


@dataclass(frozen=True)
class DevOptions:
    seed: int | None = None  # every game starts with the same food, and the same bits flying
    length: int = 1  # the snake starts this long (as long as the board allows)
    food: Position | None = None  # and the first food is here, if the cell is free
    slow: float = 1.0  # time runs this many times slower
    debug: bool = False  # start with the overlay on (F4 turns it on and off)

    @property
    def enabled(self) -> bool:
        """Whether any option is set, which is what lets F4 work."""
        return self != DevOptions()


def _position(text: str) -> Position | None:
    """ "3,4" as (3, 4), or None if it is not that."""
    parts = text.replace(" ", "").split(",")
    if len(parts) != 2 or not all(p.lstrip("-").isdigit() for p in parts):
        return None
    return (int(parts[0]), int(parts[1]))


def _number(text: str | None, kind: Callable[[str], Any] = int) -> Any:
    """text as a number of this kind, or None if it is missing or is not one."""
    if text is None:
        return None
    try:
        return kind(text)
    except ValueError:
        return None


def _slow(value: float | None) -> float:
    if value is None or not value == value or value < 1:  # missing, not a number, or not slower
        return 1.0
    return min(value, MAX_SLOW)


def make(
    seed=None, length=None, food=None, slow=None, debug=False
) -> DevOptions:  # tolerant of anything
    """Options from loosely typed values: a bad or missing one means the default."""
    length = length if isinstance(length, int) and length >= 1 else 1
    food = _position(food) if isinstance(food, str) else food
    return DevOptions(
        seed=seed if isinstance(seed, int) else None,
        length=length,
        food=food if isinstance(food, tuple) else None,
        slow=_slow(slow),
        debug=bool(debug),
    )


def parse_query(query: str | None) -> DevOptions:
    """Options from a page's query string ("?seed=1&length=30&food=3,4&slow=4&debug=1")."""
    values = parse_qs((query or "").lstrip("?"))

    def one(name: str) -> str | None:
        return values[name][0] if values.get(name) else None

    return make(
        seed=_number(one("seed")),
        length=_number(one("length")),
        food=one("food"),
        slow=_number(one("slow"), float),
        debug=one("debug") not in (None, "", "0", "false"),
    )


def parse_args(argv: Sequence[str]) -> DevOptions:
    """Options from the command line. Unknown arguments are an error, like any command's."""
    parser = argparse.ArgumentParser(prog="main.py", description="Fake Snake")
    parser.add_argument("--seed", type=int, help="make every game the same")
    parser.add_argument("--length", type=int, help="start with a snake this long")
    parser.add_argument("--food", help="put the first food at COLUMN,ROW")
    parser.add_argument("--slow", type=float, help="run this many times slower (2 is half speed)")
    parser.add_argument("--debug", action="store_true", help="start with the debug overlay on")
    args = parser.parse_args(list(argv))
    return make(args.seed, args.length, args.food, args.slow, args.debug)


def serpentine(grid: Grid) -> list[Position]:
    """Every cell, row by row, going right along the first row, left along the next, and so on.
    Each cell touches the one before, so any stretch of it is a snake that could be."""
    path: list[Position] = []
    for y in range(grid.rows):
        columns = range(grid.columns) if y % 2 == 0 else range(grid.columns - 1, -1, -1)
        path.extend((x, y) for x in columns)
    return path


def long_snake(grid: Grid, length: int) -> tuple[list[Position], Direction] | None:
    """A snake of this length filling the start of the serpentine, head first, and the way it
    faces (towards the next cell of the serpentine, which is free). At most one cell short of
    the whole board. None for a length of 1 or less, which is the ordinary start."""
    path = serpentine(grid)
    length = min(length, len(path) - 1)
    if length <= 1:
        return None
    (hx, hy), (nx, ny) = path[length - 1], path[length]
    return list(reversed(path[:length])), Direction((nx - hx, ny - hy))
