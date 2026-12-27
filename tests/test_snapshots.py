"""Frame snapshots: render a few screens offscreen and compare them with stored pictures.

A visual change then shows up in review as a changed PNG in tests/snapshots/. Pictures are
compared with a small tolerance (smoothing and text can differ by a shade between machines), so
a test fails on a real change and not on a rounding. After a change that is meant, regenerate:

    uv run pytest tests/test_snapshots.py --update-snapshots

and look at the new pictures before committing them. A failing test writes what it drew and a
picture of the difference (white where it differs) to a temporary folder named in the message.
"""

import random
from pathlib import Path

import pygame
import pytest

from snake import constants as c
from snake import dev
from snake.game import Direction, Game, Grid, Status
from snake.layout import cell_rects
from snake.menu import TITLE_FOOTER, View, game_panel, initials_panel, scores_panel, settings_panel
from snake.render import Renderer
from snake.scores import Entry
from snake.settings import Difficulty, Settings
from snake.shape import TALL, WIDE

SNAPSHOTS = Path(__file__).parent / "snapshots"
CHANNEL_TOLERANCE = 12  # how far one colour channel may differ (of 255) and still be the same
BAD_PIXEL_SHARE = 0.002  # and what share of the picture may differ by more than that


def difference(expected: pygame.Surface, actual: pygame.Surface):
    """(the share of pixels that differ by more than the tolerance, a picture of where)."""
    a = pygame.image.tobytes(expected, "RGB")
    b = pygame.image.tobytes(actual, "RGB")
    width, height = expected.get_size()
    bad = bytearray(width * height)
    count = 0
    if a != b:
        for i in range(width * height):
            j = i * 3
            if (
                abs(a[j] - b[j]) > CHANNEL_TOLERANCE
                or abs(a[j + 1] - b[j + 1]) > CHANNEL_TOLERANCE
                or abs(a[j + 2] - b[j + 2]) > CHANNEL_TOLERANCE
            ):
                bad[i] = 255
                count += 1
    picture = pygame.image.frombytes(
        bytes(v for v in bad for _ in range(3)), (width, height), "RGB"
    )
    return count / (width * height), picture


@pytest.fixture
def check(request, tmp_path):
    update = request.config.getoption("--update-snapshots")

    def check(name: str, surface: pygame.Surface) -> None:
        path = SNAPSHOTS / f"{name}.png"
        if update:
            SNAPSHOTS.mkdir(exist_ok=True)
            pygame.image.save(surface, str(path))
            return
        assert path.exists(), f"no snapshot {path.name}: run with --update-snapshots, then look"
        expected = pygame.image.load(str(path))
        assert expected.get_size() == surface.get_size(), f"{name} changed size"
        share, picture = difference(expected, surface)
        if share > BAD_PIXEL_SHARE:
            pygame.image.save(surface, str(tmp_path / f"{name}.actual.png"))
            pygame.image.save(picture, str(tmp_path / f"{name}.diff.png"))
            pytest.fail(f"{name}: {share:.2%} of the picture differs; see {tmp_path}")

    return check


# --- scenes ---------------------------------------------------------------------------------------------


def scene(shape=WIDE):
    """A renderer and a game, both with fixed random sources, so every run draws the same."""
    pygame.init()
    screen = pygame.display.set_mode(shape.screen_size)
    rects = cell_rects(shape.columns, shape.rows, c.CELL_SIZE, c.GAP, shape.board_origin)
    renderer = Renderer(screen, rects, random.Random(7), shape)
    game = Game(Grid(shape.columns, shape.rows), shape.start, random.Random(1))
    return renderer, game


def frames(renderer, game, count, view=None, progress=1.0, start=0, step=16):
    """Draw this many frames, `step` ms apart, and say what time it is after them."""
    now = start
    for _ in range(count):
        renderer.draw(game, progress, now, view)
        now += step
    return now


def place(game, snake, previous=None, food=(10, 7), meals=()):
    game.snake = list(snake)
    game.previous_snake = list(previous or snake)
    game.food = food
    game.meals = list(meals)


def test_the_title(check):
    renderer, game = scene()
    game.food = (9, 6)
    view = View(game_panel(Status.READY), "Regular", footer=TITLE_FOOTER)
    frames(renderer, game, 3, view)
    check("title", renderer.screen)


def test_the_title_on_a_tall_board(check):
    renderer, game = scene(TALL)
    game.food = (5, 11)
    view = View(game_panel(Status.READY), "Regular", footer=TITLE_FOOTER)
    frames(renderer, game, 3, view)
    check("title_tall", renderer.screen)


def test_the_settings_page(check):
    renderer, game = scene()
    view = View(settings_panel(Settings()), "Regular", button="close")
    frames(renderer, game, 3, view)
    check("settings", renderer.screen)


def test_the_best_scores_page(check):
    renderer, game = scene()
    table = [Entry(42, "ABC", "2026-12-20"), Entry(31, "XYZ", "2026-12-23"), Entry(12, "QRS", "")]
    view = View(scores_panel(Difficulty.HARD, True, table), "Regular", button="close")
    frames(renderer, game, 3, view)
    check("scores", renderer.screen)


def test_the_initials_page(check):
    renderer, game = scene()
    view = View(initials_panel("MWQ", 42, 3), "Regular", button="close")
    frames(renderer, game, 3, view)
    check("initials", renderer.screen)


def test_a_paused_game_with_the_get_ready_count(check):
    renderer, game = scene()
    game.start()
    place(game, [(7, 4), (6, 4), (5, 4), (4, 4)], food=(10, 6))
    game.pause()
    view = View(None, "Regular", button="close", countdown=(2, 0.3))
    frames(renderer, game, 3, view)
    check("paused_count", renderer.screen)


def test_a_snake_turning_a_corner_mid_move(check):
    renderer, game = scene()
    game.start()
    place(
        game,
        [(5, 3), (5, 4), (4, 4), (3, 4), (2, 4)],
        previous=[(5, 4), (4, 4), (3, 4), (2, 4), (1, 4)],
        food=(10, 7),
    )
    frames(renderer, game, 2, View(difficulty="Regular", button="menu"), progress=0.5)
    check("corner", renderer.screen)


def test_a_meal_swelling_the_body(check):
    renderer, game = scene()
    game.start()
    place(
        game,
        [(8, 4), (7, 4), (6, 4), (5, 4), (4, 4), (3, 4), (2, 4)],
        previous=[(7, 4), (6, 4), (5, 4), (4, 4), (3, 4), (2, 4), (1, 4)],
        meals=[1, 3],
        food=(10, 7),
    )
    game.score = 2
    frames(renderer, game, 2, View(difficulty="Regular", button="menu"), progress=0.5)
    check("meal", renderer.screen)


def test_a_long_snake_with_a_tapered_tail(check):
    renderer, game = scene()
    game.start()
    made = dev.long_snake(game.grid, 40)
    assert made is not None
    game.start(*made, (11, 8))
    frames(renderer, game, 2, View(difficulty="Regular", button="menu"), progress=0.5)
    check("long_snake", renderer.screen)


def test_the_debug_overlay(check):
    renderer, game = scene()
    made = dev.long_snake(game.grid, 20)
    assert made is not None
    game.start(*made, (11, 8))
    view = View(
        difficulty="Regular", button="menu", debug=("move 250 ms", "playing, progress 0.50")
    )
    frames(renderer, game, 2, view, progress=0.5)
    check("debug_overlay", renderer.screen)


def test_the_colour_blind_colours(check):
    renderer, game = scene()
    renderer.set_palette("colour_blind")
    game.start()
    place(game, [(7, 4), (6, 4), (5, 4), (5, 5), (5, 6)], food=(9, 3))
    frames(renderer, game, 2, View(difficulty="Regular", button="menu"))
    check("colour_blind", renderer.screen)


def test_dying_partway_through_the_animation(check):
    renderer, game = scene()
    game.start()
    place(game, [(7, 4), (6, 4), (5, 4), (4, 4), (3, 4), (2, 4)], food=(10, 7))
    game.status = Status.LOST
    now = frames(renderer, game, 1, View(difficulty="Regular"))  # the moment it dies
    frames(renderer, game, 40, View(difficulty="Regular"), start=now)  # and 640 ms later
    check("dying", renderer.screen)


def test_the_game_over_panel(check):
    renderer, game = scene()
    game.start()
    place(game, [(7, 4), (6, 4), (5, 4)], food=(10, 7))
    game.score = 7
    game.status = Status.LOST
    view = View(game_panel(Status.LOST, score=7), "Regular")
    now = 0
    while not renderer.panel_ready(game) or now < 2000:
        now = frames(renderer, game, 1, view, start=now)
        assert now < 6000, "the panel never came"
    frames(renderer, game, 30, view, start=now)  # let the last of the bits settle
    check("game_over", renderer.screen)


def test_the_win_panel_with_confetti(check):
    renderer, game = scene()
    game.start()
    place(game, [(7, 7), (6, 7), (5, 7)], food=None)  # below the panel, so it can be seen
    game.score = 107
    game.status = Status.WON
    view = View(game_panel(Status.WON, score=107), "Regular")
    frames(renderer, game, 12, view)  # the confetti is up in the air
    check("won", renderer.screen)


def test_the_same_frame_is_drawn_twice_exactly(check):
    """What every other test here depends on: a seeded scene is repeatable to the pixel."""
    pictures = []
    for _ in range(2):
        renderer, game = scene()
        game.start()
        place(game, [(7, 4), (6, 4), (5, 4)], meals=[1])
        game.direction = Direction.RIGHT
        frames(renderer, game, 5, View(), progress=0.4)
        pictures.append(pygame.image.tobytes(renderer.screen, "RGB"))
    assert pictures[0] == pictures[1]


def test_a_snake_going_through_a_wall_with_wrap_around(check):
    renderer, game = scene()
    game.wrap = True
    game.start()
    place(
        game,
        [(0, 4), (11, 4), (10, 4), (9, 4), (8, 4), (7, 4)],
        previous=[(11, 4), (10, 4), (9, 4), (8, 4), (7, 4), (6, 4)],
        food=(3, 2),
    )
    frames(renderer, game, 2, View(difficulty="Regular", button="menu"), progress=0.5)
    check("wrap", renderer.screen)


def test_obstacles_and_a_bonus(check):
    renderer, game = scene()
    game.obstacle_level = "many"
    game.bonus_on = True
    game.start()
    place(game, [(7, 4), (6, 4), (5, 4), (4, 4)], food=(11, 0))
    game.bonus, game.bonus_left = (9, 6), 11
    frames(renderer, game, 3, View(difficulty="Regular", button="menu"))
    check("obstacles_bonus", renderer.screen)


def test_the_tilted_camera(check):
    renderer, game = scene()
    renderer.camera = "tilted"
    game.start()
    place(
        game,
        [(5, 3), (5, 4), (4, 4), (3, 4), (2, 4)],
        previous=[(5, 4), (4, 4), (3, 4), (2, 4), (1, 4)],
        food=(10, 7),
    )
    frames(renderer, game, 2, View(difficulty="Regular", button="menu"), progress=0.5)
    check("tilted", renderer.screen)
