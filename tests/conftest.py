import os
import random

# Select the dummy drivers before pygame (and so main.py) is imported.
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pytest  # noqa: E402


@pytest.fixture
def m():
    """The game module, imported headless with the randomness seeded."""
    random.seed(1)
    import main

    return main


@pytest.fixture
def game(m):
    random.seed(1)
    g = m.Game()
    g.start(running=True)
    yield g
    g.stop_snake_position_timer()


def place_snake(m, game, cells):
    """Put the snake on the given (x, y) cells, head first."""
    game.snake.cells_rects = [m.get_cell_rect(m.all_grid_cells, x, y) for x, y in cells]


def place_food(m, game, x, y):
    game.food.rect = m.get_cell_rect(m.all_grid_cells, x, y)
