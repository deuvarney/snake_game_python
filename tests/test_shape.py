"""The board's two shapes (wide, tall), which one suits a window, and the app following it."""

import random
import types

import pygame
import pytest

from snake import constants as c
from snake.app import App
from snake.app import Page as ScreenPage
from snake.game import Status
from snake.menu import GRAPHICS_ROWS, game_panel
from snake.render import Renderer
from snake.settings import Settings, save_settings
from snake.shape import SHAPES, TALL, WIDE, choose, pick, tall_for, window_size
from snake.storage import MemoryStore


def screen_size():
    """The size of the window the app opened."""
    surface = pygame.display.get_surface()
    assert surface is not None
    return surface.get_size()


def test_the_wide_shape_is_what_the_constants_describe():
    assert (WIDE.columns, WIDE.rows) == (c.COLUMNS, c.ROWS)
    assert (WIDE.board_width, WIDE.board_height) == (c.BOARD_WIDTH, c.BOARD_HEIGHT)
    assert WIDE.board_origin == c.BOARD_ORIGIN
    assert WIDE.screen_size == c.SCREEN_SIZE
    assert WIDE.menu_button == c.MENU_BUTTON
    assert WIDE.stats_y == c.STATS_Y
    assert WIDE.start == c.START_POSITION


def test_the_tall_frame_is_thinner_at_the_sides_but_the_bottom_keeps_the_boards_edge():
    assert TALL.side_margin < WIDE.side_margin
    width, height = TALL.screen_size
    assert width == TALL.board_width + 2 * TALL.side_margin
    assert height == c.HUD_HEIGHT + TALL.board_height + c.MARGIN
    # the board's raised edge is drawn below it, and must stay inside the window
    assert TALL.board_origin[1] + TALL.board_height + c.BOARD_DEPTH + 3 < height


def test_the_tall_board_is_taller_than_it_is_wide_and_about_as_big_as_the_wide_one():
    assert TALL.screen_size[1] > TALL.screen_size[0]
    assert WIDE.screen_size[0] > WIDE.screen_size[1]
    cells = (TALL.columns * TALL.rows) / (WIDE.columns * WIDE.rows)
    assert 0.9 <= cells <= 1.1  # a game about as long


@pytest.mark.parametrize("shape", SHAPES.values(), ids=list(SHAPES))
def test_each_shape_keeps_its_parts_inside_the_window(shape):
    width, height = shape.screen_size
    window = pygame.Rect(0, 0, width, height)
    assert window.contains(pygame.Rect(shape.board_origin, (shape.board_width, shape.board_height)))
    button = pygame.Rect(shape.menu_button)
    assert pygame.Rect(0, 0, width, c.HUD_HEIGHT).contains(button.move(0, 3))
    assert button.right <= width - shape.side_margin
    assert shape.board_origin[0] == shape.side_margin
    assert shape.board_origin[1] + shape.board_height < shape.stats_y < height
    assert 0 <= shape.start[0] < shape.columns and 0 <= shape.start[1] < shape.rows


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        ((390, 844), "tall"),  # a phone held upright
        ((360, 640), "tall"),
        ((820, 1180), "tall"),  # a tablet held upright
        ((844, 390), "wide"),  # the same phone on its side
        ((1280, 720), "wide"),  # a desktop window
        ((1180, 820), "wide"),
    ],
)
def test_a_window_taller_than_wide_takes_the_tall_board(size, expected):
    assert choose(*size) == expected
    assert choose(*size, current="tall") == expected  # not a matter of where it started


def test_a_window_near_square_keeps_the_shape_it_has_so_it_does_not_flip():
    for ratio in (0.86, 0.9, 0.94):
        assert choose(ratio * 1000, 1000, "wide") == "wide"
        assert choose(ratio * 1000, 1000, "tall") == "tall"


@pytest.mark.parametrize("size", [(0, 0), (0, 800), (600, 0), (-1, 5)])
def test_a_window_with_no_size_changes_nothing(size):
    assert choose(*size, current="tall") == "tall"
    assert choose(*size, current="wide") == "wide"


def test_the_page_size_comes_from_the_window_and_is_none_when_it_cannot_say():
    assert window_size(types.SimpleNamespace(innerWidth=390, innerHeight=844)) == (390.0, 844.0)
    assert window_size(None) is None
    assert window_size(object()) is None


# --- drawing ---------------------------------------------------------------------------------


def renderer_for(shape):
    from snake.layout import cell_rects

    pygame.init()
    screen = pygame.display.set_mode(shape.screen_size)
    rects = cell_rects(shape.columns, shape.rows, c.CELL_SIZE, c.GAP, shape.board_origin)
    return Renderer(screen, rects, shape=shape)


def test_the_tall_board_draws_in_every_state_at_its_own_size():
    from snake.game import Game, Grid

    renderer = renderer_for(TALL)
    game = Game(Grid(TALL.columns, TALL.rows), TALL.start, random.Random(1))
    game.start()
    assert renderer.screen.get_size() == TALL.screen_size
    for status in Status:
        game.status = status
        renderer.draw(game, 0.5, 1234)
    assert renderer.board_rect == pygame.Rect(
        TALL.board_origin, (TALL.board_width, TALL.board_height)
    )


def test_the_tall_title_panel_stays_clear_of_the_snakes_start_cell():
    renderer = renderer_for(TALL)
    from snake.ui import panel_layout

    layout = panel_layout(renderer.fonts, game_panel(Status.READY), renderer.board_rect)
    start_bottom = (
        TALL.board_origin[1]
        + TALL.start[1] * (c.CELL_SIZE + c.GAP)
        + c.CELL_SIZE // 2
        + c.HEAD_RADIUS
    )
    assert layout.rect.top >= start_bottom  # below it, where a thumb reaches


# --- the app ---------------------------------------------------------------------------------


class Page:
    """A browser page's window: its size, which can change, and nothing else."""

    def __init__(self, width, height):
        self.innerWidth, self.innerHeight = width, height
        self.refits = 0

    def window_resize(self):
        self.refits += 1


PHONE = (390, 844)
SIDEWAYS = (844, 390)


def test_the_page_is_asked_to_fit_its_canvas_as_soon_as_the_window_is_made():
    """The page fits its 1 x 1 starting canvas once, which on a slow load can be before the game
    sets its size; the game asks again (a squeezed board made clicks miss, 1 load in 10 in CI)."""
    page = Page(*PHONE)
    App(sound=False, window=page)
    assert page.refits == 1


def test_a_page_that_cannot_refit_is_no_problem():
    page = types.SimpleNamespace(innerWidth=390, innerHeight=844)  # no window_resize at all
    App(sound=False, window=page)

    def broken():
        raise RuntimeError("no canvas")

    App(
        sound=False,
        window=types.SimpleNamespace(innerWidth=390, innerHeight=844, window_resize=broken),
    )


def test_the_desktop_window_is_always_the_wide_board():
    app = App(sound=False)
    assert app.shape is WIDE
    assert screen_size() == c.SCREEN_SIZE


def test_a_phone_held_upright_gets_the_tall_board_from_the_start():
    app = App(sound=False, window=Page(*PHONE))
    assert app.shape == tall_for(*PHONE)
    assert screen_size() == app.shape.screen_size
    assert (app.game.grid.columns, app.game.grid.rows) == (app.shape.columns, app.shape.rows)
    assert app.game.snake == [app.shape.start]
    assert app.renderer.shape == app.shape


def test_turning_the_phone_on_the_title_changes_the_board():
    page = Page(*PHONE)
    app = App(sound=False, window=page)
    page.innerWidth, page.innerHeight = SIDEWAYS
    app.update(c.SHAPE_CHECK_MS)
    assert app.shape is WIDE
    assert screen_size() == WIDE.screen_size
    assert (app.game.grid.columns, app.game.grid.rows) == (WIDE.columns, WIDE.rows)
    assert page.refits == 2  # at the start, and again for the new size
    page.innerWidth, page.innerHeight = PHONE
    app.update(c.SHAPE_CHECK_MS)
    assert app.shape == tall_for(*PHONE)


def test_the_title_does_not_look_at_the_page_every_frame():
    page = Page(*PHONE)
    app = App(sound=False, window=page)
    page.innerWidth, page.innerHeight = SIDEWAYS
    app.update(c.SHAPE_CHECK_MS // 4)
    assert app.shape.name == "tall"


def test_the_shape_never_changes_during_a_game():
    page = Page(*PHONE)
    app = App(sound=False, window=page)
    app.game.start()
    game = app.game
    page.innerWidth, page.innerHeight = SIDEWAYS
    app.update(c.SHAPE_CHECK_MS * 3)
    assert app.shape.name == "tall"
    assert app.game is game  # the same game, not a new one
    assert screen_size() == app.shape.screen_size


def test_pausing_then_turning_the_phone_leaves_the_paused_game_alone():
    page = Page(*PHONE)
    app = App(sound=False, window=page)
    app.game.start()
    app.game.pause()
    page.innerWidth, page.innerHeight = SIDEWAYS
    app.update(c.SHAPE_CHECK_MS * 3)
    assert app.shape.name == "tall"
    assert app.game.status is Status.PAUSED


def test_play_again_after_turning_the_phone_starts_a_game_on_the_new_board():
    page = Page(*PHONE)
    app = App(sound=False, window=page)
    app.game.start()
    app.game.status = Status.LOST
    page.innerWidth, page.innerHeight = SIDEWAYS
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))  # "Play again"
    assert app.shape is WIDE
    assert app.game.status in (Status.PLAYING, Status.READY) and app.game.running
    assert (app.game.grid.columns, app.game.grid.rows) == (WIDE.columns, WIDE.rows)
    app.update(c.SHAPE_CHECK_MS)  # and the game just started is not thrown away
    assert app.game.running


def test_the_corner_button_follows_the_tall_board():
    app = App(sound=False, window=Page(*PHONE))
    x, y, w, h = app.shape.menu_button
    assert app._over_button((x + w // 2, y + h // 2))
    assert not app._over_button((c.MENU_BUTTON[0] + 5, c.MENU_BUTTON[1] + 5))  # the wide one's


# --- the setting -----------------------------------------------------------------------------


def test_every_choice_but_auto_names_a_shape():
    from snake.shape import CHOICES

    assert CHOICES[0] == "auto"
    assert set(CHOICES[1:]) == set(SHAPES)


def forced(choice, window=None):
    store = MemoryStore()
    save_settings(Settings(board_shape=choice), store)
    return App(sound=False, store=store, window=window)


def test_wide_stays_wide_on_a_phone_held_upright():
    app = forced("wide", Page(*PHONE))
    assert app.shape is WIDE


def test_tall_is_tall_on_a_phone_held_sideways():
    app = forced("tall", Page(*SIDEWAYS))
    assert app.shape.name == "tall"


def test_tall_can_be_chosen_on_the_desktop_where_auto_is_always_wide():
    assert forced("auto").shape is WIDE
    app = forced("tall")
    assert app.shape.name == "tall"
    assert screen_size() == TALL.screen_size


def test_a_forced_shape_does_not_follow_the_phone_being_turned():
    page = Page(*PHONE)
    app = forced("tall", page)
    page.innerWidth, page.innerHeight = SIDEWAYS
    app.update(c.SHAPE_CHECK_MS)
    assert app.shape.name == "tall"


def test_choosing_a_shape_in_the_menu_changes_the_board_when_back_on_the_title():
    app = App(sound=False)  # the desktop, which is wide on Auto
    assert app.shape is WIDE
    app.page = ScreenPage.GRAPHICS
    app.selected = GRAPHICS_ROWS.index("board_shape")
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))  # Auto -> Wide
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))  # Wide -> Tall
    assert app.settings.board_shape == "tall"
    assert app.shape is WIDE  # not at once: it is a new window and a new game
    app.page = ScreenPage.GAME
    app.update(c.SHAPE_CHECK_MS)
    assert app.shape.name == "tall"


def test_a_shape_chosen_in_a_paused_game_waits_for_the_next_game():
    app = App(sound=False)
    app.game.start()
    game = app.game
    app.settings.board_shape = "tall"
    app.game.pause()
    app.update(c.SHAPE_CHECK_MS * 3)
    assert app.shape is WIDE and app.game is game
    app.game.status = Status.LOST
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))  # Play again
    assert app.shape.name == "tall"


# --- how many rows the tall board has ---------------------------------------------------------

PHONES = [(390, 844), (412, 892), (412, 915), (360, 780), (393, 851), (412, 780), (375, 667)]


@pytest.mark.parametrize("size", PHONES)
def test_the_tall_board_fills_a_phones_screen_and_never_overflows_it(size):
    width, height = size
    shape = tall_for(width, height)
    canvas_w, canvas_h = shape.screen_size
    scale = width / canvas_w  # the page fits the board to the width
    assert canvas_h * scale <= height + 0.5, "taller than the screen: it would be shrunk"
    if shape.rows < c.TALL_MAX_ROWS:  # not capped, so it reaches near the bottom
        assert canvas_h * scale >= 0.9 * height, f"only {canvas_h * scale / height:.0%} of it"


def test_a_taller_screen_gets_more_rows_within_limits():
    rows = [tall_for(400, h).rows for h in range(600, 1200, 20)]
    assert rows == sorted(rows)
    assert min(rows) == c.TALL_ROWS and max(rows) == c.TALL_MAX_ROWS
    assert tall_for(0, 0) == TALL  # no size to go by


def test_the_phones_that_are_taller_than_13_rows_get_the_extra_rows():
    assert tall_for(412, 892).rows > c.TALL_ROWS  # a Pixel 7 Pro with no toolbar showing


def test_a_tall_board_in_use_stays_for_a_small_change_in_height_but_not_a_big_one():
    current = tall_for(412, 892)
    assert pick(412, 892 - 60, current, "auto") == current  # a toolbar, about a row
    assert pick(412, 892 - 200, current, "auto").rows < current.rows
    assert pick(412, 892 + 3000, current, "auto").rows == c.TALL_MAX_ROWS


def test_pick_follows_the_setting_and_otherwise_the_window():
    assert pick(390, 844, WIDE, "wide") == WIDE
    assert pick(844, 390, WIDE, "tall") == TALL  # wide window, tall board: the shortest
    assert pick(390, 844, WIDE, "tall") == tall_for(390, 844)
    assert pick(390, 844, WIDE, "auto") == tall_for(390, 844)
    assert pick(844, 390, tall_for(390, 844), "auto") == WIDE
