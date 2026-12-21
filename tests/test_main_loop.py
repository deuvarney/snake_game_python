"""End-to-end: run main() with scripted input events and a dummy display."""

import pytest


@pytest.fixture
def play(m, monkeypatch):
    """Run main() feeding one batch of events per call to pygame.event.get().

    main() calls event.get() twice per frame: the first loop only watches for
    QUIT, the second handles input. Batches therefore go on every other call.
    Returns the Game that main() created.
    """
    import pygame

    def run(batches):
        games = []
        real_game = m.Game

        class Recorder(real_game):
            def __init__(self):
                super().__init__()
                games.append(self)

        monkeypatch.setattr(m, "Game", Recorder)
        script = []
        for batch in batches:
            script += [[], batch]  # [drain loop, input loop]
        script += [[], [pygame.event.Event(pygame.QUIT)]]
        calls = iter(script)
        monkeypatch.setattr(
            pygame.event, "get", lambda *a, **k: next(calls, [pygame.event.Event(pygame.QUIT)])
        )
        m.main()
        games[0].stop_snake_position_timer()
        return games[0]

    return run


def key(pygame, k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


def test_enter_starts_the_game(m, play):
    import pygame

    game = play([[key(pygame, pygame.K_RETURN)]])
    assert game.running


def test_arrow_keys_move_the_snake_immediately(m, play):
    import pygame

    game = play(
        [
            [key(pygame, pygame.K_RETURN)],
            [key(pygame, pygame.K_UP)],
            [key(pygame, pygame.K_UP)],
        ]
    )
    assert (game.snake.x_pos, game.snake.y_pos) == (6, 2)


def test_arrow_keys_do_nothing_before_start(m, play):
    import pygame

    game = play([[key(pygame, pygame.K_UP)]])
    assert not game.running
    assert (game.snake.x_pos, game.snake.y_pos) == (6, 4)


def test_timer_event_advances_snake(m, play):
    import pygame

    game = play([[key(pygame, pygame.K_RETURN)], [pygame.event.Event(m.MOVE_SNAKE_EVENT)]])
    assert (game.snake.x_pos, game.snake.y_pos) == (7, 4)


def test_snake_walking_into_wall_ends_the_game(m, play):
    import pygame

    tick = pygame.event.Event(m.MOVE_SNAKE_EVENT)
    game = play([[key(pygame, pygame.K_RETURN)], *[[tick]] * 8])
    assert game.lost
    assert not game.running
