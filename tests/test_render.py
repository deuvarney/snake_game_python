"""Draw frames to an offscreen surface and check them."""

import random

import pygame
import pytest

from snake import constants as c
from snake.game import Direction, Game, Grid, Status
from snake.layout import cell_rects
from snake.render import Renderer


@pytest.fixture
def renderer():
    pygame.init()
    screen = pygame.display.set_mode(c.SCREEN_SIZE)
    rects = cell_rects(c.COLUMNS, c.ROWS, c.CELL_SIZE, c.GAP, c.BOARD_ORIGIN)
    return Renderer(screen, rects)


@pytest.fixture
def game():
    g = Game(Grid(c.COLUMNS, c.ROWS), c.START_POSITION, random.Random(1))
    g.start()
    return g


def centre(renderer, position):
    return tuple(int(v) for v in renderer._cell_centre(position))


def test_every_state_draws_without_error(renderer, game):
    for status in Status:
        game.status = status
        for progress in (0.0, 0.5, 1.0):
            renderer.draw(game, progress, now_ms=1234)


def test_a_snake_that_fills_the_board_draws(renderer, game):
    game.snake = game.grid.positions()
    game.previous_snake = list(game.snake)
    game.food = None
    game.status = Status.WON
    renderer.draw(game, 1.0, 0)


def test_the_head_is_drawn_in_green_where_the_snake_is(renderer, game):
    game.food = (0, 0)
    renderer.draw(game, 1.0, 0)
    r, g, b, _ = renderer.screen.get_at(centre(renderer, (6, 4)))
    assert g > r and g > b


def test_the_food_is_drawn_in_red(renderer, game):
    game.food = (2, 2)
    renderer.draw(game, 1.0, 0)
    cx, cy = centre(renderer, (2, 2))
    reds = [
        renderer.screen.get_at((cx + dx, cy + dy))
        for dx in range(-6, 7, 3)
        for dy in range(-12, 4, 3)
    ]
    assert any(p.r > 180 and p.g < 110 for p in reds)


def test_the_snake_moves_across_the_screen_as_progress_grows(renderer, game):
    game.food = (0, 0)
    game.steer(Direction.RIGHT)
    game.step()  # head from (6, 4) to (7, 4)
    probe = centre(renderer, (7, 4))
    probe = (probe[0] + c.BODY_RADIUS - 3, probe[1])  # near the far edge of the new cell

    def is_snake(p):
        return p.g > p.r + 30 and p.g > p.b + 30

    renderer.draw(game, 0.0, 0)
    assert not is_snake(renderer.screen.get_at(probe))
    renderer.draw(game, 1.0, 0)
    assert is_snake(renderer.screen.get_at(probe))


def test_the_food_bobs(renderer, game):
    game.food = (2, 2)
    frames = []
    for now in (0, 312):  # a quarter of a bob apart at 0.8 bobs per second: bottom and top
        renderer.draw(game, 1.0, now)
        frames.append(renderer.screen.copy())
    assert pygame.image.tobytes(frames[0], "RGB") != pygame.image.tobytes(frames[1], "RGB")
