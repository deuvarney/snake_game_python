"""Draw frames to an offscreen surface and check them."""

import random

import pygame
import pytest

from snake import constants as c
from snake.game import Direction, Game, Grid, Status
from snake.layout import cell_rects
from snake.motion import snake_path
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


def is_snake(pixel):
    return pixel.g > pixel.r + 30 and pixel.g > pixel.b + 30


def long_straight_snake(game):
    game.snake = [(9, 4), (8, 4), (7, 4), (6, 4), (5, 4), (4, 4)]
    game.previous_snake = [(8, 4), (7, 4), (6, 4), (5, 4), (4, 4), (3, 4)]
    game.food = (0, 0)
    game.last_eaten = None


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


def mark_offsets(renderer, game, progress):
    """How far behind the head, in pixels, the dark spots along the spine are (30 to 170 px back)."""
    renderer.draw(game, progress, 0)
    head_x, y = renderer._pixels(snake_path(game.previous_snake, game.snake, progress, False)[0])
    row = int(y) - 2

    def is_mark(x):
        p = renderer.screen.get_at((x, row))
        r, g, b = c.MARK_COLOUR
        return abs(p.r - r) < 6 and abs(p.g - g) < 8 and abs(p.b - b) < 8

    xs = [x for x in range(int(head_x) - 170, int(head_x) - 30) if is_mark(x)]
    spots, run = [], []
    for x in xs:  # one spot is a run of neighbouring pixels: keep its middle
        if run and x != run[-1] + 1:
            spots.append(run)
            run = []
        run.append(x)
    if run:
        spots.append(run)
    return [round(head_x - (r[0] + r[-1]) / 2) for r in spots]


def test_the_markings_ride_along_with_the_snake_rather_than_staying_on_the_board(renderer, game):
    long_straight_snake(game)
    early = mark_offsets(renderer, game, 0.0)
    later = mark_offsets(renderer, game, 0.6)
    assert len(early) >= 3
    assert early == pytest.approx(later, abs=1)  # the same distances behind the head


def test_markings_follow_the_body_round_a_corner(renderer, game):
    game.snake = [(9, 3), (9, 4), (8, 4), (7, 4), (6, 4), (5, 4)]
    game.previous_snake = [(9, 4), (8, 4), (7, 4), (6, 4), (5, 4), (4, 4)]
    game.food = (0, 0)
    renderer.draw(game, 1.0, 0)  # no error, and the part of the body before the corner is drawn
    x, y = centre(renderer, (9, 3))
    assert is_snake(renderer.screen.get_at((x, y + c.BODY_RADIUS - 6)))


# --- the face ------------------------------------------------------------------------------


def red_pixels(renderer, box):
    return [
        (x, y)
        for x in range(box.left, box.right)
        for y in range(box.top, box.bottom)
        if renderer.screen.get_at((x, y)).r > 200 and renderer.screen.get_at((x, y)).g < 90
    ]


def test_the_tongue_shows_ahead_of_the_head_when_it_flicks(renderer, game):
    game.food = (0, 8)
    renderer.draw(game, 1.0, 0)
    hx, hy = centre(renderer, (6, 4))
    ahead = pygame.Rect(hx + c.HEAD_RADIUS + 4, hy - 12, 24, 24)
    assert not red_pixels(renderer, ahead)

    renderer.face.flick()
    renderer.draw(game, 1.0, 16)
    renderer.draw(game, 1.0, 200)
    assert renderer.face.tongue > 0.9
    assert red_pixels(renderer, ahead)


def test_eating_makes_the_snake_flick_its_tongue(renderer, game):
    game.food = (7, 4)
    renderer.draw(game, 1.0, 0)
    game.step()  # eats
    assert game.score == 1
    renderer.draw(game, 0.0, 16)
    renderer.draw(game, 0.0, 100)
    assert renderer.face.tongue > 0


def test_the_face_timers_do_not_jump_after_a_long_pause(renderer, game):
    renderer.draw(game, 1.0, 0)
    renderer.draw(game, 1.0, 60_000)
    assert renderer.face.time_ms <= c.FACE_MAX_DT_MS


def test_the_eyes_follow_the_food_on_screen(renderer, game):
    game.food = (6, 0)  # straight up from the head
    for now in range(0, 800, 16):
        renderer.draw(game, 1.0, now)
    assert renderer.face.look[1] < -0.9


# --- digestion -----------------------------------------------------------------------------


def test_the_body_swells_where_a_meal_is(renderer, game):
    long_straight_snake(game)
    # A meal two cells back from the head is in cell (7, 4); look just past the normal body edge.
    x, y = centre(renderer, (7, 4))
    probe = (x, y - c.BODY_RADIUS - 3)

    game.meals = []
    renderer.draw(game, 1.0, 0)
    assert not is_snake(renderer.screen.get_at(probe))

    game.meals = [2]
    renderer.draw(game, 1.0, 0)
    assert is_snake(renderer.screen.get_at(probe))


def test_the_swelling_stays_on_its_cell_while_the_body_glides_through_it(renderer, game):
    # A meal moves one cell down the body each move, while the snake moves one cell along the
    # board: so on the board it stays where the food was eaten, all through the move.
    long_straight_snake(game)
    game.meals = [3]  # in cell (6, 4) at the end of the move, and also at its start
    x, y = centre(renderer, (6, 4))
    probe = (x, y - c.BODY_RADIUS - 3)
    for progress in (0.0, 0.25, 0.5, 0.75, 1.0):
        renderer.draw(game, progress, 0)
        assert is_snake(renderer.screen.get_at(probe)), progress

    game.meals = [4]  # the next cell back: it is not under the probe
    renderer.draw(game, 1.0, 0)
    assert not is_snake(renderer.screen.get_at(probe))


def red_around(renderer, position):
    cx, cy = centre(renderer, position)
    pixels = [
        renderer.screen.get_at((cx + dx, cy + dy))
        for dx in range(-14, 15, 2)
        for dy in range(-22, 10, 2)
    ]
    return sum(1 for p in pixels if p.r > 190 and p.g < 110)


def test_the_apple_that_was_just_eaten_shrinks_away_as_the_head_arrives(renderer, game):
    game.snake = [(6, 4), (5, 4)]
    game.previous_snake = [(5, 4), (4, 4)]
    game.meals = [0]
    game.last_eaten = (6, 4)
    game.food = (10, 6)
    renderer.draw(game, 0.0, 0)
    start = red_around(renderer, (6, 4))
    renderer.draw(game, 0.6, 0)
    middle = red_around(renderer, (6, 4))
    renderer.draw(game, 1.0, 0)
    end = red_around(renderer, (6, 4))
    assert start > middle > end == 0


def test_the_new_apple_grows_in_after_eating(renderer, game):
    game.snake = [(6, 4), (5, 4)]
    game.previous_snake = [(5, 4), (4, 4)]
    game.meals = [0]
    game.last_eaten = (6, 4)
    game.food = (10, 6)
    renderer.draw(game, 0.1, 0)
    small = red_around(renderer, (10, 6))
    renderer.draw(game, 1.0, 0)
    full = red_around(renderer, (10, 6))
    assert 0 <= small < full
