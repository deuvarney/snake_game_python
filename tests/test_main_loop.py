"""The app: input handling, the fixed-timestep clock, and the main loop with scripted events."""

import pygame
import pytest

from snake import constants as c
from snake.app import App
from snake.game import Status

INTERVAL = c.MOVE_INTERVAL_MS


class FakeClock:
    """Reports a fixed frame time and never sleeps."""

    def __init__(self, ms):
        self.ms = ms

    def tick(self, fps=0):
        return self.ms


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
        app.run()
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
    app.run()
    assert app.game.running


# --- pause, mute, focus ----------------------------------------------------------------------


def test_p_and_escape_pause_and_resume(started):
    for k in (pygame.K_p, pygame.K_ESCAPE):
        started.handle(key(k))
        assert started.game.paused
        started.handle(key(k))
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
    started.update(INTERVAL // 2)
    assert started.game.head == (7, 4)  # and carries on from there


def test_enter_does_not_restart_a_paused_game(started):
    started.update(INTERVAL)
    started.handle(key(pygame.K_p))
    started.handle(key(pygame.K_RETURN))
    assert started.game.paused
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
    app.handle(key(pygame.K_m))
    assert not app.audio.muted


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
