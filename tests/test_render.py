"""Draw frames to an offscreen surface and check them."""

import random

import pygame
import pytest

from snake import constants as c
from snake.game import Direction, Game, Grid, Status
from snake.layout import cell_rects
from snake.menu import View, game_panel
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


# --- effects, pause and the messages -----------------------------------------------------------


def run_frames(renderer, game, count, progress=1.0, dt=16, start=0):
    now = start
    for _ in range(count):
        now += dt
        renderer.draw(game, progress, now)
    return now


def test_eating_bursts_the_apple_into_bits_as_the_head_arrives(renderer, game):
    game.snake = [(7, 4), (6, 4)]
    game.previous_snake = [(6, 4), (5, 4)]
    game.meals = [0]
    game.last_eaten = (7, 4)
    game.score = 1
    game.food = (10, 6)
    renderer.draw(game, 0.1, 0)
    renderer.draw(game, 0.5, 16)
    assert renderer.particles.items == []  # not yet
    renderer.draw(game, 0.85, 32)
    assert len(renderer.particles.items) == c.EAT_PARTICLES
    cx, cy = renderer._cell_centre((7, 4))
    assert all(abs(p.x - cx) < 20 and abs(p.y - cy) < 20 for p in renderer.particles.items)


def test_the_burst_happens_once_per_apple(renderer, game):
    game.snake = [(7, 4), (6, 4)]
    game.previous_snake = [(6, 4), (5, 4)]
    game.last_eaten = (7, 4)
    game.score = 1
    game.food = (10, 6)
    run_frames(renderer, game, 6, progress=0.9)
    first = renderer.particles.items[:]
    renderer.particles.clear()
    run_frames(renderer, game, 3, progress=0.95, start=200)
    assert not renderer.particles.items  # nothing new: the same apple isn't burst again
    assert first


def test_losing_flashes_shakes_and_throws_bits(renderer, game):
    game.status = Status.LOST
    renderer.draw(game, 1.0, 0)
    renderer.draw(game, 1.0, 16)
    assert renderer.particles.items
    assert renderer._shake_offset() != (0, 0)
    run_frames(renderer, game, 40)
    assert renderer._shake_offset() == (0, 0)


def snake_pixels(renderer, game):
    """How many sampled pixels in the snake's row (row 4) look like snake."""
    _, cy = centre(renderer, (6, 4))
    return sum(
        1
        for x in range(0, c.SCREEN_WIDTH, 3)
        for y in range(cy - 30, cy + 30, 3)
        if is_snake(renderer.screen.get_at((x, y)))
    )


def test_the_snake_falls_away_after_dying_until_it_is_gone(renderer, game):
    game.food = (0, 0)
    long_straight_snake(game)
    game.status = Status.LOST
    now = run_frames(renderer, game, 12)  # the white flash is over, the body not yet falling
    start = snake_pixels(renderer, game)
    assert start > 100
    now = run_frames(renderer, game, 30, start=now)  # part-way through falling away
    middle = snake_pixels(renderer, game)
    assert 0 < middle < start
    run_frames(renderer, game, 60, start=now)
    assert snake_pixels(renderer, game) == 0


def test_a_dead_snake_has_crosses_for_eyes(renderer, game):
    game.food = (0, 0)
    game.status = Status.LOST
    run_frames(renderer, game, 12)  # past the flash
    hx, hy = centre(renderer, (6, 4))
    dark = [
        renderer.screen.get_at((x, y))
        for x in range(hx - 8, hx + 24)
        for y in range(hy - 24, hy + 24)
        if renderer.screen.get_at((x, y)).r < 40 and renderer.screen.get_at((x, y)).g < 40
    ]
    assert dark  # the strokes of the crosses


def draw_with_panel(renderer, game, now_ms=0, progress=1.0):
    renderer.draw(game, progress, now_ms, View(panel=game_panel(game.status)))


def panel_visible(renderer):
    """Whether the dark menu panel is on screen: look just inside its top edge."""
    x = c.BOARD_ORIGIN[0] + c.BOARD_WIDTH // 2 - 170
    y = c.BOARD_ORIGIN[1] + c.PANEL_TOP + 6
    return renderer.screen.get_at((x, y)).r < 25


def test_the_game_over_panel_waits_for_the_death_animation(renderer, game):
    game.food = (0, 0)
    game.status = Status.LOST
    now = 0
    for _ in range(5):
        now += 16
        draw_with_panel(renderer, game, now)
    assert not panel_visible(renderer)
    for _ in range(60):
        now += 16
        draw_with_panel(renderer, game, now)
    assert panel_visible(renderer)


def test_the_title_panel_shows_before_the_game(renderer, game):
    game.status = Status.READY
    draw_with_panel(renderer, game)
    assert panel_visible(renderer)


def test_no_panel_is_drawn_while_playing(renderer, game):
    game.food = (0, 0)
    renderer.draw(game, 1.0, 0, View(panel=game_panel(game.status)))
    assert not panel_visible(renderer)


def test_pausing_darkens_the_board_and_shows_a_panel(renderer, game):
    game.food = (0, 0)
    run_frames(renderer, game, 1)
    probe = (c.BOARD_ORIGIN[0] + 10, c.BOARD_ORIGIN[1] + c.BOARD_HEIGHT - 20)
    lit = renderer.screen.get_at(probe)
    game.pause()
    draw_with_panel(renderer, game, 16)
    dimmed = renderer.screen.get_at(probe)
    assert dimmed.g < lit.g - 30
    assert panel_visible(renderer)


def test_pausing_does_not_clear_effects_and_resuming_does_not_restart_them(renderer, game):
    run_frames(renderer, game, 1)
    renderer.particles.burst(300, 300, [(255, 0, 0)], 5, life_ms=(5000, 5000))
    game.pause()
    run_frames(renderer, game, 1, start=16)
    game.resume()
    run_frames(renderer, game, 1, start=32)
    assert len(renderer.particles.items) == 5


def test_a_new_game_clears_the_death_animation(renderer, game):
    game.food = (0, 0)
    game.status = Status.LOST
    run_frames(renderer, game, 100)
    game.start()
    game.food = (0, 0)
    run_frames(renderer, game, 2, start=2000)
    assert renderer._death_ms is None
    assert snake_pixels(renderer, game) > 20


def test_winning_throws_confetti(renderer, game):
    game.status = Status.WON
    run_frames(renderer, game, 2)
    assert len(renderer.particles.items) >= c.WIN_PARTICLES - 5


def test_sound_off_is_shown_while_muted(renderer, game):
    game.food = (0, 0)
    renderer.draw(game, 1.0, 0, View(muted=False))
    plain = pygame.image.tobytes(renderer.screen, "RGB")
    renderer.draw(game, 1.0, 0, View(muted=True))
    assert pygame.image.tobytes(renderer.screen, "RGB") != plain


def test_the_difficulty_is_shown_in_the_score_bar(renderer, game):
    game.food = (0, 0)
    renderer.draw(game, 1.0, 0, View(difficulty=""))
    plain = pygame.image.tobytes(renderer.screen, "RGB")
    renderer.draw(game, 1.0, 0, View(difficulty="Expert"))
    assert pygame.image.tobytes(renderer.screen, "RGB") != plain


def test_the_snake_layer_is_cleared_between_frames(renderer, game):
    """The layer the snake is drawn on is reused, so what was drawn on it must not linger."""
    long_straight_snake(game)
    renderer.draw(game, 1.0, 0)
    tail = centre(renderer, (4, 4))
    assert is_snake(renderer.screen.get_at(tail))

    game.snake = [(9, 1), (10, 1)]  # a short snake elsewhere: the old body is gone
    game.previous_snake = [(8, 1), (9, 1)]
    renderer.draw(game, 1.0, 16)
    assert not is_snake(renderer.screen.get_at(tail))
    # and a snake bigger than any before still fits the reused layer
    game.snake = [(x, 4) for x in range(11, -1, -1)]
    game.previous_snake = game.snake[1:] + [(-1, 4)]
    renderer.draw(game, 1.0, 32)
    assert is_snake(renderer.screen.get_at(centre(renderer, (0, 4))))


def test_pixels_for_a_whole_path_match_one_at_a_time(renderer):
    path = [(0.5, 0.5), (3.25, 1.75), (6.0, 4.5), (11.5, 8.5), (0.5, 8.5)]
    fast = [v for point in renderer._pixels_many(path) for v in point]
    slow = [v for p in path for v in renderer._pixels(p)]
    assert fast == pytest.approx(slow)
