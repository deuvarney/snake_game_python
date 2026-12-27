import os
import random

# Select the dummy drivers before pygame is imported.
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pytest  # noqa: E402

from snake import constants as c  # noqa: E402
from snake.game import Game, Grid  # noqa: E402


def pytest_addoption(parser):
    parser.addoption(
        "--update-snapshots",
        action="store_true",
        help="write the pictures tests/test_snapshots.py compares against, instead of comparing",
    )


@pytest.fixture
def grid():
    return Grid(c.COLUMNS, c.ROWS)


@pytest.fixture
def game(grid):
    """A game in progress with a seeded random source."""
    g = Game(grid, c.START_POSITION, random.Random(1))
    g.start()
    return g
