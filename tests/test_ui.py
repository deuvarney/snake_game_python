"""Fonts and menu panels."""

import pygame
import pytest

from snake import constants as c
from snake import graphics as gfx
from snake import touch, ui
from snake.game import Status
from snake.menu import (
    SETTINGS_ROWS,
    Panel,
    Row,
    game_panel,
    graphics_panel,
    initials_panel,
    more_panel,
    performance_panel,
    scores_panel,
    settings_panel,
    touch_panel,
)
from snake.scores import Entry
from snake.settings import Difficulty, Settings


@pytest.fixture
def fonts():
    pygame.init()
    pygame.display.set_mode(c.SCREEN_SIZE)
    return ui.Fonts()


@pytest.fixture
def board():
    return pygame.Rect(*c.BOARD_ORIGIN, c.BOARD_WIDTH, c.BOARD_HEIGHT)


@pytest.fixture
def canvas():
    pygame.init()
    return pygame.Surface(c.SCREEN_SIZE)


# --- the fonts ---------------------------------------------------------------------------------


def test_the_bundled_fonts_and_their_licences_are_there():
    for name in (
        "LilitaOne-Regular.ttf",
        "VarelaRound-Regular.ttf",
        "OFL-LilitaOne.txt",
        "OFL-VarelaRound.txt",
    ):
        assert (ui.FONT_DIR / name).is_file(), name
    for name in ("OFL-LilitaOne.txt", "OFL-VarelaRound.txt"):
        assert "SIL OPEN FONT LICENSE" in (ui.FONT_DIR / name).read_text().upper()


def test_both_fonts_load_at_every_size_the_game_uses(fonts):
    sizes = [c.HEADING_SIZE, c.SCORE_SIZE, c.ROW_SIZE, c.BODY_SIZE, c.SMALL_SIZE, c.KEY_SIZE]
    for kind in ("display", "body"):
        for size in sizes:
            assert fonts.font(kind, size).get_height() > 0


def test_a_font_is_loaded_once(fonts):
    assert fonts.font("display", 30) is fonts.font("display", 30)


def test_every_character_the_game_prints_has_a_glyph(fonts):
    words = (
        "Fake Snake Score 0123456789 Play again Settings Resume Main menu Paused You won! "
        "Game over Final score: You filled the whole board. Difficulty Easy Regular Hard Expert Sound On Off Volume 80% Back "
        "Move Select Change Pause Enter Esc P M Sound off . , : -"
    )
    for kind in ("display", "body"):
        font = fonts.font(kind, 24)
        missing = [ch for ch in set(words) if ch != " " and font.metrics(ch) == [None]]
        assert missing == [], (kind, missing)


def test_text_is_cached_and_the_cache_is_bounded(fonts):
    a = fonts.text("body", 20, "hello", c.TEXT)
    assert fonts.text("body", 20, "hello", c.TEXT) is a
    for n in range(1000):
        fonts.text("body", 20, f"Score {n}", c.TEXT)
    assert len(fonts._texts) <= 300


def test_an_outline_makes_the_text_bigger_by_its_width(fonts):
    plain = fonts.text("display", 30, "Hi", c.TEXT)
    outlined = fonts.text("display", 30, "Hi", c.TEXT, c.OUTLINE, 3)
    assert outlined.get_width() == plain.get_width() + 6
    assert outlined.get_height() == plain.get_height() + 6


# --- panels --------------------------------------------------------------------------------------


FULL_TABLE = [Entry(100 - i, "MWQ", "2026-12-27") for i in range(5)]

ALL_PANELS = [
    ("title", game_panel(Status.READY)),
    ("paused", game_panel(Status.PAUSED)),
    ("lost", game_panel(Status.LOST)),
    ("won", game_panel(Status.WON)),
    ("settings", settings_panel(Settings())),
    ("settings in game", settings_panel(Settings(Difficulty.EXPERT, False, 0), 3, True)),
    ("graphics", graphics_panel(Settings())),
    ("touch", touch_panel(Settings())),
    ("more options", more_panel(Settings())),
    ("scores", scores_panel(Difficulty.EXPERT, True, FULL_TABLE, 2)),
    ("scores, empty", scores_panel(Difficulty.EASY, False, [])),
    ("initials", initials_panel("MWQ", 107, 3)),
    ("performance", performance_panel(Settings())),
    ("settings with every row", settings_panel(Settings(), len(SETTINGS_ROWS) - 1, True)),
    ("graphics on the last row", graphics_panel(Settings(show_fps=True), 6)),
]


@pytest.mark.parametrize(("name", "panel"), ALL_PANELS, ids=[n for n, _ in ALL_PANELS])
def test_every_panel_fits_inside_the_board(name, panel, fonts, canvas, board):
    rect = ui.draw_panel(canvas, fonts, panel, board)
    assert board.contains(rect), (name, rect)


@pytest.mark.parametrize(("name", "panel"), ALL_PANELS, ids=[n for n, _ in ALL_PANELS])
def test_every_panel_fits_inside_the_tall_board_and_its_window(name, panel, fonts):
    from snake.shape import TALL

    window = pygame.Surface(TALL.screen_size)
    board = pygame.Rect(TALL.board_origin, (TALL.board_width, TALL.board_height))
    rect = ui.draw_panel(window, fonts, panel, board)
    assert board.contains(rect), (name, rect)
    layout = ui.panel_layout(fonts, panel, board)
    assert layout.rect == rect
    for area, arrows in zip(layout.rows, layout.arrows, strict=True):
        assert rect.contains(area), (name, area)  # the rows moved with the panel
        if arrows:
            assert all(rect.contains(a) for a in arrows), (name, arrows)


@pytest.mark.parametrize("selected", range(len(SETTINGS_ROWS)))
def test_every_row_can_be_highlighted(selected, fonts, canvas, board):
    ui.draw_panel(canvas, fonts, settings_panel(Settings(), selected), board)


def test_the_title_panel_stays_clear_of_the_snakes_start_cell(fonts, canvas, board):
    rect = ui.draw_panel(canvas, fonts, game_panel(Status.READY), board)
    start_top = (
        c.BOARD_ORIGIN[1]
        + c.START_POSITION[1] * (c.CELL_SIZE + c.GAP)
        + c.CELL_SIZE // 2
        - c.HEAD_RADIUS
    )
    assert rect.bottom <= start_top


def test_top_panels_sit_at_the_top_and_centre_panels_in_the_middle(fonts, canvas, board):
    top = ui.draw_panel(canvas, fonts, game_panel(Status.READY), board)
    centre = ui.draw_panel(canvas, fonts, settings_panel(Settings()), board)
    assert top.top == board.top + c.PANEL_TOP
    assert abs(centre.centery - board.centery) <= 1
    assert top.centerx == centre.centerx == board.centerx


def test_the_settings_page_never_changes_size_whatever_is_chosen(fonts, canvas, board):
    """Changing a setting, or opening the page mid-game (which adds a note), must not make the
    dialog grow or shrink, or move."""
    import itertools

    def graphics_for(preset):
        graphics = gfx.Graphics(shadow="off") if preset == "custom" else gfx.Graphics()
        if preset != "custom":
            graphics.use_preset(preset)
        return graphics

    sizes, places = set(), set()
    everything = itertools.product(
        Difficulty,
        (True, False),
        (0, 40, 100),
        touch.MODES,
        (*gfx.PRESET_ORDER, "custom"),
        (False, True),
        (0, len(SETTINGS_ROWS) // 2, len(SETTINGS_ROWS) - 1),
    )
    for d, sound, volume, mode, preset, in_game, selected in everything:
        settings = Settings(d, sound, volume, graphics_for(preset), touch=mode)
        panel = settings_panel(settings, selected, in_game)
        layout = ui.panel_layout(fonts, panel, board)
        sizes.add(layout.rect.size)
        places.add(tuple(layout.rect))
    assert len(sizes) == 1 and len(places) == 1
    # and what is drawn is the size the layout said
    drawn = ui.draw_panel(canvas, fonts, settings_panel(Settings(touch="buttons")), board)
    assert drawn.size == next(iter(sizes))


def test_the_graphics_page_never_changes_size_whatever_is_chosen(fonts, canvas, board):
    import itertools

    sizes, places = set(), set()
    choices = [gfx.OPTIONS[option][1] for option in gfx.OPTIONS]
    for combo in itertools.product(*choices):
        graphics = gfx.Graphics(**dict(zip(gfx.OPTIONS, combo, strict=True)))
        for show_fps in (False, True):
            for selected in (0, 6):
                panel = graphics_panel(Settings(graphics=graphics, show_fps=show_fps), selected)
                sizes.add(ui.draw_panel(canvas, fonts, panel, board).size)
                places.add(tuple(ui.panel_layout(fonts, panel, board).rect))
    assert len(sizes) == 1 and len(places) == 1


def test_the_graphics_note_fits_without_widening_the_panel(fonts):
    panel = graphics_panel(Settings())
    note = fonts.text("body", c.SMALL_SIZE, panel.note, c.MUTED)
    assert note.get_width() <= panel.min_width - 2 * c.PANEL_PAD_X


def test_the_longest_settings_note_fits_without_widening_the_panel(fonts):
    longest = max(
        fonts.text(
            "body", c.SMALL_SIZE, settings_panel(Settings(d), 0, True).note, c.MUTED
        ).get_width()
        for d in Difficulty
    )
    assert longest <= settings_panel(Settings()).min_width - 2 * c.PANEL_PAD_X


def test_rows_fill_the_panel_so_the_arrows_stay_inside_it(fonts, board):
    layout = ui.panel_layout(fonts, settings_panel(Settings()), board)
    for row in layout.rows:
        assert layout.rect.left + c.PANEL_PAD_X == row.left


def test_the_selected_row_is_drawn_as_a_green_button(fonts, board):
    def pill_top(selected):
        surface = pygame.Surface(c.SCREEN_SIZE)
        surface.fill((200, 0, 200))
        rect = ui.draw_panel(surface, fonts, game_panel(Status.READY, selected), board)
        x = rect.centerx - 120  # inside a row, left of its text
        for y in range(rect.top, rect.bottom):
            colour = surface.get_at((x, y))
            if colour.g > 150 and colour.g > colour.r + 60:
                return y
        return None

    first, second = pill_top(0), pill_top(1)
    assert first is not None and second is not None
    assert second - first == c.ROW_HEIGHT + c.ROW_GAP  # the pill moved down one row


def test_a_panel_too_wide_for_the_board_is_drawn_smaller_to_fit_and_stays_clickable(
    fonts, canvas, board
):
    panel = Panel("An extremely long heading for a small game panel", (Row("a", "OK"),))
    rect = ui.draw_panel(canvas, fonts, panel, board)
    layout = ui.panel_layout(fonts, panel, board)
    assert board.contains(rect) and rect == layout.rect
    assert layout.scale < 1.0
    assert rect.contains(layout.rows[0])  # the row's hit area moved with the panel


def test_a_panel_that_fits_the_board_is_not_scaled(fonts, board):
    assert ui.panel_layout(fonts, settings_panel(Settings()), board).scale == 1.0


def test_a_panel_with_no_note_or_hints_still_draws(fonts, canvas, board):
    rect = ui.draw_panel(canvas, fonts, Panel("Hi", (Row("a", "OK"),)), board)
    assert rect.height > 0


def test_every_key_in_the_hints_can_be_drawn(fonts):
    for key in ("UP", "DOWN", "LEFT", "RIGHT", "Enter", "Esc", "P", "M", "Space"):
        cap = ui._keycap(fonts, key)
        assert cap.get_height() == c.KEY_HEIGHT and cap.get_width() >= 26


def test_draw_text_centres_on_the_point(fonts, canvas):
    rect = ui.draw_text(canvas, fonts, "display", 30, "Hello", c.TEXT, (300, 200))
    assert abs(rect.centerx - 300) <= 1 and abs(rect.centery - 200) <= 1


# --- where things are, for the mouse -------------------------------------------------------------


@pytest.mark.parametrize(("name", "panel"), ALL_PANELS, ids=[n for n, _ in ALL_PANELS])
def test_the_layout_agrees_with_drawing_and_its_rows_are_inside_the_panel(
    name, panel, fonts, canvas, board
):
    layout = ui.panel_layout(fonts, panel, board)
    assert layout.rect == ui.draw_panel(canvas, fonts, panel, board)
    assert len(layout.rows) == len(layout.arrows) == len(panel.rows)
    for row, area, arrows in zip(panel.rows, layout.rows, layout.arrows, strict=True):
        assert layout.rect.contains(area)
        assert (arrows is None) == (row.value is None)
        if arrows:
            assert area.contains(arrows[0]) and area.contains(arrows[1])
            assert not arrows[0].colliderect(arrows[1])


def test_the_rows_do_not_overlap(fonts, board):
    rows = ui.panel_layout(fonts, settings_panel(Settings()), board).rows
    for above, below in zip(rows, rows[1:], strict=False):
        assert above.bottom <= below.top


def test_the_highlighted_row_is_drawn_where_the_layout_says(fonts, board):
    surface = pygame.Surface(c.SCREEN_SIZE)
    panel = game_panel(Status.READY, 1)
    layout = ui.panel_layout(fonts, panel, board)
    ui.draw_panel(surface, fonts, panel, board)
    spot = layout.rows[1].inflate(-200, -20).midleft  # inside the pill, left of its text
    colour = surface.get_at(spot)
    assert colour.g > 150 and colour.g > colour.r + 60


def test_the_menu_button_stays_inside_the_score_bar():
    button = pygame.Rect(c.MENU_BUTTON)
    assert pygame.Rect(0, 0, c.SCREEN_WIDTH, c.HUD_HEIGHT).contains(button.move(0, 3))
    assert button.right <= c.SCREEN_WIDTH - c.MARGIN


@pytest.mark.parametrize("state", ["menu", "close"])
@pytest.mark.parametrize("hot", [False, True])
def test_the_menu_button_draws_in_each_state(state, hot, canvas):
    canvas.fill((0, 0, 0))
    ui.draw_menu_button(canvas, state, hot)
    assert canvas.get_at(pygame.Rect(c.MENU_BUTTON).topleft + pygame.Vector2(10, 10)) != (
        0,
        0,
        0,
        255,
    )


def test_the_touch_and_performance_pages_never_change_size_whatever_is_chosen(fonts, board):
    """Each page keeps its own size, and place, whatever is chosen on it."""
    import itertools

    pages = {"touch": [], "performance": []}
    for mode, side, size, feel in itertools.product(
        touch.MODES, touch.PAD_SIDES, touch.PAD_SIZES, touch.SWIPE_FEELS
    ):
        settings = Settings(touch=mode, pad_side=side, pad_size=size, swipe_feel=feel)
        pages["touch"] += [touch_panel(settings, 0), touch_panel(settings, 4)]
    for rate, smoothness, show in itertools.product(
        gfx.FRAME_RATES, gfx.OPTIONS["smoothness"][1], (False, True)
    ):
        settings = Settings(
            frame_rate=rate, show_fps=show, graphics=gfx.Graphics(smoothness=smoothness)
        )
        pages["performance"] += [performance_panel(settings, 0), performance_panel(settings, 3)]
    for name, panels in pages.items():
        rects = {tuple(ui.panel_layout(fonts, panel, board).rect) for panel in panels}
        assert len(rects) == 1, name
        assert board.contains(pygame.Rect(next(iter(rects)))), name


def test_every_settings_page_is_the_same_size_so_going_between_them_does_not_jump(fonts, board):
    from snake import menu

    rects = {
        name: ui.panel_layout(fonts, menu.page_panel(name, Settings()), board).rect.width
        for name in menu.PAGE_ROWS
    }
    assert len(set(rects.values())) == 1, rects


def test_every_settings_pages_note_fits_without_widening_the_panel(fonts):
    from snake import menu

    for name in menu.PAGE_ROWS:
        for in_game in (False, True):
            panel = menu.page_panel(name, Settings(), 0, in_game)
            note = fonts.text("body", c.SMALL_SIZE, panel.note, c.MUTED)
            assert note.get_width() <= panel.min_width - 2 * c.PANEL_PAD_X, name


def test_every_value_fits_between_its_arrows_and_clear_of_its_label(fonts):
    """A choice's value is centred between two arrows; one too wide runs into them (the frame
    rate once did), or into its label. Checked for every value of every row of every page."""
    from snake import menu

    space = 2 * c.VALUE_SPREAD - 26  # between the arrows, less their width and a gap
    row_width = menu.SETTINGS_WIDTH - 2 * c.PANEL_PAD_X
    value_middle = row_width - 20 - 12 - c.VALUE_SPREAD
    checked = 0
    for page, ids in menu.PAGE_ROWS.items():
        for row_id in ids:
            if row_id == menu.BACK or row_id in menu.OPENS or page in ("scores", "initials"):
                continue  # (those two pages are not settings: tests/test_menu.py has their rows)
            if row_id in menu.NOT_SETTINGS:
                continue  # (the page's own: see the test below)
            settings = Settings()
            for _ in range(12):  # goes round every choice (volume has 11)
                settings.adjust(row_id, +1, wrap=True)
                row = next(r for r in menu.page_panel(page, settings).rows if r.id == row_id)
                value = fonts.text("display", c.ROW_SIZE, row.value, c.TEXT, c.OUTLINE)
                label = fonts.text("display", c.ROW_SIZE, row.label, c.TEXT, c.OUTLINE)
                assert value.get_width() <= space, (page, row_id, row.value)
                left_arrow = value_middle - c.VALUE_SPREAD - 8
                assert 20 + label.get_width() <= left_arrow - 6, (page, row_id, row.label)
                checked += 1
    assert checked > 100


def test_the_fullscreen_values_fit_between_the_arrows(fonts):
    from snake import menu

    space = 2 * c.VALUE_SPREAD - 26
    for state in (None, False, True):
        row = menu.more_panel(Settings(), fullscreen=state).rows[menu.MORE_ROWS.index("fullscreen")]
        assert row.value is not None
        assert fonts.text("display", c.ROW_SIZE, row.value, c.TEXT, c.OUTLINE).get_width() <= space


def test_a_kept_panel_draws_exactly_what_a_fresh_one_does(fonts, board):
    panel = settings_panel(Settings(), 2)
    first, second = pygame.Surface(c.SCREEN_SIZE), pygame.Surface(c.SCREEN_SIZE)
    ui.draw_panel(first, fonts, panel, board)  # made
    ui.draw_panel(second, fonts, panel, board)  # kept
    assert pygame.image.tobytes(first, "RGB") == pygame.image.tobytes(second, "RGB")
    assert len(fonts._panels) == 1


def test_the_panels_kept_are_bounded_as_the_highlight_moves_about(fonts, canvas, board):
    for _ in range(3):  # many more than the cache holds, with every row highlighted in turn
        for selected in range(len(SETTINGS_ROWS)):
            for difficulty in Difficulty:
                for volume in range(0, 101, 10):
                    panel = settings_panel(Settings(difficulty, True, volume), selected)
                    ui.draw_panel(canvas, fonts, panel, board)
    assert 0 < len(fonts._panels) <= ui.PANEL_CACHE_SIZE


def test_the_title_footer_fits_under_the_narrowest_board(fonts):
    from snake.menu import TITLE_FOOTER
    from snake.shape import TALL

    text = fonts.text("body", c.STATS_SIZE, TITLE_FOOTER, c.TEXT)
    assert text.get_width() <= TALL.screen_size[0] - 2 * TALL.side_margin


def _board_of(shape):
    return pygame.Rect(*shape.board_origin, shape.board_width, shape.board_height)


@pytest.mark.parametrize("rows", [13, 14, 15, 16])
@pytest.mark.parametrize("mode", ["off", "swipe", "buttons"])
def test_the_title_on_a_tall_board_sits_below_the_snakes_start_in_a_thumbs_reach(rows, mode, fonts):
    """At the top of a phone it was the far end from the thumb. The start cell is mid-board, so
    the title goes in the lower half, clear of it, centred in what is left."""
    from snake.layout import cell_rects
    from snake.shape import Shape

    shape = Shape("tall", c.TALL_COLUMNS, rows, c.TALL_SIDE_MARGIN)
    board = _board_of(shape)
    rects = cell_rects(shape.columns, shape.rows, c.CELL_SIZE, c.GAP, shape.board_origin)
    column, row = shape.start
    start = pygame.Rect(*rects[row][column])
    panel_rect = ui.panel_layout(fonts, game_panel(Status.READY, touch_mode=mode), board).rect
    assert panel_rect.top > start.bottom
    assert board.contains(panel_rect)
    assert panel_rect.top > board.centery
    free_above = panel_rect.top - start.bottom
    free_below = board.bottom - panel_rect.bottom
    assert abs(free_above - free_below) <= 2


def test_every_key_name_a_player_may_bind_fits_on_its_row(fonts):
    from snake import keys

    space = 2 * c.VALUE_SPREAD - 26
    worst = 0
    for code in [*range(1, 600), *(1 << 30 | i for i in range(300))]:
        name = pygame.key.name(code)
        if name and keys.refusal(name, "up", {}) is None:
            worst = max(
                worst,
                fonts.text("display", c.ROW_SIZE, keys.label(name), c.TEXT, c.OUTLINE).get_width(),
            )
    assert 0 < worst <= space
    waiting = fonts.text("display", c.ROW_SIZE, "Press", c.TEXT, c.OUTLINE)
    assert waiting.get_width() <= space
