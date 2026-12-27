"""The app: input handling, the fixed-timestep clock, and the main loop with scripted events."""

import asyncio
import types

import pygame
import pytest

from snake import constants as c
from snake import menu, palette, touch
from snake.app import App
from snake.dev import DevOptions
from snake.game import Direction, Status
from snake.scores import load_scores
from snake.settings import Difficulty, speed_up_interval
from snake.shape import TALL
from snake.stats import FrameStats
from snake.storage import FileStore

INTERVAL = Difficulty.REGULAR.interval_ms


class FakeClock:
    """Reports a fixed frame time and never sleeps."""

    def __init__(self, ms):
        self.ms = ms

    def tick(self, fps=0):
        return self.ms


GET_READY = c.COUNTDOWN_STEPS * c.COUNTDOWN_STEP_MS


def get_ready(app):
    """Sit out the count after choosing Resume."""
    app.update(GET_READY)


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


@pytest.fixture
def app():
    return App()


@pytest.fixture
def started(app):
    app.handle(key(pygame.K_RETURN))
    return app


# --- input and time, without the loop -------------------------------------------------


def test_enter_starts_the_game(app):
    app.handle(key(pygame.K_RETURN))
    assert app.game.running


def test_arrow_keys_do_nothing_before_start(app):
    app.handle(key(pygame.K_UP))
    app.update(INTERVAL)
    assert not app.game.running
    assert app.game.head == (6, 4)


def test_snake_moves_once_per_interval(started):
    started.update(INTERVAL - 1)
    assert started.game.head == (6, 4)
    started.update(1)
    assert started.game.head == (7, 4)


def test_a_long_frame_makes_every_move_it_covers(started):
    started.update(INTERVAL * 3)
    assert started.game.head == (9, 4)


def test_arrow_key_turns_on_the_next_move_not_at_once(started):
    started.handle(key(pygame.K_UP))
    assert started.game.head == (6, 4)
    started.update(INTERVAL)
    assert started.game.head == (6, 3)


def test_progress_runs_from_zero_to_one_within_a_move(started):
    assert started.progress == 0
    started.update(INTERVAL // 2)
    assert started.progress == pytest.approx(0.5, abs=0.01)
    started.update(INTERVAL - INTERVAL // 2)
    assert started.progress == 0  # a new move has begun


def test_progress_is_complete_when_not_playing(app):
    assert app.progress == 1.0


def test_enter_does_not_restart_a_game_in_progress(started):
    started.update(INTERVAL)
    started.handle(key(pygame.K_RETURN))
    assert started.game.head == (7, 4)


def test_enter_restarts_after_losing_and_resets_the_clock(started):
    started.update(INTERVAL * 8)
    assert started.game.status is Status.LOST
    started.handle(key(pygame.K_RETURN))
    assert started.game.running
    assert started.game.head == (6, 4)
    assert started.progress == 0


# --- the main loop ---------------------------------------------------------------------


@pytest.fixture
def play(app, monkeypatch):
    """Run the loop, feeding one batch of events per frame, each frame lasting one move."""

    def run(batches):
        quit_event = pygame.event.Event(pygame.QUIT)
        calls = iter([*batches, [quit_event]])
        monkeypatch.setattr(pygame.event, "get", lambda *a, **k: next(calls, [quit_event]))
        app.clock = FakeClock(INTERVAL)
        asyncio.run(app.run())
        return app

    return run


def test_loop_enter_starts_the_game(play):
    assert play([[key(pygame.K_RETURN)]]).game.running


def test_loop_turns_then_moves(play):
    # Frame 1 starts the game; frame 2 queues UP and a move happens; frame 3 moves again.
    app = play([[key(pygame.K_RETURN)], [key(pygame.K_UP)], []])
    assert app.game.head == (6, 2)


def test_loop_snake_walking_into_wall_ends_the_game(play):
    app = play([[key(pygame.K_RETURN)], *[[]] * 8])
    assert app.game.status is Status.LOST
    assert not app.game.running


def test_keypress_queued_before_the_first_frame_is_not_lost():
    """Input that is already waiting when the loop starts must still be handled."""
    app = App()
    pygame.event.clear()
    pygame.event.post(key(pygame.K_RETURN))
    pygame.time.set_timer(pygame.QUIT, 300, loops=1)
    asyncio.run(app.run())
    assert app.game.running


# --- pause, mute, focus ----------------------------------------------------------------------


def test_p_and_escape_pause_and_resume(started):
    for k in (pygame.K_p, pygame.K_ESCAPE):
        started.handle(key(k))
        assert started.game.paused
        started.handle(key(k))
        get_ready(started)
        assert started.game.running


def test_time_does_not_pass_while_paused(started):
    started.update(INTERVAL // 2)
    started.handle(key(pygame.K_p))
    before = (started.game.head, started.elapsed_ms)
    started.update(INTERVAL * 5)
    assert (started.game.head, started.elapsed_ms) == before


def test_a_paused_snake_stays_where_it_is_on_screen(started):
    started.update(INTERVAL // 2)
    moving = started.progress
    started.handle(key(pygame.K_p))
    assert started.progress == moving  # it doesn't jump to the end of its move
    started.handle(key(pygame.K_p))
    get_ready(started)
    started.update(INTERVAL // 2)
    assert started.game.head == (7, 4)  # and carries on from there


def test_enter_on_a_paused_game_resumes_it_and_never_restarts_it(started):
    started.update(INTERVAL)
    started.handle(key(pygame.K_p))
    started.handle(key(pygame.K_RETURN))  # "Resume" is the highlighted row
    get_ready(started)
    assert started.game.running
    assert started.game.head == (7, 4)


def test_p_does_nothing_before_the_game_or_after_it(app):
    app.handle(key(pygame.K_p))
    assert app.game.status is Status.READY
    app.handle(key(pygame.K_RETURN))
    app.update(INTERVAL * 8)
    assert app.game.status is Status.LOST
    app.handle(key(pygame.K_p))
    assert app.game.status is Status.LOST


def test_losing_focus_pauses_the_game(started):
    started.handle(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    assert started.game.paused


def test_losing_focus_before_the_game_does_nothing(app):
    app.handle(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    assert app.game.status is Status.READY


def test_m_mutes_and_unmutes(app):
    assert not app.audio.muted
    app.handle(key(pygame.K_m))
    assert app.audio.muted
    assert not app.settings.sound
    app.handle(key(pygame.K_m))
    assert not app.audio.muted
    assert app.settings.sound


# --- game events become sounds -----------------------------------------------------------


@pytest.fixture
def heard(started, monkeypatch):
    played = []
    monkeypatch.setattr(started.audio, "play", played.append)
    return played


def test_a_turn_makes_a_sound(started, heard):
    started.game.food = (0, 8)
    started.handle(key(pygame.K_UP))
    started.update(INTERVAL)
    assert heard == ["turn"]


def test_eating_makes_a_sound(started, heard):
    started.game.food = (7, 4)
    started.update(INTERVAL)
    assert heard == ["eat"]


def test_dying_makes_a_sound(started, heard):
    started.game.food = (0, 8)
    started.update(INTERVAL * 8)
    assert heard == ["die"]


def test_pausing_makes_a_sound(started, heard):
    started.handle(key(pygame.K_p))
    assert heard == ["pause"]


def test_a_quiet_move_makes_no_sound(started, heard):
    started.game.food = (0, 8)
    started.update(INTERVAL)
    assert heard == []


def test_the_app_still_runs_when_there_is_no_sound_device(monkeypatch):
    def broken(*a, **k):
        raise pygame.error("no audio device")

    monkeypatch.setattr(pygame.mixer, "init", broken)
    monkeypatch.setattr(pygame.mixer, "quit", lambda: None)
    monkeypatch.setattr(pygame.mixer, "get_init", lambda: None)
    app = App()
    assert not app.audio.available
    app.handle(key(pygame.K_RETURN))
    app.game.food = (7, 4)
    app.update(INTERVAL)  # eats, plays nothing, doesn't crash
    app.handle(key(pygame.K_m))


# --- menus and settings ----------------------------------------------------------------------


def settings_app(tmp_path=None):
    return App(store=None if tmp_path is None else FileStore(tmp_path / "settings.json"))


def open_settings(app):
    app.handle(key(pygame.K_DOWN))  # from "Play" to "Settings"
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "settings"


def test_the_title_menu_starts_on_play_so_enter_still_starts_the_game(app):
    assert app.panel().selected == 0
    app.handle(key(pygame.K_RETURN))
    assert app.game.running


def test_arrows_move_the_highlight_on_the_title_and_wrap(app):
    app.handle(key(pygame.K_DOWN))
    assert app.panel().selected == 1
    app.handle(key(pygame.K_DOWN))
    app.handle(key(pygame.K_DOWN))
    assert app.panel().selected == 0
    app.handle(key(pygame.K_UP))
    assert app.panel().selected == 2
    assert not app.game.running


def test_space_selects_too(app):
    app.handle(key(pygame.K_SPACE))
    assert app.game.running


def test_choosing_settings_opens_the_settings_page_and_escape_comes_back(app):
    open_settings(app)
    assert app.panel().heading == "Settings"
    app.handle(key(pygame.K_ESCAPE))
    assert app.panel().heading == "Fake Snake"
    assert app.panel().selected == 1  # back on "Settings", where it was


BACK_ROW = menu.SETTINGS_ROWS.index(menu.BACK)
GRAPHICS_ROW = menu.SETTINGS_ROWS.index(menu.OPEN_GRAPHICS)
QUALITY_ROW = menu.SETTINGS_ROWS.index("quality")


def open_page(app, row):
    """From the title, open Settings and then the sub-page whose row is at this index."""
    open_settings(app)
    go_to_row(app, row)
    app.handle(key(pygame.K_RETURN))


def go_to_row(app, index):
    way = pygame.K_DOWN if index > app.selected else pygame.K_UP
    for _ in range(abs(index - app.selected)):
        app.handle(key(way))


def test_the_back_row_leaves_settings(app):
    open_settings(app)
    go_to_row(app, BACK_ROW)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "game"


def test_right_and_left_change_the_difficulty(app):
    open_settings(app)
    assert app.settings.difficulty is Difficulty.REGULAR
    app.handle(key(pygame.K_RIGHT))
    assert app.settings.difficulty is Difficulty.HARD
    app.handle(key(pygame.K_LEFT))
    app.handle(key(pygame.K_LEFT))
    assert app.settings.difficulty is Difficulty.EASY
    app.handle(key(pygame.K_LEFT))
    assert app.settings.difficulty is Difficulty.EASY  # it stops at the end


def test_enter_goes_round_the_choices(app):
    open_settings(app)
    for expected in (Difficulty.HARD, Difficulty.EXPERT, Difficulty.EASY):
        app.handle(key(pygame.K_RETURN))
        assert app.settings.difficulty is expected


def test_sound_and_volume_can_be_changed(app):
    open_settings(app)
    go_to_row(app, menu.SETTINGS_ROWS.index("sound"))
    app.handle(key(pygame.K_LEFT))
    assert not app.settings.sound and app.audio.muted
    app.handle(key(pygame.K_RIGHT))
    assert app.settings.sound and not app.audio.muted
    app.handle(key(pygame.K_DOWN))
    app.handle(key(pygame.K_LEFT))
    assert app.settings.volume == 70


def test_left_and_right_on_back_do_nothing(app):
    open_settings(app)
    go_to_row(app, BACK_ROW)
    before = app.settings.to_dict()
    app.handle(key(pygame.K_LEFT))
    app.handle(key(pygame.K_RIGHT))
    assert app.settings.to_dict() == before


@pytest.mark.parametrize(
    ("difficulty", "ms"),
    [
        (Difficulty.EASY, 350),
        (Difficulty.REGULAR, 250),
        (Difficulty.HARD, 180),
        (Difficulty.EXPERT, 125),
    ],
)
def test_the_difficulty_sets_how_fast_the_snake_moves(difficulty, ms):
    app = App()
    app.settings.difficulty = difficulty
    app.handle(key(pygame.K_RETURN))
    app.update(ms - 1)
    assert app.game.head == (6, 4)
    app.update(1)
    assert app.game.head == (7, 4)


def test_a_new_speed_waits_for_the_next_game(app):
    app.handle(key(pygame.K_RETURN))  # a Regular game
    app.handle(key(pygame.K_p))
    open_pause_settings = [pygame.K_DOWN, pygame.K_RETURN]
    for k in open_pause_settings:
        app.handle(key(k))
    app.handle(key(pygame.K_RIGHT))  # Hard
    assert "next game" in app.panel().note
    app.handle(key(pygame.K_ESCAPE))
    app.handle(key(pygame.K_UP))
    app.handle(key(pygame.K_RETURN))  # resume
    get_ready(app)
    app.update(Difficulty.HARD.interval_ms)
    assert app.game.head == (6, 4)  # still the Regular pace
    app.update(INTERVAL - Difficulty.HARD.interval_ms)
    assert app.game.head == (7, 4)


def test_the_paused_menu_can_go_back_to_the_main_menu(started):
    started.update(INTERVAL)
    started.handle(key(pygame.K_p))
    started.handle(key(pygame.K_DOWN))
    started.handle(key(pygame.K_DOWN))
    started.handle(key(pygame.K_RETURN))  # "Main menu"
    assert started.game.status is Status.READY
    assert started.game.head == (6, 4)
    assert started.panel().heading == "Fake Snake"


def test_after_losing_play_again_starts_a_new_game(started):
    started.update(INTERVAL * 8)
    assert started.game.status is Status.LOST
    assert started.panel().rows[0].label == "Play again"
    started.handle(key(pygame.K_RETURN))
    assert started.game.running and started.game.score == 0


def test_the_menu_highlight_starts_from_the_top_in_each_new_state(started):
    started.handle(key(pygame.K_p))
    started.handle(key(pygame.K_DOWN))
    assert started.panel().selected == 1
    started.handle(key(pygame.K_ESCAPE))  # resume
    get_ready(started)
    started.handle(key(pygame.K_p))
    assert started.panel().selected == 0


def test_m_works_on_every_screen(app):
    open_settings(app)
    app.handle(key(pygame.K_m))
    assert not app.settings.sound


def test_arrows_still_steer_while_playing(started):
    started.handle(key(pygame.K_UP))
    started.update(INTERVAL)
    assert started.game.head == (6, 3)


def test_the_view_tells_the_renderer_the_difficulty_and_sound(app):
    assert app.view().difficulty == "Regular"
    assert app.view().muted is False
    app.handle(key(pygame.K_m))
    assert app.view().muted is True


def test_there_is_no_panel_while_playing(started):
    assert started.view().panel is None


# --- settings are kept between runs ----------------------------------------------------------


def test_settings_are_saved_as_they_change_and_loaded_next_time(tmp_path):
    first = settings_app(tmp_path)
    open_settings(first)
    first.handle(key(pygame.K_RIGHT))  # Hard
    first.handle(key(pygame.K_m))  # sound off
    second = settings_app(tmp_path)
    assert second.settings.difficulty is Difficulty.HARD
    assert not second.settings.sound
    assert second.audio.muted
    assert second.view().difficulty == "Hard"


def test_an_unchanged_setting_is_not_rewritten(tmp_path):
    app = settings_app(tmp_path)
    open_settings(app)
    app.handle(key(pygame.K_LEFT))
    app.handle(key(pygame.K_LEFT))
    app.handle(key(pygame.K_LEFT))  # already at Easy
    mtime = (tmp_path / "settings.json").stat().st_mtime_ns
    app.handle(key(pygame.K_LEFT))
    assert (tmp_path / "settings.json").stat().st_mtime_ns == mtime


def test_a_damaged_settings_file_starts_with_the_defaults(tmp_path):
    (tmp_path / "settings.json").write_text("{ nonsense")
    app = settings_app(tmp_path)
    assert app.settings.difficulty is Difficulty.REGULAR


def test_a_settings_file_that_cannot_be_written_does_not_stop_the_game(tmp_path):
    app = App(store=FileStore(tmp_path / "missing-folder" / "settings.json"))
    open_settings(app)
    app.handle(key(pygame.K_RIGHT))
    assert app.settings.difficulty is Difficulty.HARD  # still applies this session


def test_an_app_without_a_settings_path_touches_no_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = App()
    open_settings(app)
    app.handle(key(pygame.K_RIGHT))
    assert list(tmp_path.iterdir()) == []


# --- the mouse -------------------------------------------------------------------------------


def click(pos, button=1):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button)


def move(pos):
    return pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0))


def layout_of(app):
    from snake.ui import panel_layout

    return panel_layout(app.renderer.fonts, app.panel(), app.renderer.board_rect)


def row_centre(app, index):
    return layout_of(app).rows[index].center


def arrow_centre(app, index, side):
    return layout_of(app).arrows[index][0 if side < 0 else 1].center


def test_clicking_play_starts_the_game(app):
    app.handle(click(row_centre(app, 0)))
    assert app.game.running


def test_clicking_a_row_that_is_not_highlighted_chooses_it(app):
    app.handle(click(row_centre(app, 1)))  # "Settings"
    assert app.page.value == "settings"


def test_moving_the_pointer_over_a_row_highlights_it(app):
    app.handle(move(row_centre(app, 1)))
    assert app.panel().selected == 1
    app.handle(move((5, 5)))  # off the panel: the highlight stays
    assert app.panel().selected == 1


def test_clicking_outside_the_panel_or_with_another_button_does_nothing(app):
    app.handle(click((5, 5)))
    app.handle(click(row_centre(app, 0), button=3))
    assert not app.game.running


def test_clicking_the_arrows_changes_a_setting(app):
    app.handle(click(row_centre(app, 1)))
    assert app.page.value == "settings"
    app.handle(click(arrow_centre(app, 0, +1)))
    assert app.settings.difficulty is Difficulty.HARD
    app.handle(click(arrow_centre(app, 0, -1)))
    app.handle(click(arrow_centre(app, 0, -1)))
    assert app.settings.difficulty is Difficulty.EASY
    app.handle(click(arrow_centre(app, 0, -1)))
    assert app.settings.difficulty is Difficulty.EASY  # stops at the end


def test_clicking_a_choice_goes_round_and_clicking_back_leaves(app):
    app.handle(click(row_centre(app, 1)))
    app.handle(click(row_centre(app, menu.SETTINGS_ROWS.index("sound"))))
    assert not app.settings.sound
    app.handle(click(row_centre(app, BACK_ROW)))
    assert app.page.value == "game"


def test_the_corner_button_pauses_a_game_and_resumes_it(started):
    from snake.constants import MENU_BUTTON

    assert started.view().button == "menu"
    started.handle(click(pygame.Rect(*MENU_BUTTON).center))
    assert started.game.status is Status.PAUSED
    assert started.view().button == "close"
    started.handle(click(pygame.Rect(*MENU_BUTTON).center))
    get_ready(started)
    assert started.game.status is Status.PLAYING


def test_the_corner_button_closes_the_settings(app):
    from snake.constants import MENU_BUTTON

    assert app.view().button is None  # the title is already a menu
    app.handle(click(row_centre(app, 1)))
    assert app.view().button == "close"
    app.handle(click(pygame.Rect(*MENU_BUTTON).center))
    assert app.page.value == "game"


def test_the_corner_button_is_hot_under_the_pointer(started):
    from snake.constants import MENU_BUTTON

    assert not started.view().button_hot
    started.handle(move(pygame.Rect(*MENU_BUTTON).center))
    assert started.view().button_hot


def test_a_hidden_game_over_panel_cannot_be_clicked(started):
    started.update(INTERVAL * 8)  # into the wall
    started.renderer.draw(started.game, 1.0, 0, started.view())  # the death animation begins
    assert not started.renderer.panel_ready(started.game)
    centre = layout_of(started).rows[0].center
    started.handle(click(centre))
    assert started.game.status is Status.LOST


def test_clicking_while_playing_does_not_steer_or_pause(started):
    started.handle(click((300, 300)))
    assert started.game.status is Status.PLAYING


# --- getting ready after a pause ---------------------------------------------------------------


@pytest.fixture
def paused(started):
    started.update(INTERVAL // 2)
    started.handle(key(pygame.K_p))
    return started


def test_resume_starts_a_count_and_the_snake_stays_still_until_it_ends(paused):
    before = (paused.game.head, paused.progress)
    paused.handle(key(pygame.K_RETURN))
    assert paused.counting_down and paused.game.paused
    paused.update(GET_READY - 1)
    assert paused.game.paused and (paused.game.head, paused.progress) == before
    paused.update(1)
    assert not paused.counting_down and paused.game.running


def test_the_count_shows_three_two_one_with_how_far_through_each(paused):
    paused.handle(key(pygame.K_RETURN))
    assert paused.view().countdown == (3, 0.0)
    paused.update(c.COUNTDOWN_STEP_MS // 2)
    number, fraction = paused.view().countdown
    assert number == 3 and fraction == pytest.approx(0.5)
    paused.update(c.COUNTDOWN_STEP_MS // 2)
    assert paused.view().countdown[0] == 2
    paused.update(c.COUNTDOWN_STEP_MS)
    assert paused.view().countdown[0] == 1
    paused.update(c.COUNTDOWN_STEP_MS - 1)
    assert paused.view().countdown[0] == 1  # never shows 0 or a number out of range


def test_no_countdown_and_no_menu_panel_unless_getting_ready(paused):
    assert paused.view().countdown is None and paused.view().panel is not None
    paused.handle(key(pygame.K_RETURN))
    assert paused.view().countdown is not None and paused.view().panel is None


def test_the_count_is_not_made_of_game_time(paused):
    """Moves wait for the count; none are made in a long frame that spans it."""
    paused.handle(key(pygame.K_RETURN))
    head = paused.game.head
    paused.update(GET_READY + INTERVAL // 4)
    assert paused.game.head == head  # only the quarter past the end counted, so no move yet


def test_steering_during_the_count_is_ignored(paused):
    paused.handle(key(pygame.K_RETURN))
    paused.handle(key(pygame.K_UP))
    get_ready(paused)
    assert not paused.game.turns


def test_escape_during_the_count_goes_back_to_the_pause_menu(paused):
    paused.handle(key(pygame.K_RETURN))
    paused.handle(key(pygame.K_ESCAPE))
    assert not paused.counting_down and paused.game.paused
    assert paused.panel().heading == "Paused"
    paused.update(GET_READY * 2)
    assert paused.game.paused  # it did not resume by itself


def test_the_corner_button_cancels_the_count(paused):
    from snake.constants import MENU_BUTTON

    paused.handle(key(pygame.K_RETURN))
    assert paused.view().button == "close"
    paused.handle(click(pygame.Rect(*MENU_BUTTON).center))
    assert not paused.counting_down and paused.game.paused


def test_losing_focus_during_the_count_cancels_it(paused):
    paused.handle(key(pygame.K_RETURN))
    paused.handle(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    assert not paused.counting_down and paused.game.paused


def test_the_menu_cannot_be_clicked_during_the_count(paused):
    paused.handle(key(pygame.K_RETURN))
    paused.handle(click((346, 200)))
    assert paused.counting_down


def test_m_still_works_during_the_count(paused):
    paused.handle(key(pygame.K_RETURN))
    paused.handle(key(pygame.K_m))
    assert not paused.settings.sound and paused.counting_down


def test_the_count_draws_and_the_number_is_visible(paused):
    paused.handle(key(pygame.K_RETURN))
    paused.renderer.draw(paused.game, paused.progress, 0, paused.view())
    centre = paused.renderer.board_rect.center
    around = [
        paused.renderer.screen.get_at((centre[0] + dx, centre[1] + dy))[:3]
        for dx in range(-20, 21, 4)
        for dy in range(-30, 31, 4)
    ]
    assert any(max(p) > 235 for p in around)  # white-ish text over the dimmed board


def test_resuming_again_after_cancelling_gives_a_fresh_count(paused):
    paused.handle(key(pygame.K_RETURN))
    paused.update(GET_READY - 100)
    paused.handle(key(pygame.K_ESCAPE))
    paused.handle(key(pygame.K_RETURN))
    assert paused.view().countdown == (3, 0.0)


# --- graphics --------------------------------------------------------------------------------


def open_graphics(app):
    open_settings(app)
    go_to_row(app, GRAPHICS_ROW)
    app.handle(key(pygame.K_RETURN))


def test_the_renderer_starts_with_the_saved_graphics(app):
    assert app.renderer.graphics is app.settings.graphics


def test_the_graphics_preset_changes_what_the_renderer_draws_at_once(app):
    open_settings(app)
    go_to_row(app, QUALITY_ROW)
    app.handle(key(pygame.K_LEFT))
    assert app.settings.graphics.preset == "medium"
    assert app.renderer.graphics is app.settings.graphics
    app.handle(key(pygame.K_LEFT))
    assert app.renderer.graphics.preset == "low" and not app.renderer.graphics.smooth


def test_customise_graphics_opens_its_own_page_and_escape_goes_back_one_page(app):
    open_graphics(app)
    assert app.page.value == "graphics" and app.panel().heading == "Graphics"
    assert app.panel().selected == 0
    app.handle(key(pygame.K_ESCAPE))
    assert app.page.value == "settings" and app.panel().selected == GRAPHICS_ROW
    app.handle(key(pygame.K_ESCAPE))
    assert app.page.value == "game"


def test_the_back_row_of_the_graphics_page_goes_back_to_settings(app):
    open_graphics(app)
    go_to_row(app, len(menu.GRAPHICS_ROWS) - 1)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "settings"


def test_left_and_right_on_customise_graphics_change_nothing(app):
    open_settings(app)
    go_to_row(app, GRAPHICS_ROW)
    before = app.settings.to_dict()
    app.handle(key(pygame.K_LEFT))
    app.handle(key(pygame.K_RIGHT))
    assert app.settings.to_dict() == before and app.page.value == "settings"


def test_one_option_can_be_changed_and_the_preset_becomes_custom(app):
    open_graphics(app)
    go_to_row(app, list(menu.GRAPHICS_ROWS).index("gfx_shadow"))
    app.handle(key(pygame.K_LEFT))
    assert app.settings.graphics.shadow == "simple"
    assert app.renderer.graphics.shadow == "simple"
    app.handle(key(pygame.K_ESCAPE))
    assert app.panel().rows[QUALITY_ROW].value == "Custom"


def test_enter_goes_round_an_options_choices(app):
    open_graphics(app)
    go_to_row(app, list(menu.GRAPHICS_ROWS).index("gfx_effects"))
    seen = []
    for _ in range(3):
        app.handle(key(pygame.K_RETURN))
        seen.append(app.settings.graphics.effects)
    assert seen == ["off", "reduced", "full"]


def test_the_corner_button_goes_back_a_page_from_graphics(app):
    open_graphics(app)
    assert app.button_state() == "close"
    app.handle(click(c.MENU_BUTTON[:2]))
    assert app.page.value == "settings"


def test_graphics_pages_can_be_clicked(app):
    open_settings(app)
    app.handle(click(row_centre(app, GRAPHICS_ROW)))
    assert app.page.value == "graphics"
    shadow = list(menu.GRAPHICS_ROWS).index("gfx_shadow")
    app.handle(click(arrow_centre(app, shadow, -1)))
    assert app.settings.graphics.shadow == "simple"
    app.handle(click(row_centre(app, len(menu.GRAPHICS_ROWS) - 1)))  # Back
    assert app.page.value == "settings"


def test_graphics_are_saved_and_loaded_next_time(tmp_path):
    first = settings_app(tmp_path)
    open_settings(first)
    go_to_row(first, QUALITY_ROW)
    first.handle(key(pygame.K_LEFT))
    first.handle(key(pygame.K_LEFT))  # Low
    second = settings_app(tmp_path)
    assert second.settings.graphics.preset == "low"
    assert second.renderer.graphics.preset == "low"


# --- the frame-rate readout ------------------------------------------------------------------


def test_f3_shows_and_hides_the_readout_and_it_is_remembered(tmp_path):
    first = settings_app(tmp_path)
    assert first.view().stats is None
    first.handle(key(pygame.K_F3))
    assert first.view().stats and "fps" in first.view().stats
    assert settings_app(tmp_path).settings.show_fps
    first.handle(key(pygame.K_F3))
    assert first.view().stats is None


def test_the_readout_can_be_turned_on_from_the_performance_page(app):
    open_graphics(app)
    go_to_row(app, list(menu.GRAPHICS_ROWS).index(menu.OPEN_PERFORMANCE))
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "performance"
    go_to_row(app, list(menu.PERFORMANCE_ROWS).index("fps"))
    app.handle(key(pygame.K_RIGHT))
    assert app.view().stats is not None


def test_the_loop_feeds_the_readout(play, app):
    app.settings.show_fps = True
    play([[], [], []])  # three frames, each reported as lasting one move
    assert app.stats.fps == pytest.approx(1000 / INTERVAL)
    assert app.stats.draw_avg_ms > 0
    assert str(len(app.game.snake)) in app.view().stats


# --- touch ------------------------------------------------------------------------------------


def press(pos, touch=True):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1, touch=touch)


def drag(pos, touch=True):
    return pygame.event.Event(
        pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(1, 0, 0), touch=touch
    )


def lift(pos, touch=True):
    return pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=1, touch=touch)


def swipe(app, *points, touch=True):
    app.handle(press(points[0], touch))
    for p in points[1:]:
        app.handle(drag(p, touch))
    app.handle(lift(points[-1], touch))


def queued(app):
    return list(app.game.turns)


MIDDLE = (300, 300)
MORE_PAGE_ROW = menu.SETTINGS_ROWS.index(menu.OPEN_MORE)
TOUCH_PAGE_ROW = menu.MORE_ROWS.index(menu.OPEN_TOUCH)  # on the More options page


def open_touch(app):
    """From the title, open Settings, then More options, then Touch controls."""
    open_page(app, MORE_PAGE_ROW)
    assert app.page.value == "more"
    go_to_row(app, TOUCH_PAGE_ROW)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "touch"


def test_a_real_mouse_is_not_a_touch_but_a_finger_is(app):
    assert not app.touch_seen
    app.handle(drag((50, 50), touch=False))
    app.handle(press((50, 50), touch=False))
    assert not app.touch_seen
    app.handle(press((50, 50), touch=True))
    assert app.touch_seen


def test_a_finger_event_alone_shows_touch_is_in_use(app):
    app.handle(pygame.event.Event(pygame.FINGERDOWN, touch_id=1, finger_id=0, x=0.5, y=0.5))
    assert app.touch_seen


def test_auto_does_nothing_until_a_touch_is_seen_then_swipes(started):
    assert started.touch_mode == "off"
    swipe(started, MIDDLE, (300, 240), touch=False)  # a mouse drag
    assert queued(started) == []
    started.handle(press(MIDDLE))  # a finger lands
    assert started.touch_mode == "swipe"
    started.handle(drag((300, 240)))
    assert queued(started) == [Direction.UP]


def test_a_swipe_steers_the_snake_and_it_turns_on_the_next_move(started):
    started.settings.touch = "swipe"
    swipe(started, MIDDLE, (300, 250))
    assert queued(started) == [Direction.UP]
    started.update(INTERVAL)
    assert started.game.head == (6, 3) and started.game.direction is Direction.UP


def test_one_drag_can_steer_twice(started):
    started.settings.touch = "swipe"
    swipe(started, MIDDLE, (300, 250), (250, 250))
    assert queued(started) == [Direction.UP, Direction.LEFT]


def test_nothing_steers_after_the_finger_lifts(started):
    started.settings.touch = "swipe"
    started.handle(press(MIDDLE))
    started.handle(lift(MIDDLE))
    started.handle(drag((300, 200)))
    assert queued(started) == []


def test_a_swipe_does_nothing_unless_the_game_is_playing(app):
    app.settings.touch = "swipe"
    swipe(app, MIDDLE, (300, 240))  # on the title
    assert queued(app) == [] and app.game.status is Status.READY


def test_a_swipe_that_starts_while_paused_does_not_steer_when_resumed(paused):
    paused.settings.touch = "swipe"
    paused.handle(press(MIDDLE))
    paused.game.resume()
    paused.handle(drag((300, 240)))
    assert queued(paused) == []


def test_the_corner_button_still_pauses_and_is_not_a_swipe(started):
    started.settings.touch = "swipe"
    started.handle(press(pygame.Rect(c.MENU_BUTTON).center))
    assert started.game.paused


def test_buttons_steer_and_show_only_while_playing(app):
    app.settings.touch = "buttons"
    assert not app.view().dpad  # on the title
    app.handle(key(pygame.K_RETURN))
    assert app.view().dpad
    up = app.renderer.dpad_rects[Direction.UP]
    app.handle(press((up[0] + up[2] // 2, up[1] + up[3] // 2)))
    assert queued(app) == [Direction.UP]
    assert app.view().dpad_pressed is Direction.UP
    app.handle(lift(MIDDLE))
    assert app.view().dpad_pressed is None
    app.game.pause()
    assert not app.view().dpad


def test_a_thumb_can_slide_from_one_button_to_another(started):
    started.settings.touch = "buttons"
    rects = started.renderer.dpad_rects

    def middle(d):
        x, y, w, h = rects[d]
        return (x + w // 2, y + h // 2)

    started.handle(press(middle(Direction.UP)))
    started.handle(drag(middle(Direction.UP)))  # still on it: no second turn
    started.handle(drag(middle(Direction.LEFT)))
    assert queued(started) == [Direction.UP, Direction.LEFT]
    assert started.view().dpad_pressed is Direction.LEFT


def test_pressing_off_the_buttons_does_nothing(started):
    started.settings.touch = "buttons"
    started.handle(press((60, 100)))
    started.handle(drag((60, 20)))
    assert queued(started) == []


def test_swiping_does_not_steer_in_button_mode_nor_buttons_in_swipe_mode(started):
    started.settings.touch = "buttons"
    swipe(started, MIDDLE, (300, 240))
    assert queued(started) == []
    started.settings.touch = "swipe"
    up = started.renderer.dpad_rects[Direction.UP]
    started.handle(press((up[0] + up[2] // 2, up[1] + up[3] // 2)))
    assert queued(started) == [] and not started.view().dpad


def test_off_ignores_touch_completely(started):
    started.settings.touch = "off"
    swipe(started, MIDDLE, (300, 240))
    assert queued(started) == [] and not started.view().dpad


def test_the_title_tells_a_touch_player_how_to_steer(app):
    assert app.view().footer == menu.TITLE_FOOTER  # the keys, for a keyboard
    app.settings.touch = "swipe"
    assert app.panel().note == "Swipe to steer"
    assert app.view().footer is None  # fingers have no use for them
    app.settings.touch = "buttons"
    assert "arrows" in app.panel().note


def test_tapping_the_menus_still_works_in_every_touch_mode(app):
    for mode in ("auto", "swipe", "buttons", "off"):
        app.settings.touch = mode
        app.handle(press(row_centre(app, 1)))  # "Settings"
        assert app.page.value == "settings", mode
        app.handle(press(pygame.Rect(c.MENU_BUTTON).center))  # close
        assert app.page.value == "game", mode


def test_the_touch_setting_changes_from_the_settings_page_and_is_saved(tmp_path):
    first = settings_app(tmp_path)
    open_touch(first)
    assert first.page.value == "touch" and first.panel().heading == "Touch controls"
    first.handle(key(pygame.K_RIGHT))
    assert first.settings.touch == "swipe"
    first.handle(key(pygame.K_RETURN))  # Enter goes round
    assert first.settings.touch == "buttons"
    assert settings_app(tmp_path).settings.touch == "buttons"


def test_it_can_be_changed_by_tapping_its_arrows(app):
    open_settings(app)
    app.handle(press(row_centre(app, MORE_PAGE_ROW)))
    assert app.page.value == "more"
    app.handle(press(row_centre(app, TOUCH_PAGE_ROW)))
    assert app.page.value == "touch"
    app.handle(press(arrow_centre(app, 0, +1)))  # the first row: Controls
    assert app.settings.touch == "swipe" and app.touch_seen


def test_a_browser_that_says_it_is_a_phone_starts_with_touch_seen(monkeypatch):
    import types

    from snake import app as app_module

    phone = types.SimpleNamespace(
        navigator=types.SimpleNamespace(maxTouchPoints=5),
        matchMedia=lambda query: types.SimpleNamespace(matches=True),
    )
    monkeypatch.setattr(app_module, "in_browser", lambda: True)
    monkeypatch.setitem(__import__("sys").modules, "platform", types.SimpleNamespace(window=phone))
    assert app_module.touch_device()
    phone.navigator.maxTouchPoints = 0
    assert not app_module.touch_device()


def test_a_desktop_does_not_ask_the_browser(app):
    from snake.app import touch_device

    assert not touch_device()


# --- the sub-pages ----------------------------------------------------------------------------


def test_each_sub_page_goes_back_to_the_row_it_was_opened_from(app):
    open_settings(app)
    go_to_row(app, MORE_PAGE_ROW)
    app.handle(key(pygame.K_RETURN))
    go_to_row(app, TOUCH_PAGE_ROW)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "touch"
    app.handle(key(pygame.K_ESCAPE))
    assert app.page.value == "more" and app.panel().selected == TOUCH_PAGE_ROW
    app.handle(key(pygame.K_ESCAPE))
    assert app.page.value == "settings" and app.panel().selected == MORE_PAGE_ROW

    go_to_row(app, GRAPHICS_ROW)
    app.handle(key(pygame.K_RETURN))
    performance = list(menu.GRAPHICS_ROWS).index(menu.OPEN_PERFORMANCE)
    go_to_row(app, performance)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "performance"
    app.handle(key(pygame.K_ESCAPE))  # back to graphics, on the Performance row
    assert app.page.value == "graphics" and app.panel().selected == performance
    app.handle(key(pygame.K_ESCAPE))  # back to settings, on Customise graphics
    assert app.page.value == "settings" and app.panel().selected == GRAPHICS_ROW
    app.handle(key(pygame.K_ESCAPE))
    assert app.page.value == "game"


@pytest.mark.parametrize(("name", "row"), [("more", MORE_PAGE_ROW), ("graphics", GRAPHICS_ROW)])
def test_the_back_row_leaves_each_sub_page_for_the_settings(app, name, row):
    open_page(app, row)
    assert app.page.value == name
    go_to_row(app, len(menu.PAGE_ROWS[name]) - 1)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "settings"
    app.handle(key(pygame.K_ESCAPE))
    assert app.page.value == "game"


def test_the_corner_button_goes_back_one_page_from_performance(app):
    open_page(app, GRAPHICS_ROW)
    go_to_row(app, list(menu.GRAPHICS_ROWS).index(menu.OPEN_PERFORMANCE))
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "performance"
    app.handle(press(pygame.Rect(c.MENU_BUTTON).center))
    assert app.page.value == "graphics"


def test_left_and_right_on_a_row_that_opens_a_page_change_nothing(app):
    open_settings(app)
    go_to_row(app, MORE_PAGE_ROW)
    before = app.settings.to_dict()
    app.handle(key(pygame.K_LEFT))
    app.handle(key(pygame.K_RIGHT))
    assert app.settings.to_dict() == before and app.page.value == "settings"


def test_every_page_can_be_opened_and_changed_by_tapping(app):
    open_settings(app)
    app.handle(press(row_centre(app, MORE_PAGE_ROW)))
    app.handle(press(row_centre(app, TOUCH_PAGE_ROW)))
    app.handle(press(arrow_centre(app, 1, -1)))  # Button side: left
    assert app.page.value == "touch" and app.settings.pad_side == "left"
    app.handle(press(row_centre(app, len(menu.TOUCH_ROWS) - 1)))  # Back
    assert app.page.value == "more"
    app.handle(press(row_centre(app, len(menu.MORE_ROWS) - 1)))  # Back
    assert app.page.value == "settings"


# --- each new setting takes effect ---------------------------------------------------------------


def change(app, row_id, step=+1):
    """Open Touch controls from the title and change one of its rows with an arrow key."""
    open_touch(app)
    go_to_row(app, list(menu.PAGE_ROWS[app.page.value]).index(row_id))
    app.handle(key(pygame.K_RIGHT if step > 0 else pygame.K_LEFT))


def test_the_arrows_move_to_the_chosen_side_and_size_at_once(app):
    change(app, "pad_side", -1)
    assert app.renderer.pad_side == "left" and app.settings.pad_side == "left"
    go_to_row(app, 2)
    app.handle(key(pygame.K_RIGHT))
    assert app.renderer.pad_size == "large"
    rects = app.renderer.dpad_rects
    assert rects[Direction.UP][2] == c.DPAD_SIZES["large"]
    assert max(x for x, *_ in rects.values()) < c.SCREEN_WIDTH / 2


def test_buttons_steer_from_where_they_now_are(started):
    started.settings.touch = "buttons"
    started.settings.pad_side = "left"
    started.settings.pad_size = "large"
    started._apply_settings()
    rects = started.renderer.dpad_rects
    x, y, w, h = rects[Direction.UP]
    started.handle(press((x + w // 2, y + h // 2)))
    assert queued(started) == [Direction.UP]
    started.handle(lift((0, 0)))
    old = (c.SCREEN_WIDTH - 60, c.SCREEN_HEIGHT - 100)  # where the arrows used to be
    started.handle(press(old))
    assert queued(started) == [Direction.UP]  # nothing new


def test_swipe_sensitivity_changes_how_far_a_drag_must_go(started):
    started.settings.touch = "swipe"
    for feel, turns in (("low", []), ("medium", []), ("high", [Direction.UP])):
        started.settings.swipe_feel = feel
        started._apply_settings()
        started.game.turns.clear()
        swipe(started, MIDDLE, (300, 282))  # 18 pixels
        assert queued(started) == turns, feel


def test_the_turn_click_setting_reaches_the_audio(app):
    assert app.audio.turn_click
    open_page(app, MORE_PAGE_ROW)
    go_to_row(app, menu.MORE_ROWS.index("turn_sound"))
    app.handle(key(pygame.K_LEFT))
    assert not app.settings.turn_sound and not app.audio.turn_click


def test_the_saved_settings_are_applied_when_the_game_starts(tmp_path):
    first = settings_app(tmp_path)
    for name, step in (("pad_side", -1), ("swipe_feel", +1), ("frame_rate", -1)):
        first.settings.adjust(name, step)
    first.settings.pad_size = "small"
    first._change_setting("turn_sound", -1)
    second = settings_app(tmp_path)
    assert (second.renderer.pad_side, second.renderer.pad_size) == ("left", "small")
    assert second._swipe.distance == c.SWIPE_DISTANCES["high"]
    assert second._frame_divisor == 2 and not second.audio.turn_click


# --- the frame rate ---------------------------------------------------------------------------------


def run_frames(app, monkeypatch, frames):
    """Run the loop for this many frames, each lasting one move; returns the times drawn."""
    drawn = []
    real = app.renderer.draw
    monkeypatch.setattr(
        app.renderer, "draw", lambda *a, **k: (drawn.append(len(drawn)), real(*a, **k))[1]
    )
    quit_event = pygame.event.Event(pygame.QUIT)
    batches = iter([[key(pygame.K_RETURN)], *[[]] * (frames - 1), [quit_event]])
    monkeypatch.setattr(pygame.event, "get", lambda *a, **k: next(batches, [quit_event]))
    app.clock = FakeClock(INTERVAL)
    asyncio.run(app.run())
    return drawn


@pytest.mark.parametrize(("rate", "every"), [("full", 1), ("half", 2), ("third", 3)])
def test_the_frame_rate_setting_draws_every_nth_refresh(app, monkeypatch, rate, every):
    app.settings.frame_rate = rate
    app._apply_settings()
    drawn = run_frames(app, monkeypatch, 12)
    assert len(drawn) == 12 // every  # the first frame is drawn, then every nth


def test_skipping_drawing_does_not_change_the_game(monkeypatch):
    heads = {}
    for rate in ("full", "third"):
        app = App(sound=False)
        app.settings.frame_rate = rate
        app._apply_settings()
        run_frames(app, monkeypatch, 3)
        heads[rate] = (app.game.head, app.game.status)
    assert heads["full"] == heads["third"]


def test_the_readout_reports_the_rate_drawn_not_the_refresh_rate(monkeypatch):
    rates = {}
    for rate in ("full", "half"):
        app = App(sound=False)
        app.settings.frame_rate = rate
        app._apply_settings()
        app.stats = FrameStats(refresh=1)  # report every frame, not every 30th
        run_frames(app, monkeypatch, 40)
        rates[rate] = app.stats.fps
    assert rates["full"] == pytest.approx(1000 / INTERVAL)
    assert rates["half"] == pytest.approx(rates["full"] / 2, rel=0.1)  # the first frame is short


def test_changing_the_frame_rate_applies_at_once(app):
    open_graphics(app)
    go_to_row(app, list(menu.GRAPHICS_ROWS).index(menu.OPEN_PERFORMANCE))
    app.handle(key(pygame.K_RETURN))
    app.handle(key(pygame.K_LEFT))  # Frame rate: Half
    assert app.settings.frame_rate == "half" and app._frame_divisor == 2


# --- WASD ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("letter", "arrow", "direction"),
    [
        (pygame.K_w, pygame.K_UP, Direction.UP),
        (pygame.K_s, pygame.K_DOWN, Direction.DOWN),
    ],
)
def test_wasd_steers_like_the_arrow_keys(letter, arrow, direction):
    for pressed in (letter, arrow):
        app = App()
        app.handle(key(pygame.K_RETURN))
        app.handle(key(pressed))
        assert queued(app) == [direction]


def test_each_of_wasd_is_one_way():
    app = App()
    app.handle(key(pygame.K_RETURN))
    for pressed, expected in (
        (pygame.K_w, [Direction.UP]),
        (pygame.K_a, [Direction.UP, Direction.LEFT]),
    ):
        app.handle(key(pressed))
        assert queued(app) == expected
    other = App()
    other.handle(key(pygame.K_RETURN))
    other.handle(key(pygame.K_w))
    other.update(INTERVAL)
    other.handle(key(pygame.K_d))
    assert queued(other) == [Direction.RIGHT]


def test_w_and_s_move_the_highlight_in_the_menus_and_a_and_d_change_a_value(app):
    app.handle(key(pygame.K_s))
    assert app.selected == 1
    app.handle(key(pygame.K_w))
    assert app.selected == 0
    app.handle(key(pygame.K_s))
    app.handle(key(pygame.K_RETURN))  # Settings; the first row is the difficulty
    assert app.page.value == "settings" and app.selected == 0
    app.handle(key(pygame.K_d))
    assert app.settings.difficulty is Difficulty.HARD
    app.handle(key(pygame.K_a))
    assert app.settings.difficulty is Difficulty.REGULAR
    app.handle(key(pygame.K_s))
    assert app.selected == 1


# --- the virtual joystick ---------------------------------------------------------------------


def stick_geometry(app):
    size = c.DPAD_SIZES[app.settings.pad_size]
    centre = touch.joystick_centre(c.SCREEN_SIZE, app.settings.pad_side, size)
    return centre, touch.joystick_radius(size)


def pull(app, dx, dy):
    """Put a thumb on the stick, if it is not already, and drag it by (dx, dy) from the middle."""
    (cx, cy), _ = stick_geometry(app)
    if not app._stick.active:
        app.handle(press((round(cx), round(cy))))
    app.handle(drag((round(cx + dx), round(cy + dy))))


def test_the_joystick_shows_only_while_playing_and_only_in_joystick_mode(app):
    app.settings.touch = "joystick"
    assert not app.view().joystick  # on the title
    app.handle(key(pygame.K_RETURN))
    assert app.view().joystick and app.view().stick is None
    app.game.pause()
    assert not app.view().joystick
    app.game.resume()
    app.settings.touch = "swipe"
    assert not app.view().joystick


def test_pulling_the_stick_a_way_steers_that_way(started):
    started.settings.touch = "joystick"
    pull(started, 0, -60)
    assert queued(started) == [Direction.UP]


def test_a_stick_pulled_only_a_little_points_nowhere(started):
    started.settings.touch = "joystick"
    pull(started, 0, -8)
    assert queued(started) == []
    assert started.view().stick is not None  # the knob follows the thumb all the same


def test_the_stick_turns_again_when_moved_to_another_way(started):
    started.settings.touch = "joystick"
    pull(started, 0, -60)
    pull(started, -60, 0)
    assert queued(started) == [Direction.UP, Direction.LEFT]


def test_a_stick_held_over_keeps_asking_so_a_turn_the_game_could_not_take_yet_is_not_lost(started):
    started.settings.touch = "joystick"
    started.handle(key(pygame.K_UP))
    started.handle(key(pygame.K_LEFT))  # two turns waiting: the most it holds
    pull(started, 0, 60)  # down, from left: allowed, but there is no room yet
    assert queued(started) == [Direction.UP, Direction.LEFT]
    started.update(INTERVAL)
    started.update(INTERVAL)
    assert queued(started) == [Direction.DOWN]


def test_letting_go_stops_the_stick_steering(started):
    started.settings.touch = "joystick"
    pull(started, 0, -60)
    started.handle(lift(MIDDLE))
    assert started.view().stick is None and not started._stick.active
    started.update(INTERVAL)
    started.update(INTERVAL)
    assert queued(started) == []  # the one turn it made was taken, and it asked for no more
    assert started.game.direction is Direction.UP


def test_a_press_away_from_the_stick_does_nothing(started):
    started.settings.touch = "joystick"
    started.handle(press((60, 100)))
    started.handle(drag((60, 20)))
    assert queued(started) == [] and started.view().stick is None


@pytest.mark.parametrize("side", touch.PAD_SIDES)
@pytest.mark.parametrize("size", touch.PAD_SIZES)
def test_the_stick_sits_where_the_side_and_size_say(started, side, size):
    started.settings.touch = "joystick"
    started.settings.pad_side, started.settings.pad_size = side, size
    started._apply_settings()
    other = "left" if side == "right" else "right"
    (cx, cy), _ = stick_geometry(started)
    started.handle(press((round(cx), round(cy))))
    assert started._stick.active
    started.handle(lift((0, 0)))
    far = touch.joystick_centre(c.SCREEN_SIZE, other, c.DPAD_SIZES[size])
    started.handle(press((round(far[0]), round(far[1]))))
    assert not started._stick.active


def test_the_knob_cannot_be_pulled_further_than_its_travel(started):
    started.settings.touch = "joystick"
    pull(started, 500, 0)
    dx, dy = started.view().stick
    _, radius = stick_geometry(started)
    assert dx == pytest.approx(radius * c.JOYSTICK_TRAVEL) and dy == 0


@pytest.mark.parametrize("mode", ["swipe", "buttons", "off"])
def test_the_stick_is_not_picked_up_in_other_modes(started, mode):
    started.settings.touch = mode
    (cx, cy), _ = stick_geometry(started)
    started.handle(press((round(cx), round(cy))))
    assert not started._stick.active and started.view().stick is None


def test_a_swipe_elsewhere_does_not_steer_in_joystick_mode(started):
    started.settings.touch = "joystick"
    swipe(started, MIDDLE, (300, 240))
    assert queued(started) == []


def test_the_title_tells_a_joystick_player_how_to_steer(app):
    app.settings.touch = "joystick"
    assert app.panel().note == "Use the stick to steer"


# --- a swipe that starts outside the canvas (the page passes it on) ---------------------------


class FakePage:
    """Stands in for the browser's window: remembers what the game told it."""

    def __init__(self):
        self.told = []

    def swipe_anywhere(self, on):
        self.told.append(on)


def test_the_page_is_told_when_a_swipe_outside_the_canvas_should_steer():
    page = FakePage()
    app = App(window=page)
    app.settings.touch = "swipe"
    app.update(16)
    assert page.told == []  # on the title, nothing to steer
    app.handle(key(pygame.K_RETURN))
    app.update(16)
    app.update(16)
    assert page.told == [True]  # once, not every frame
    app.game.pause()
    app.update(16)
    assert page.told == [True, False]


@pytest.mark.parametrize("mode", ["buttons", "joystick", "off"])
def test_the_page_is_not_told_to_pass_swipes_on_in_other_modes(mode):
    page = FakePage()
    app = App(window=page)
    app.settings.touch = mode
    app.handle(key(pygame.K_RETURN))
    app.update(16)
    assert page.told == []


def test_a_page_that_cannot_be_told_is_fine():
    class Broken:
        def swipe_anywhere(self, on):
            raise RuntimeError("no such thing")

    app = App(window=Broken())
    app.settings.touch = "swipe"
    app.handle(key(pygame.K_RETURN))
    app.update(16)  # no error


# --- speed-up ---------------------------------------------------------------------------------------


def test_without_speed_up_the_pace_stays_the_same_as_the_score_rises(app):
    app.handle(key(pygame.K_RETURN))
    app.game.score = 10
    app.update(INTERVAL)
    assert app.interval_ms == INTERVAL


def test_with_speed_up_a_higher_score_makes_the_moves_come_sooner(app):
    app.settings.speed_up = True
    app.handle(key(pygame.K_RETURN))
    assert app.interval_ms == INTERVAL
    app.game.food = (0, 0)  # not in the snake's way: eating would change the score again
    app.game.score = 10
    app.update(INTERVAL)  # a move, which looks at the score
    assert app.interval_ms == speed_up_interval(INTERVAL, 10) < INTERVAL


def test_speed_up_starts_again_from_the_difficulty_on_a_new_game(app):
    app.settings.speed_up = True
    app.handle(key(pygame.K_RETURN))
    app.game.score = 15
    app.update(INTERVAL)
    assert app.interval_ms < INTERVAL
    app.game.reset()
    app.handle(key(pygame.K_RETURN))
    assert app.interval_ms == INTERVAL


def test_speed_up_chosen_in_the_pause_menu_waits_for_the_next_game(started):
    started.game.pause()
    started.settings.adjust("speed_up", +1)
    started.game.score = 15
    started.game.resume()
    started.update(INTERVAL)
    assert started.interval_ms == INTERVAL


# --- accessibility ------------------------------------------------------------------------------------


def test_reduced_motion_and_the_colour_blind_colours_reach_the_renderer_at_once(app):
    assert not app.renderer.reduced_motion and app.renderer.palette is palette.STANDARD
    open_page(app, MORE_PAGE_ROW)
    go_to_row(app, menu.MORE_ROWS.index("reduced_motion"))
    app.handle(key(pygame.K_RIGHT))
    assert app.settings.reduced_motion and app.renderer.reduced_motion
    go_to_row(app, menu.MORE_ROWS.index("colour_blind"))
    app.handle(key(pygame.K_RIGHT))
    assert app.renderer.palette is palette.COLOUR_BLIND
    app.handle(key(pygame.K_LEFT))
    assert app.renderer.palette is palette.STANDARD


def test_the_accessibility_settings_are_applied_when_the_game_starts(tmp_path):
    first = settings_app(tmp_path)
    first._change_setting("reduced_motion", +1)
    first._change_setting("colour_blind", +1)
    second = settings_app(tmp_path)
    assert second.renderer.reduced_motion and second.renderer.palette is palette.COLOUR_BLIND


# --- developer mode ---------------------------------------------------------------------------------


def dev_app(**options):
    return App(dev=DevOptions(**options))


def eat_the_food(game):
    """Put the head next to the food, facing it, and move onto it."""
    x, y = game.food
    side = -1 if x > 0 else 1
    game.snake = [(x + side, y)]
    game.previous_snake = list(game.snake)
    game.direction = Direction.RIGHT if side < 0 else Direction.LEFT
    game.step()


def food_sequence(app, count=6):
    """Where the food is at the start, and after each of the next few has been eaten."""
    app.handle(key(pygame.K_RETURN))
    cells = [app.game.food]
    for _ in range(count - 1):
        eat_the_food(app.game)
        cells.append(app.game.food)
    return cells


def test_the_same_seed_gives_the_same_food_in_every_game():
    one, two = dev_app(seed=5), dev_app(seed=5)
    assert food_sequence(one) == food_sequence(two)
    assert food_sequence(dev_app(seed=6)) != food_sequence(one)


def test_every_game_with_a_seed_starts_the_same_not_just_the_first():
    seeded = dev_app(seed=3)
    seeded.handle(key(pygame.K_RETURN))
    first = seeded.game.food
    seeded.game.status = Status.LOST
    seeded.handle(key(pygame.K_RETURN))  # Play again
    assert seeded.game.running and seeded.game.food == first


def test_without_options_nothing_is_seeded_or_changed(app):
    assert not app.dev.enabled and not app.debug and app.dev.slow == 1
    app.handle(key(pygame.K_RETURN))
    assert len(app.game.snake) == 1 and app.game.snake == [app.shape.start]
    app.handle(key(pygame.K_F4))
    assert not app.debug  # the overlay is for developer mode only


def test_a_chosen_length_and_food_start_the_game_there():
    app = dev_app(length=30, food=(11, 8))
    app.handle(key(pygame.K_RETURN))
    assert len(app.game.snake) == 30 and len(set(app.game.snake)) == 30
    assert app.game.food == (11, 8)
    assert app.game.running
    app.update(INTERVAL)  # and it can move
    assert app.game.running and len(app.game.snake) == 30


def test_food_on_the_snake_is_ignored_and_the_game_still_starts():
    app = dev_app(length=30, food=(0, 0))  # the tail is there
    app.handle(key(pygame.K_RETURN))
    assert app.game.food not in app.game.snake and app.game.running
    outside = dev_app(food=(99, 99))
    outside.handle(key(pygame.K_RETURN))
    assert outside.game.running and outside.game.grid.contains(outside.game.food)


def test_a_long_snake_fits_the_tall_board_too():
    app = dev_app(length=60)
    app.shape = TALL
    app._build_board()
    app.handle(key(pygame.K_RETURN))
    assert len(app.game.snake) == 60 and all(app.game.grid.contains(p) for p in app.game.snake)


def test_slow_motion_stretches_time():
    normal, slow = dev_app(), dev_app(slow=4.0)
    for app in (normal, slow):
        app.handle(key(pygame.K_RETURN))
        app.update(INTERVAL)
    assert normal.game.head == (normal.shape.start[0] + 1, normal.shape.start[1])  # moved once
    assert slow.game.head == slow.shape.start  # not yet: a quarter of the way
    assert slow.progress == pytest.approx(0.25)
    for _ in range(3):
        slow.update(INTERVAL)
    assert slow.game.head == (slow.shape.start[0] + 1, slow.shape.start[1])


def test_f4_turns_the_overlay_on_and_off_in_developer_mode():
    app = dev_app(seed=1)
    assert not app.debug and app.view().debug is None
    app.handle(key(pygame.K_F4))
    assert app.debug and app.view().debug
    app.handle(key(pygame.K_F4))
    assert not app.debug


def test_the_debug_option_starts_with_the_overlay_on_and_says_what_is_going_on():
    app = dev_app(debug=True, slow=2.0, seed=9, length=5)
    app.handle(key(pygame.K_RETURN))
    lines = app.view().debug
    text = " ".join(lines)
    assert "slow x2" in text and "seed 9" in text and "length 5" in text
    assert f"{INTERVAL} ms" in text


# --- the leaderboard ----------------------------------------------------------------------------------

TODAY = "2026-12-27"
SAVE_ROW = menu.INITIALS_ROWS.index(menu.SAVE_SCORE)
SCORES_ROW = [r.id for r in menu.game_panel(Status.READY).rows].index(menu.OPEN_SCORES)


def scoring_app(tmp_path):
    return App(
        store=FileStore(tmp_path / "settings.json"),
        scores_store=FileStore(tmp_path / "scores.json"),
        today=lambda: TODAY,
    )


def finish(app, score, status=Status.LOST):
    """Play a game that ends with this score."""
    app.handle(key(pygame.K_RETURN))
    app.game.score = score
    app.game.status = status
    app.update(0)


def test_a_game_that_makes_the_table_asks_for_initials_and_enter_saves_them(tmp_path):
    app = scoring_app(tmp_path)
    finish(app, 7)
    assert app.page.value == "initials"
    panel = app.panel()
    assert panel.heading == "New high score!" and panel.selected == SAVE_ROW
    assert "7" in panel.note
    app.handle(key(pygame.K_RETURN))  # Save is already highlighted, with the last initials
    assert app.page.value == "game" and app.game.status is Status.LOST
    assert app.scores.table("regular")[0].score == 7
    assert app.scores.table("regular")[0].initials == "AAA"
    assert app.scores.table("regular")[0].date == TODAY
    assert load_scores(FileStore(tmp_path / "scores.json")).best("regular") == 7
    assert "New best" in app.panel().note and app.panel().selected == 0


def test_a_game_with_no_score_goes_straight_to_the_game_over_panel(tmp_path):
    app = scoring_app(tmp_path)
    finish(app, 0)
    assert app.page.value == "game" and app.panel().heading == "Game over"
    assert app.scores.table("regular") == []


def test_the_initials_are_set_with_the_arrows_and_remembered_for_next_time(tmp_path):
    app = scoring_app(tmp_path)
    finish(app, 4)
    go_to_row(app, 0)
    app.handle(key(pygame.K_RIGHT))  # A -> B
    go_to_row(app, 1)
    app.handle(key(pygame.K_LEFT))  # A -> Z, round the end
    go_to_row(app, 2)
    app.handle(key(pygame.K_RETURN))  # Enter goes round: A -> B
    assert [r.value for r in app.panel().rows[:3]] == ["B", "Z", "B"]
    go_to_row(app, SAVE_ROW)
    app.handle(key(pygame.K_RIGHT))  # an arrow on Save must not save
    assert app.page.value == "initials"
    app.handle(key(pygame.K_RETURN))
    assert app.scores.table("regular")[0].initials == "BZB"
    assert App(store=FileStore(tmp_path / "settings.json")).settings.initials == "BZB"
    finish(app, 6)  # the next time starts from them
    assert [r.value for r in app.panel().rows[:3]] == ["B", "Z", "B"]


def test_the_arrows_can_be_tapped_to_set_the_initials(tmp_path):
    app = scoring_app(tmp_path)
    finish(app, 4)
    app.handle(press(arrow_centre(app, 0, +1)))
    app.handle(press(arrow_centre(app, 0, +1)))
    assert app.panel().rows[0].value == "C"
    app.handle(press(row_centre(app, SAVE_ROW)))
    assert app.scores.table("regular")[0].initials == "CAA"


def test_skipping_leaves_the_score_out(tmp_path):
    app = scoring_app(tmp_path)
    finish(app, 9)
    app.handle(key(pygame.K_ESCAPE))
    assert app.page.value == "game" and app.panel().heading == "Game over"
    assert app.scores.table("regular") == []
    assert "Best" not in (app.panel().note or "")


def test_the_corner_button_skips_too(tmp_path):
    app = scoring_app(tmp_path)
    finish(app, 9)
    app.handle(press(pygame.Rect(c.MENU_BUTTON).center))
    assert app.page.value == "game" and app.scores.table("regular") == []


def test_a_score_that_does_not_make_a_full_table_asks_nothing(tmp_path):
    app = scoring_app(tmp_path)
    for score in (50, 40, 30, 20, 10):
        app.scores.add("regular", score, "AAA", TODAY)
    finish(app, 10)  # ties the lowest: not in
    assert app.page.value == "game"
    assert "Best: 50" in app.panel().note
    finish(app, 11)  # beats it
    assert app.page.value == "initials"


def test_winning_is_scored_too(tmp_path):
    app = scoring_app(tmp_path)
    finish(app, 107, Status.WON)
    assert app.page.value == "initials"
    app.handle(key(pygame.K_RETURN))
    assert app.panel().heading == "You won!" and "New best" in app.panel().note


def test_each_difficulty_and_speed_up_has_its_own_table(tmp_path):
    app = scoring_app(tmp_path)
    app.settings.difficulty = Difficulty.HARD
    finish(app, 5)
    app.handle(key(pygame.K_RETURN))
    app.settings.speed_up = True
    app.handle(key(pygame.K_RETURN))  # Play again
    app.game.score = 8
    app.game.status = Status.LOST
    app.update(0)
    app.handle(key(pygame.K_RETURN))
    assert [e.score for e in app.scores.table("hard")] == [5]
    assert [e.score for e in app.scores.table("hard+")] == [8]
    assert app.scores.table("regular") == []


def test_a_game_is_scored_where_it_was_started_even_if_the_settings_change_after(tmp_path):
    app = scoring_app(tmp_path)
    app.handle(key(pygame.K_RETURN))  # started as Regular
    app.game.pause()
    app.settings.difficulty = Difficulty.EXPERT  # from the pause menu
    app.game.resume()
    app.game.score = 3
    app.game.status = Status.LOST
    app.update(0)
    app.handle(key(pygame.K_RETURN))
    assert app.scores.best("regular") == 3 and app.scores.best("expert") == 0


def test_keys_are_not_taken_for_an_answer_while_the_snake_is_still_dying(tmp_path):
    app = scoring_app(tmp_path)
    finish(app, 5)
    app.renderer._death_ms = 0.0  # the animation has just begun: the panel is not shown yet
    assert not app.renderer.panel_ready(app.game)
    app.handle(key(pygame.K_RETURN))
    app.handle(key(pygame.K_UP))
    assert app.page.value == "initials" and app.scores.table("regular") == []
    app.renderer._death_ms = float(c.PANEL_DELAY_MS)
    app.handle(key(pygame.K_RETURN))
    assert app.scores.best("regular") == 5


def test_the_scores_page_opens_from_the_title_and_goes_back_to_it(tmp_path):
    app = scoring_app(tmp_path)
    app.scores.add("regular", 12, "ABC", TODAY)
    go_to_row(app, SCORES_ROW)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "scores"
    panel = app.panel()
    assert panel.heading == "Best scores"
    assert panel.rows[2].label.startswith("1.  ABC   12")
    assert panel.rows[3].label == "2.  ---"
    app.handle(key(pygame.K_ESCAPE))
    assert app.page.value == "game" and app.panel().selected == SCORES_ROW


def test_the_scores_page_shows_each_table_with_its_arrows(tmp_path):
    app = scoring_app(tmp_path)
    app.scores.add("regular", 12, "ABC", TODAY)
    app.scores.add("hard", 30, "XYZ", TODAY)
    app.scores.add("hard+", 40, "QRS", TODAY)
    go_to_row(app, SCORES_ROW)
    app.handle(key(pygame.K_RETURN))
    assert app.panel().rows[0].value == "Regular"  # starts on the difficulty in use
    app.handle(key(pygame.K_RIGHT))
    assert app.panel().rows[0].value == "Hard" and "30" in app.panel().rows[2].label
    go_to_row(app, 1)
    app.handle(key(pygame.K_RIGHT))
    assert app.panel().rows[1].value == "On" and "40" in app.panel().rows[2].label
    app.handle(key(pygame.K_LEFT))
    assert "30" in app.panel().rows[2].label
    assert app.settings.difficulty is Difficulty.REGULAR  # looking is not choosing


def test_the_scores_page_works_by_tapping_too(tmp_path):
    app = scoring_app(tmp_path)
    app.scores.add("easy", 21, "ABC", TODAY)
    app.handle(press(row_centre(app, SCORES_ROW)))
    assert app.page.value == "scores"
    app.handle(press(arrow_centre(app, 0, -1)))  # Regular -> Easy
    assert "21" in app.panel().rows[2].label
    app.handle(press(row_centre(app, 2)))  # a score is not a button
    assert app.page.value == "scores"
    app.handle(press(row_centre(app, len(menu.SCORES_ROWS) - 1)))  # Back
    assert app.page.value == "game"


def test_scores_opened_from_the_game_over_panel_show_the_board_just_played(tmp_path):
    app = scoring_app(tmp_path)
    app.settings.difficulty = Difficulty.HARD
    finish(app, 6)
    app.handle(key(pygame.K_RETURN))  # save
    app.settings.difficulty = Difficulty.EASY  # changed since
    go_to_row(app, SCORES_ROW)
    app.handle(key(pygame.K_RETURN))
    assert app.panel().rows[0].value == "Hard" and "6" in app.panel().rows[2].label


def test_a_scores_store_that_cannot_be_written_to_does_not_stop_the_game(tmp_path):
    app = App(scores_store=FileStore(tmp_path / "missing" / "scores.json"), today=lambda: TODAY)
    finish(app, 5)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "game" and app.scores.best("regular") == 5  # kept for this session


def test_the_title_shows_no_scores_until_there_are_some_and_no_store_keeps_none(app):
    assert app.scores.tables == {}
    finish(app, 3)
    app.handle(key(pygame.K_RETURN))
    assert app.scores.best("regular") == 3
    assert App().scores.tables == {}  # a new app with no store starts empty


# --- fullscreen -------------------------------------------------------------------------------


class FullscreenPage:
    def __init__(self, enabled=True):
        self.document = types.SimpleNamespace(fullscreenEnabled=enabled, fullscreenElement=None)
        self.asked = 0

    def toggle_fullscreen(self):
        self.asked += 1
        self.document.fullscreenElement = None if self.document.fullscreenElement else object()

    def swipe_anywhere(self, on):
        pass


FULLSCREEN_ROW = menu.MORE_ROWS.index("fullscreen")


def open_more(app):
    open_page(app, MORE_PAGE_ROW)
    assert app.page.value == "more"


def more_row(app, index):
    panel = app.panel()
    assert panel is not None
    return panel.rows[index]


def test_f_asks_the_page_for_fullscreen_and_again_to_leave():
    page = FullscreenPage()
    app = App(window=page)
    app.handle(key(pygame.K_f))
    assert page.asked == 1 and app._fullscreen_state() is True
    app.handle(key(pygame.K_f))
    assert page.asked == 2 and app._fullscreen_state() is False


def test_f_does_nothing_on_the_desktop():
    app = App()
    app.handle(key(pygame.K_f))  # no page to ask, no error
    assert app._fullscreen_state() is None


def test_the_more_page_has_a_fullscreen_row_that_follows_the_page():
    page = FullscreenPage()
    app = App(window=page)
    open_more(app)
    go_to_row(app, FULLSCREEN_ROW)
    row = more_row(app, FULLSCREEN_ROW)
    assert row.id == "fullscreen" and row.value == "Off"
    app.handle(key(pygame.K_RETURN))
    assert page.asked == 1
    assert more_row(app, FULLSCREEN_ROW).value == "On"


def test_the_fullscreen_row_says_it_is_not_available_where_it_is_not():
    for window in (None, FullscreenPage(enabled=False)):
        app = App(window=window)
        open_more(app)
        go_to_row(app, FULLSCREEN_ROW)
        row = more_row(app, FULLSCREEN_ROW)
        assert row.value == "Not here" and not (row.can_decrease or row.can_increase)
        app.handle(key(pygame.K_RETURN))  # nothing happens, and nothing breaks


# --- clearing the scores ------------------------------------------------------------------------

EXTRAS_ROW = menu.MORE_ROWS.index(menu.OPEN_EXTRAS)
CLEAR_ROW = menu.EXTRAS_ROWS.index(menu.CLEAR_SCORES)


def open_extras(app):
    """From the title: Settings, More options, Extras, with the highlight on Clear all scores."""
    open_page(app, MORE_PAGE_ROW)
    go_to_row(app, EXTRAS_ROW)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "extras"
    go_to_row(app, CLEAR_ROW)


def app_with_a_score(tmp_path):
    app = scoring_app(tmp_path)
    finish(app, 4)
    app.handle(key(pygame.K_RETURN))  # save the initials
    assert app.scores.best("regular") == 4
    app.game.reset()
    return app


def test_clearing_the_scores_asks_twice_and_then_empties_them_for_good(tmp_path):
    app = app_with_a_score(tmp_path)
    open_extras(app)
    assert more_row(app, CLEAR_ROW).label == "Clear all scores"
    app.handle(key(pygame.K_RETURN))
    assert more_row(app, CLEAR_ROW).label == "Sure? Enter again"
    assert app.scores.best("regular") == 4  # only asked so far
    app.handle(key(pygame.K_RETURN))
    assert app.scores.tables == {}
    assert more_row(app, CLEAR_ROW).value == "None saved"
    again = scoring_app(tmp_path)  # the file was written too
    assert again.scores.tables == {}


def test_the_clear_question_is_forgotten_when_the_highlight_or_the_page_moves(tmp_path):
    app = app_with_a_score(tmp_path)
    open_extras(app)
    app.handle(key(pygame.K_RETURN))
    app.handle(key(pygame.K_DOWN))
    app.handle(key(pygame.K_UP))
    assert more_row(app, CLEAR_ROW).label == "Clear all scores"
    app.handle(key(pygame.K_RETURN))
    app.handle(key(pygame.K_ESCAPE))  # back to More
    go_to_row(app, EXTRAS_ROW)
    app.handle(key(pygame.K_RETURN))
    assert more_row(app, CLEAR_ROW).label == "Clear all scores"
    assert app.scores.best("regular") == 4


def test_an_arrow_key_does_not_clear_the_scores(tmp_path):
    app = app_with_a_score(tmp_path)
    open_extras(app)
    for arrow in (pygame.K_RIGHT, pygame.K_LEFT, pygame.K_RIGHT):
        app.handle(key(arrow))
    assert more_row(app, CLEAR_ROW).label == "Clear all scores"
    assert app.scores.best("regular") == 4


def test_with_no_scores_there_is_nothing_to_clear(app):
    open_extras(app)
    assert more_row(app, CLEAR_ROW).value == "None saved"
    app.handle(key(pygame.K_RETURN))
    assert more_row(app, CLEAR_ROW).value == "None saved"  # no question to answer


# --- keys of your own ---------------------------------------------------------------------------

KEYBOARD_ROW = menu.MORE_ROWS.index(menu.OPEN_KEYS)


def open_keys(app):
    open_page(app, MORE_PAGE_ROW)
    go_to_row(app, KEYBOARD_ROW)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "keys"


def bind(app, direction, k):
    """On the Keyboard page: pick the direction's row and press k for it."""
    go_to_row(app, menu.KEYS_ROWS.index(menu.KEY_PREFIX + direction))
    app.handle(key(pygame.K_RETURN))
    app.handle(key(k))


def key_value(app, direction):
    return more_row(app, menu.KEYS_ROWS.index(menu.KEY_PREFIX + direction)).value


def test_a_key_chosen_for_a_direction_steers_and_is_shown(app):
    open_keys(app)
    assert key_value(app, "up") == "None"
    bind(app, "up", pygame.K_i)
    assert key_value(app, "up") == "I" and app.settings.key_bindings == {"up": "i"}


def test_a_key_of_your_own_steers_the_snake_beside_the_arrows(started):
    started.settings.key_bindings = {"up": "i"}
    started._apply_settings()
    started.handle(key(pygame.K_i))
    started.update(started.interval_ms)
    assert started.game.direction is Direction.UP
    started.handle(key(pygame.K_RIGHT))  # the arrows still work
    started.update(started.interval_ms)
    assert started.game.direction is Direction.RIGHT


def test_a_key_of_your_own_moves_the_highlight_in_the_menus(app):
    app.settings.key_bindings = {"down": "k", "up": "i"}
    app._apply_settings()
    app.handle(key(pygame.K_k))
    assert app.selected == 1
    app.handle(key(pygame.K_i))
    assert app.selected == 0


def test_a_key_the_game_uses_is_refused_and_the_page_keeps_listening(app):
    open_keys(app)
    bind(app, "up", pygame.K_p)  # pause
    assert app.settings.key_bindings == {}
    panel = app.panel()
    assert panel is not None and "game" in (panel.note or "")
    assert key_value(app, "up") == "Press"
    app.handle(key(pygame.K_i))  # so another will do
    assert app.settings.key_bindings == {"up": "i"}


def test_a_key_already_given_to_another_direction_is_refused(app):
    open_keys(app)
    bind(app, "up", pygame.K_i)
    bind(app, "down", pygame.K_i)
    assert app.settings.key_bindings == {"up": "i"}
    panel = app.panel()
    assert panel is not None and "already Up" in (panel.note or "")


def test_escape_cancels_listening_and_delete_clears_a_key(app):
    open_keys(app)
    bind(app, "left", pygame.K_ESCAPE)
    assert app.page.value == "keys" and app.settings.key_bindings == {}  # Esc only cancelled
    assert key_value(app, "left") == "None"
    bind(app, "left", pygame.K_j)
    bind(app, "left", pygame.K_DELETE)
    assert app.settings.key_bindings == {} and app._own_keys == {}


def test_leaving_the_row_or_the_window_stops_it_listening(app):
    open_keys(app)
    go_to_row(app, 0)
    app.handle(key(pygame.K_RETURN))
    assert key_value(app, "up") == "Press"
    app.handle(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    assert key_value(app, "up") == "None"
    app.handle(key(pygame.K_RETURN))
    app.mouse = None
    app.selected = 2  # the pointer moved to another row
    assert key_value(app, "left") == "None" and app._waiting_key is None


def test_keys_of_your_own_are_remembered(tmp_path):
    first = App(store=FileStore(tmp_path / "settings.json"))
    open_keys(first)
    bind(first, "right", pygame.K_l)
    again = App(store=FileStore(tmp_path / "settings.json"))
    assert again.settings.key_bindings == {"right": "l"}
    again.handle(key(pygame.K_RETURN))
    again.update(0)
    assert again._direction_of(pygame.K_l) is Direction.RIGHT


# --- variants -----------------------------------------------------------------------------------

VARIANTS_ROW = menu.EXTRAS_ROWS.index(menu.OPEN_VARIANTS)


def open_variants(app):
    open_page(app, MORE_PAGE_ROW)
    go_to_row(app, EXTRAS_ROW)
    app.handle(key(pygame.K_RETURN))
    go_to_row(app, VARIANTS_ROW)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "variants"


def test_the_variants_page_changes_the_settings_and_they_are_off_to_begin_with(app):
    open_variants(app)
    assert [r.value for r in app.panel().rows[:3]] == ["Solid", "Off", "Off"]
    app.handle(key(pygame.K_RIGHT))
    app.handle(key(pygame.K_DOWN))
    app.handle(key(pygame.K_RIGHT))
    app.handle(key(pygame.K_DOWN))
    app.handle(key(pygame.K_RIGHT))
    assert (app.settings.walls, app.settings.obstacles, app.settings.bonus_food) == (
        "wrap",
        "few",
        True,
    )


def test_a_variant_takes_effect_when_a_game_starts_not_before(app):
    app.settings.walls, app.settings.obstacles, app.settings.bonus_food = "wrap", "many", True
    assert not app.game.wrap and app.game.obstacles == frozenset()
    app.handle(key(pygame.K_RETURN))  # Play
    assert app.game.wrap and app.game.bonus_on and len(app.game.obstacles) > 0


def test_the_ordinary_game_has_none_of_them(started):
    assert not started.game.wrap and not started.game.bonus_on and not started.game.obstacles


def test_a_game_with_a_variant_is_not_scored(tmp_path):
    app = scoring_app(tmp_path)
    app.settings.walls = "wrap"
    finish(app, 9)
    assert app.page.value == "game"  # no initials asked for
    assert app.scores.tables == {}


def test_changing_a_variant_in_the_pause_menu_waits_for_the_next_game(started):
    started.game.pause()
    started.settings.walls = "wrap"
    assert not started.game.wrap


# --- experiments --------------------------------------------------------------------------------

EXPERIMENTS_ROW = menu.EXTRAS_ROWS.index(menu.OPEN_EXPERIMENTS)


def open_experiments(app):
    open_page(app, MORE_PAGE_ROW)
    go_to_row(app, EXTRAS_ROW)
    app.handle(key(pygame.K_RETURN))
    go_to_row(app, EXPERIMENTS_ROW)
    app.handle(key(pygame.K_RETURN))
    assert app.page.value == "experiments"


def slow_frames(app, draw_ms, seconds):
    for _ in range(int(seconds * 1000 / 16)):
        app.note_frame(16.0, draw_ms)


def test_the_experiments_are_off_to_begin_with_and_the_page_changes_them(app):
    open_experiments(app)
    assert [r.value for r in app.panel().rows[:3]] == ["Off", "Off", "Flat"]
    app.handle(key(pygame.K_RIGHT))
    app.handle(key(pygame.K_DOWN))
    app.handle(key(pygame.K_RIGHT))
    app.handle(key(pygame.K_DOWN))
    app.handle(key(pygame.K_RIGHT))
    assert app.settings.auto_quality and app.settings.fast_scaling
    assert app.settings.camera == "tilted"
    assert app.renderer.camera == "tilted" and app.renderer.tiled_scaling


def test_auto_quality_does_nothing_unless_asked_for(app):
    slow_frames(app, 40.0, 10)
    assert app.renderer.graphics == app.settings.graphics


def test_auto_quality_steps_the_drawing_down_when_it_is_slow_and_never_touches_the_setting(app):
    app.settings.auto_quality = True
    app._apply_settings()
    before = app.settings.graphics.to_dict()
    slow_frames(app, 30.0, 6)
    assert app.renderer.graphics.preset == "low"
    assert app.settings.graphics.to_dict() == before  # what is saved is the player's choice
    assert "auto low" in (app.view().stats or "") or not app.settings.show_fps


def test_auto_quality_never_draws_richer_than_the_player_chose(app):
    app.settings.auto_quality = True
    app.settings.graphics.use_preset("low")
    app._apply_settings()
    slow_frames(app, 30.0, 6)
    assert app.renderer.graphics.preset == "low"


def test_turning_auto_quality_off_or_changing_the_graphics_starts_again_at_the_top(app):
    app.settings.auto_quality = True
    app._apply_settings()
    slow_frames(app, 30.0, 3)
    assert app.renderer.graphics != app.settings.graphics
    app.settings.auto_quality = False
    app._apply_settings()
    assert app.renderer.graphics == app.settings.graphics
