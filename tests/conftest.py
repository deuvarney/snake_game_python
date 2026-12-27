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


@pytest.fixture(autouse=True)
def seeded_randomness(monkeypatch):
    """Every unseeded `random.Random()` the game makes (the food, the bits and the face) starts
    from the same seed, so a test cannot pass or fail by where the food happened to land. (One
    that played into the wall, with the food straight ahead on the way, ended in the initials
    page about one run in twenty.) A test that gives its own seed gets that one."""
    real = random.Random
    monkeypatch.setattr(random, "Random", lambda *seed: real(*seed) if seed else real(0))


@pytest.fixture
def grid():
    return Grid(c.COLUMNS, c.ROWS)


@pytest.fixture
def game(grid):
    """A game in progress with a seeded random source."""
    g = Game(grid, c.START_POSITION, random.Random(1))
    g.start()
    return g
