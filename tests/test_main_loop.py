"""End-to-end: run the app with scripted input events and a dummy display."""

import pygame
import pytest

from snake import app as app_module
from snake.app import MOVE_SNAKE_EVENT, App
from snake.game import Status


@pytest.fixture
def play(monkeypatch):
    """Run the app, feeding one batch of events per call to pygame.event.get().

    The loop calls event.get() twice per frame: the first only watches for QUIT,
    the second handles input. Batches therefore go on every other call.
    Returns the App after the window has been closed.
    """

    def run(batches):
        app = App()
        script = []
        for batch in batches:
            script += [[], batch]  # [drain loop, input loop]
        script += [[], [pygame.event.Event(pygame.QUIT)]]
        calls = iter(script)
        quit_event = pygame.event.Event(pygame.QUIT)
        monkeypatch.setattr(pygame.event, "get", lambda *a, **k: next(calls, [quit_event]))
        app.run()
        pygame.time.set_timer(app_module.MOVE_SNAKE_EVENT, 0)
        return app

    return run


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


def test_enter_starts_the_game(play):
    app = play([[key(pygame.K_RETURN)]])
    assert app.game.running


def test_arrow_keys_move_the_snake_immediately(play):
    app = play([[key(pygame.K_RETURN)], [key(pygame.K_UP)], [key(pygame.K_UP)]])
    assert app.game.head == (6, 2)


def test_arrow_keys_do_nothing_before_start(play):
    app = play([[key(pygame.K_UP)]])
    assert not app.game.running
    assert app.game.head == (6, 4)


def test_timer_event_advances_snake(play):
    app = play([[key(pygame.K_RETURN)], [pygame.event.Event(MOVE_SNAKE_EVENT)]])
    assert app.game.head == (7, 4)


def test_snake_walking_into_wall_ends_the_game(play):
    tick = pygame.event.Event(MOVE_SNAKE_EVENT)
    app = play([[key(pygame.K_RETURN)], *[[tick]] * 8])
    assert app.game.status is Status.LOST
    assert not app.game.running
