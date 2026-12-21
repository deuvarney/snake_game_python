import os
import random

# Select the dummy drivers before pygame is imported.
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pytest  # noqa: E402

from snake import constants as c  # noqa: E402
from snake.game import Game, Grid  # noqa: E402
from snake.layout import cell_rects  # noqa: E402


@pytest.fixture
def grid():
    rects = cell_rects(c.SCREEN_SIZE, c.LINE_WIDTH, c.CELL_SIZE)
    return Grid(columns=len(rects[0]), rows=len(rects))


@pytest.fixture
def game(grid):
    """A game in progress with a seeded random source."""
    g = Game(grid, c.START_POSITION, random.Random(1))
    g.start()
    return g
