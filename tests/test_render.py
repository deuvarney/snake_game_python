"""Draw frames to an offscreen surface and check them."""

import random

import pygame
import pytest

from snake import constants as c
from snake import graphics as gfx
from snake.game import Direction, Game, Grid, Status
from snake.layout import cell_rects
from snake.menu import View, game_panel
from snake.motion import snake_path
from snake.render import Renderer
from snake.ui import panel_layout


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


def panel_visible(renderer, status):
    """Whether the dark menu panel for this status is on screen: look just inside its top edge."""
    rect = panel_layout(renderer.fonts, game_panel(status), renderer.board_rect).rect
    return renderer.screen.get_at((rect.left + 20, rect.top + 6)).r < 25


def test_the_game_over_panel_waits_for_the_death_animation(renderer, game):
    game.food = (0, 0)
    game.status = Status.LOST
    now = 0
    for _ in range(5):
        now += 16
        draw_with_panel(renderer, game, now)
    assert not panel_visible(renderer, Status.LOST)
    for _ in range(60):
        now += 16
        draw_with_panel(renderer, game, now)
    assert panel_visible(renderer, Status.LOST)


def test_the_title_panel_shows_before_the_game(renderer, game):
    game.status = Status.READY
    draw_with_panel(renderer, game)
    assert panel_visible(renderer, Status.READY)


def test_no_panel_is_drawn_while_playing(renderer, game):
    game.food = (0, 0)
    renderer.draw(game, 1.0, 0, View(panel=game_panel(game.status)))
    assert not panel_visible(renderer, Status.PAUSED)


def test_pausing_darkens_the_board_and_shows_a_panel(renderer, game):
    game.food = (0, 0)
    run_frames(renderer, game, 1)
    probe = (c.BOARD_ORIGIN[0] + 10, c.BOARD_ORIGIN[1] + c.BOARD_HEIGHT - 20)
    lit = renderer.screen.get_at(probe)
    game.pause()
    draw_with_panel(renderer, game, 16)
    dimmed = renderer.screen.get_at(probe)
    assert dimmed.g < lit.g - 30
    assert panel_visible(renderer, Status.PAUSED)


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


# --- graphics options -----------------------------------------------------------------------


def test_every_combination_of_graphics_options_draws(renderer, game):
    import itertools

    long_straight_snake(game)
    game.meals = [2]
    for combo in itertools.product(*(gfx.OPTIONS[o][1] for o in gfx.OPTIONS)):
        renderer.graphics = gfx.Graphics(**dict(zip(gfx.OPTIONS, combo, strict=True)))
        for status in (Status.PLAYING, Status.LOST):
            game.status = status
            renderer.draw(game, 0.5, 1000)
    assert renderer.screen.get_size() == c.SCREEN_SIZE


def test_the_snake_is_still_drawn_on_every_preset(renderer, game):
    long_straight_snake(game)
    for preset in gfx.PRESET_ORDER:
        renderer.graphics = gfx.Graphics()
        renderer.graphics.use_preset(preset)
        renderer.draw(game, 1.0, 0)
        assert is_snake(renderer.screen.get_at(centre(renderer, (7, 4)))), preset
        assert is_snake(renderer.screen.get_at(centre(renderer, (9, 4)))), preset


def shadow_pixel(renderer, game, mode):
    long_straight_snake(game)
    renderer.graphics = gfx.Graphics(shadow=mode)
    renderer.draw(game, 1.0, 0)
    x, y = centre(renderer, (7, 4))
    # below the body, in the shadow's reach (it is offset down and to the right)
    return renderer.screen.get_at(
        (x + c.SHADOW_OFFSET[0], y + c.BODY_RADIUS + c.SHADOW_OFFSET[1] - 4)
    )


def test_the_shadow_can_be_soft_simple_or_off(renderer, game):
    off = shadow_pixel(renderer, game, "off")
    simple = shadow_pixel(renderer, game, "simple")
    soft = shadow_pixel(renderer, game, "soft")
    assert simple.g < off.g and soft.g < off.g  # darker where the shadow falls


def test_without_effects_nothing_flies_and_the_screen_does_not_shake(renderer, game):
    renderer.graphics = gfx.Graphics(effects="off")
    game.status = Status.LOST
    renderer.draw(game, 1.0, 0)
    assert renderer.particles.items == [] and renderer._shake_offset() == (0, 0)
    renderer.graphics = gfx.Graphics(effects="full")
    renderer._last_status = Status.PLAYING
    renderer.draw(game, 1.0, 16)
    assert renderer.particles.items


def test_reduced_effects_make_fewer_bits(renderer, game):
    counts = {}
    for level in ("reduced", "full"):
        renderer.particles.clear()
        renderer.graphics = gfx.Graphics(effects=level)
        renderer._last_status = Status.PLAYING
        game.status = Status.LOST
        renderer.draw(game, 1.0, 0)
        counts[level] = len(renderer.particles.items)
    assert 0 < counts["reduced"] < counts["full"]


def test_reduced_motion_stops_the_shake_the_flash_and_the_flying_bits(renderer, game):
    renderer.reduced_motion = True
    game.status = Status.LOST
    renderer.draw(game, 1.0, 0)
    renderer.draw(game, 1.0, 16)
    assert renderer.particles.items == [] and renderer._shake_offset() == (0, 0)


def test_reduced_motion_stops_the_white_flash_when_dying(renderer, game):
    long_straight_snake(game)
    game.status = Status.LOST
    brightness = {}
    for reduced in (True, False):
        renderer._death_ms = None
        renderer._last_status = Status.PLAYING
        renderer.reduced_motion = reduced
        renderer.draw(game, 1.0, 0)
        renderer.draw(game, 1.0, 16)
        brightness[reduced] = sum(renderer.screen.get_at(centre(renderer, (6, 4)))[:3])
    assert brightness[False] > brightness[True] + 150


def test_reduced_motion_stops_the_win_confetti_and_the_apple_bursting(renderer, game):
    renderer.reduced_motion = True
    game.status = Status.WON
    renderer.draw(game, 1.0, 0)
    assert renderer.particles.items == []
    game.status = Status.PLAYING
    renderer._last_status = Status.PLAYING
    game.snake = [(7, 4), (6, 4)]
    game.previous_snake = [(6, 4), (5, 4)]
    game.meals = [0]
    game.last_eaten = (7, 4)
    game.score = 1
    game.food = (10, 6)
    renderer.draw(game, 0.1, 0)
    renderer.draw(game, 0.9, 16)
    assert renderer.particles.items == []


def test_with_reduced_motion_the_apple_does_not_bob(renderer, game):
    renderer.reduced_motion = True
    game.food = (10, 6)
    x, y = renderer._cell_centre(game.food)
    area = (x - 24, y - 30, 48, 48)
    pictures = []
    for now in (0, 600, 1250):
        renderer.draw(game, 1.0, now)
        pictures.append(pygame.image.tobytes(renderer.screen.subsurface(area), "RGB"))
    assert pictures[0] == pictures[1] == pictures[2]
    renderer.reduced_motion = False
    renderer.draw(game, 1.0, 0)
    first = pygame.image.tobytes(renderer.screen.subsurface(area), "RGB")
    renderer.draw(game, 1.0, 600)
    assert pygame.image.tobytes(renderer.screen.subsurface(area), "RGB") != first


def test_the_colour_blind_palette_changes_the_snake_and_the_apple(renderer, game):
    long_straight_snake(game)
    game.food = (0, 8)
    renderer.draw(game, 1.0, 0)
    standard_body = renderer.screen.get_at(centre(renderer, (6, 4)))
    standard_apple = renderer.apple
    renderer.set_palette("colour_blind")
    renderer.draw(game, 1.0, 0)
    body = renderer.screen.get_at(centre(renderer, (6, 4)))
    assert body.b > body.r and body.b > body.g  # blue, where it was green
    assert standard_body.g > standard_body.b
    assert renderer.apple is not standard_apple
    assert renderer.apple.get_width() > standard_apple.get_width()  # room for the ring
    renderer.set_palette("colour_blind")  # the same again does not make another
    kept = renderer.apple
    renderer.set_palette("colour_blind")
    assert renderer.apple is kept
    renderer.set_palette("standard")
    assert renderer.apple.get_width() == standard_apple.get_width()


def test_the_colour_blind_apple_has_a_white_ring_round_it(renderer):
    renderer.set_palette("colour_blind")
    apple = renderer.apple
    middle = apple.get_height() // 2
    ring = [apple.get_at((x, middle)) for x in range(apple.get_width())]
    assert any(p.a > 200 and min(p[:3]) > 240 for p in ring)  # white
    assert any(p.a > 200 and max(p[:3]) < 60 for p in ring)  # and a dark edge outside it


def test_without_smooth_edges_the_snake_is_drawn_at_one_to_one(renderer, game):
    long_straight_snake(game)
    renderer.graphics = gfx.Graphics(smooth_edges="off")
    renderer.draw(game, 1.0, 0)
    assert renderer._scale == 1
    renderer.graphics = gfx.Graphics(smooth_edges="on")
    renderer.draw(game, 1.0, 16)
    assert renderer._scale == c.SUPERSAMPLE


def tongue_pixels(renderer, game, face):
    """How many bright-red tongue pixels show on a frame in which the tongue is out."""
    renderer.graphics = gfx.Graphics(face=face)
    renderer.face.flick()
    for t in range(1, 9):  # let it come out
        renderer.draw(game, 1.0, 16 * t)
    return sum(
        1
        for x in range(c.SCREEN_WIDTH)
        for y in range(c.HUD_HEIGHT, c.SCREEN_HEIGHT)
        if (p := renderer.screen.get_at((x, y))).r > 200 and p.g < 90 and p.b < 110
    )


def test_a_simple_face_has_no_tongue_and_a_full_one_does(renderer, game):
    long_straight_snake(game)
    game.food = None  # so that the apple's red is not mistaken for a tongue
    assert tongue_pixels(renderer, game, "full") > 10
    assert tongue_pixels(renderer, game, "simple") == 0


def test_the_pause_dimming_is_made_once_and_does_dim(renderer, game):
    game.food = (0, 0)
    renderer.draw(game, 1.0, 0)
    bright = renderer.screen.get_at((c.SCREEN_WIDTH // 2, c.SCREEN_HEIGHT - 30))
    game.status = Status.PAUSED
    renderer.draw(game, 1.0, 16)
    shade = renderer._shade
    dimmed = renderer.screen.get_at((c.SCREEN_WIDTH // 2, c.SCREEN_HEIGHT - 30))
    renderer.draw(game, 1.0, 32)
    assert renderer._shade is shade
    assert dimmed.g < bright.g


def test_the_frame_rate_readout_is_drawn_only_when_asked(renderer, game):
    from snake.menu import View

    renderer.draw(game, 1.0, 0, View())
    bare = pygame.image.tobytes(renderer.screen, "RGB")
    renderer.draw(game, 1.0, 0, View(stats="60 fps   draw 5.0 ms (worst 6.0)   snake 3"))
    assert pygame.image.tobytes(renderer.screen, "RGB") != bare
    strip = pygame.Rect(0, c.STATS_Y - 8, c.SCREEN_WIDTH, 16)
    renderer.draw(game, 1.0, 16, View())
    quiet = pygame.image.tobytes(renderer.screen.subsurface(strip), "RGB")
    renderer.draw(game, 1.0, 16, View(stats="60 fps"))
    assert pygame.image.tobytes(renderer.screen.subsurface(strip), "RGB") != quiet


# --- the on-screen arrows -------------------------------------------------------------------


def test_the_arrows_are_drawn_only_when_asked_and_a_pressed_one_looks_different(renderer, game):
    from snake.menu import View
    from snake.touch import dpad_buttons

    game.food = (0, 0)
    # a plain spot: inside the button, clear of its rounded corners and its arrow
    spot = {d: (r[0] + 9, r[1] + r[3] // 2) for d, r in dpad_buttons(c.SCREEN_SIZE).items()}

    renderer.draw(game, 1.0, 0, View())
    bare = {d: renderer.screen.get_at(p)[:3] for d, p in spot.items()}
    renderer.draw(game, 1.0, 16, View(dpad=True))
    shown = {d: renderer.screen.get_at(p)[:3] for d, p in spot.items()}
    assert all(shown[d] != bare[d] for d in spot)

    renderer.draw(game, 1.0, 32, View(dpad=True, dpad_pressed=Direction.UP))
    pressed = {d: renderer.screen.get_at(p)[:3] for d, p in spot.items()}
    assert pressed[Direction.UP] != shown[Direction.UP]
    assert all(pressed[d] == shown[d] for d in spot if d is not Direction.UP)


def test_the_arrows_are_translucent_so_the_apple_shows_through(renderer, game):
    from snake.menu import View
    from snake.touch import dpad_buttons

    x, y, w, h = dpad_buttons(c.SCREEN_SIZE)[Direction.LEFT]
    game.food = (c.COLUMNS - 3, c.ROWS - 2)
    probe = (x + w // 2, y + h // 2 + 18)
    renderer.draw(game, 1.0, 0, View())
    under = renderer.screen.get_at(probe)[:3]
    renderer.draw(game, 1.0, 16, View(dpad=True))
    over = renderer.screen.get_at(probe)[:3]
    assert over != under
    assert sum(abs(a - b) for a, b in zip(over, under, strict=True)) < 3 * 255 * 0.5


# --- body smoothness, and where the arrows go -------------------------------------------------


def circles_drawn(renderer, game, smoothness, monkeypatch):
    """How many circles one frame of the snake takes at this smoothness."""
    long_straight_snake(game)
    renderer.graphics = gfx.Graphics(smoothness=smoothness)
    calls = []
    real = pygame.draw.circle
    monkeypatch.setattr(pygame.draw, "circle", lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    renderer.draw(game, 0.5, 0)
    monkeypatch.setattr(pygame.draw, "circle", real)
    return len(calls)


def test_a_coarser_body_is_drawn_with_fewer_circles(renderer, game, monkeypatch):
    counts = {
        smoothness: circles_drawn(renderer, game, smoothness, monkeypatch)
        for smoothness in ("fine", "normal", "coarse")
    }
    assert counts["fine"] > counts["normal"] > counts["coarse"]
    assert counts["coarse"] < counts["fine"] * 0.75  # a real saving (the head and spots stay)


def test_the_snake_still_covers_its_whole_body_at_every_smoothness(renderer, game):
    long_straight_snake(game)
    for smoothness in ("fine", "normal", "coarse"):
        renderer.graphics = gfx.Graphics(smoothness=smoothness)
        renderer.draw(game, 1.0, 0)
        for cell in ((9, 4), (7, 4), (5, 4), (4, 4)):
            assert is_snake(renderer.screen.get_at(centre(renderer, cell))), (smoothness, cell)


def test_a_stride_keeps_the_same_distance_between_the_circles_it_uses():
    stride = Renderer._stride
    assert stride(2, c.PATH_SPACING) == 2 and stride(3, c.PATH_SPACING) == 3
    assert stride(2, c.PATH_SPACING * 2) == 1  # twice as far apart already
    assert stride(1, c.PATH_SPACING * 2) == 1  # never below one
    assert stride(3, c.PATH_SPACING * 2) == 2


def test_the_arrows_are_drawn_on_the_chosen_side_and_at_the_chosen_size(renderer, game):
    from snake.menu import View

    game.food = (0, 0)
    for side in ("left", "right"):
        for size in ("small", "medium", "large"):
            renderer.pad_side, renderer.pad_size = side, size
            rects = renderer.dpad_rects
            assert rects[Direction.UP][2] == c.DPAD_SIZES[size]
            renderer.draw(game, 1.0, 0, View())
            bare = renderer.screen.copy()
            renderer.draw(game, 1.0, 16, View(dpad=True))
            x, y, w, h = rects[Direction.RIGHT]
            probe = (x + 9, y + h // 2)  # inside the right arrow, clear of its corners and arrow
            assert renderer.screen.get_at(probe)[:3] != bare.get_at(probe)[:3], (side, size)
            # the same spot on the other side of the window is left alone
            mirror = (c.SCREEN_WIDTH - 1 - probe[0], probe[1])
            assert renderer.screen.get_at(mirror)[:3] == bare.get_at(mirror)[:3], (side, size)


def test_the_joystick_draws_a_base_and_a_knob_that_follows_the_thumb(renderer, game):
    from snake import touch

    game.food = (0, 0)
    size = c.DPAD_SIZES["medium"]
    cx, cy = touch.joystick_centre(c.SCREEN_SIZE, "right", size)
    radius = touch.joystick_radius(size)
    rim = (round(cx), round(cy - radius * 0.93))  # the base's edge ring
    side_spot = (round(cx + 40), round(cy))
    renderer.draw(game, 1.0, 16, View())
    bare_rim, bare_side = renderer.screen.get_at(rim), renderer.screen.get_at(side_spot)
    renderer.draw(game, 1.0, 32, View(joystick=True))
    assert renderer.screen.get_at(rim) != bare_rim  # the base is there
    at_rest_side = renderer.screen.get_at(side_spot)
    renderer.draw(game, 1.0, 48, View(joystick=True, stick=(40, 0)))
    assert renderer.screen.get_at(side_spot) != at_rest_side  # the knob has moved there
    assert renderer.screen.get_at(side_spot) != bare_side


def test_the_joystick_sprites_are_made_once_for_each_size_used(renderer, game):
    for t in range(3):
        renderer.draw(game, 1.0, 16 * t, View(joystick=True))
    assert len(renderer._joystick_sprites) == 1
    renderer.pad_size = "large"
    renderer.draw(game, 1.0, 64, View(joystick=True))
    assert len(renderer._joystick_sprites) == 2


# --- the developer overlay ------------------------------------------------------------------------------


def frame_bytes(renderer):
    return pygame.image.tobytes(renderer.screen, "RGB")


def test_the_debug_overlay_is_off_unless_the_view_asks_for_it(renderer, game):
    long_straight_snake(game)
    renderer.draw(game, 0.5, 0, View())
    plain = frame_bytes(renderer)
    renderer.draw(game, 0.5, 0, View(debug=("one line",)))
    assert frame_bytes(renderer) != plain
    renderer.draw(game, 0.5, 0, View())
    assert frame_bytes(renderer) == plain


def test_the_debug_overlay_marks_the_grid_the_path_and_the_food(renderer, game):
    long_straight_snake(game)
    game.food = (0, 8)
    renderer.draw(game, 0.5, 0, View(debug=()))
    screen = renderer.screen
    # the pink dot of the path's head, on the head's own point
    head_x, head_y = renderer._pixels_many(renderer._debug_path[:1])[0]
    assert screen.get_at((round(head_x), round(head_y)))[:3] == c.DEBUG_PATH
    # the white cross over the food's cell
    fx, fy = renderer._cell_centre(game.food)
    assert screen.get_at((round(fx), round(fy)))[:3] == c.DEBUG_FOOD
    # and a grid line along a cell's edge
    left, top, _, _ = renderer.rects[2][3]
    assert screen.get_at((left + 10, top))[:3] == c.DEBUG_GRID


def test_the_debug_text_is_drawn_inside_the_board(renderer, game):
    renderer.draw(game, 1.0, 0, View(debug=("a line of words", "and another")))
    top_left = pygame.Rect(renderer.board_rect.left, renderer.board_rect.top, 200, 36)
    plain = pygame.Surface(top_left.size)
    renderer.draw(game, 1.0, 16, View())
    plain.blit(renderer.screen, (0, 0), top_left)
    renderer.draw(game, 1.0, 32, View(debug=("a line of words", "and another")))
    shown = pygame.Surface(top_left.size)
    shown.blit(renderer.screen, (0, 0), top_left)
    assert pygame.image.tobytes(shown, "RGB") != pygame.image.tobytes(plain, "RGB")


# --- experiments: fast scaling and the tilted camera --------------------------------------------


def frame_bytes(renderer):
    return pygame.image.tobytes(renderer.screen, "RGB")


@pytest.mark.parametrize("length", [1, 6, 30])
@pytest.mark.parametrize("graphics", ["high", "medium", "low"])
def test_scaling_the_snake_in_tiles_draws_exactly_what_scaling_it_whole_does(
    renderer, game, length, graphics
):
    from snake import dev

    long = dev.long_snake(game.grid, length)
    if long:
        game.start(*long)
    game.previous_snake = list(game.snake)
    renderer.graphics.use_preset(graphics)
    renderer.draw(game, 0.5, 100)
    whole = frame_bytes(renderer)
    renderer.tiled_scaling = True
    renderer.draw(game, 0.5, 100)
    assert frame_bytes(renderer) == whole


def test_tiles_also_match_through_the_death_flash_and_a_wrapped_edge(renderer, game):
    game.wrap = True
    game.snake = [(0, 4), (11, 4), (10, 4), (9, 4)]
    game.previous_snake = [(11, 4), (10, 4), (9, 4), (8, 4)]
    game.food = (3, 3)
    renderer.draw(game, 0.5, 100)
    whole = frame_bytes(renderer)
    renderer.tiled_scaling = True
    renderer.draw(game, 0.5, 100)
    assert frame_bytes(renderer) == whole
    game.status = Status.LOST
    renderer.tiled_scaling = False
    renderer.draw(game, 1.0, 120)
    renderer.draw(game, 1.0, 140)  # the white flash
    whole = frame_bytes(renderer)
    renderer.tiled_scaling = True
    renderer.draw(game, 1.0, 140)
    assert frame_bytes(renderer) == whole


def test_the_tilted_camera_changes_the_board_and_leaves_the_score_bar_alone(renderer, game):
    long_straight_snake(game)
    renderer.draw(game, 1.0, 0)
    flat = renderer.screen.copy()
    renderer.camera = "tilted"
    renderer.draw(game, 1.0, 0)
    tilted = renderer.screen
    top = c.BOARD_ORIGIN[1]
    bar = pygame.Rect(0, 0, c.SCREEN_SIZE[0], top)
    assert pygame.image.tobytes(flat.subsurface(bar), "RGB") == pygame.image.tobytes(
        tilted.subsurface(bar), "RGB"
    )
    assert pygame.image.tobytes(flat, "RGB") != frame_bytes(renderer)
    # the far corners of the board are frame now: the board narrows toward the top
    assert tuple(tilted.get_at((c.BOARD_ORIGIN[0] + 4, c.BOARD_ORIGIN[1] + 4)))[:3] == c.FRAME


def test_the_tilt_covers_every_row_once_and_narrows_toward_the_far_edge():
    plan = Renderer._plan_tilt(692, 500)
    assert plan[0][0] == 0
    for before, after in zip(plan, plan[1:], strict=False):
        assert before[0] + before[1] == after[0]  # the flat picture, taken in order
        assert before[3] + before[4] <= after[3] + 1  # laid out downward, without gaps going up
        assert before[2] <= after[2]  # wider toward the near edge
    last = plan[-1]
    assert last[3] + last[4] == 500 and last[2] == 692
    assert plan[0][2] < 0.8 * 692
