"""Extra direction keys, from the settings page to the next move."""

import pygame
import pytest

from snake.app import App
from snake.game import Direction
from snake.settings import Settings
from snake.storage import FileStore, MemoryStore


def press(app, *keys):
    for key in keys:
        app.handle(pygame.event.Event(pygame.KEYDOWN, key=key))


def open_keys(app):
    press(app, pygame.K_DOWN, pygame.K_RETURN)
    for label in ("Touch & keyboard", "Keyboard controls"):
        rows = [row.label for row in app.panel().rows]
        assert label in rows
        press(app, *[pygame.K_DOWN] * rows.index(label), pygame.K_RETURN)


def test_a_key_set_with_the_keyboard_steers_after_a_restart(tmp_path):
    store = FileStore(tmp_path / "settings.json")
    store.write('{"sound":false,"volume":30,"touch":"buttons"}')
    app = App(sound=False, store=store)
    open_keys(app)
    press(app, pygame.K_RETURN, pygame.K_i)
    assert app.panel().rows[0].value == "I"

    app = App(sound=False, store=store)
    assert not app.settings.sound and app.settings.volume == 30 and app.settings.touch == "buttons"
    press(app, pygame.K_RETURN, pygame.K_i)
    app.update(app.interval_ms)
    assert app.game.direction is Direction.UP
    for key, direction in (
        (pygame.K_LEFT, Direction.LEFT),
        (pygame.K_w, Direction.UP),
        (pygame.K_d, Direction.RIGHT),
        (pygame.K_UP, Direction.UP),
    ):
        press(app, key)
        app.update(app.interval_ms)
        assert app.game.direction is direction


def test_saved_keys_work_in_menus_and_do_not_override_shortcuts():
    app = App(sound=False, store=MemoryStore('{"keys":{"down":"j","right":"l","up":"p"}}'))
    press(app, pygame.K_j)
    assert app.selected == 1
    press(app, pygame.K_RETURN, pygame.K_l)
    assert app.settings.difficulty.key == "hard"
    press(app, pygame.K_ESCAPE, pygame.K_UP, pygame.K_RETURN, pygame.K_p)
    assert app.game.paused


def test_capture_rejects_duplicates_shortcuts_and_chords_without_side_effects():
    store = MemoryStore()
    app = App(sound=False, store=store)
    open_keys(app)
    press(app, pygame.K_SPACE, pygame.K_i, pygame.K_DOWN, pygame.K_RETURN, pygame.K_i)
    assert "in use" in app.panel().note
    saved = store.read()
    for key in (
        pygame.K_m,
        pygame.K_F3,
        pygame.K_p,
        pygame.K_UP,
        pygame.K_d,
        pygame.K_RETURN,
        pygame.K_KP_ENTER,
        pygame.K_SPACE,
        pygame.K_TAB,
        pygame.K_DELETE,
        pygame.K_UNKNOWN,
        pygame.K_LSHIFT,
    ):
        press(app, key)
        assert "unavailable" in app.panel().note
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_j, mod=pygame.KMOD_CTRL))
    assert app.selected == 1 and store.read() == saved
    assert app.settings.sound and not app.settings.show_fps
    press(app, pygame.K_KP2)
    assert app.panel().rows[1].value == "Pad 2"
    assert App(sound=False, store=store).settings.keys == {"up": "i", "down": "KP2"}


def test_replacing_and_resetting_keys_keeps_the_other_settings():
    store = MemoryStore('{"keys":{"up":"i"},"volume":20}')
    app = App(sound=False, store=store)
    open_keys(app)
    press(app, pygame.K_KP_ENTER, pygame.K_HOME, pygame.K_DOWN, pygame.K_i)
    assert app.selected == 1  # the old key no longer moves up
    press(app, pygame.K_HOME)
    assert app.selected == 0
    press(app, pygame.K_DELETE)
    assert App(sound=False, store=store).settings == Settings(volume=20)
    press(app, pygame.K_ESCAPE)
    assert app.panel().rows[app.selected].label == "Keyboard controls"


def test_cancel_and_focus_loss_leave_the_old_key_and_selection_alone():
    store = MemoryStore('{"keys":{"up":"i"}}')
    app = App(sound=False, store=store)
    open_keys(app)
    for cancel in (
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE),
        pygame.event.Event(pygame.WINDOWFOCUSLOST),
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(0, 0)),
    ):
        press(app, pygame.K_RETURN)
        app.handle(cancel)
        press(app, pygame.K_j)
        assert app.panel().rows[0].value == "I" and app.selected == 0
    assert store.read() == '{"keys":{"up":"i"}}'


def test_choice_arrows_skip_claimed_keys_and_allow_clearing_one():
    settings = Settings(keys={"up": "b"})
    settings.adjust("down", +1)
    assert settings.keys == {"up": "b", "down": "c"}
    settings.adjust("down", -1)
    assert settings.keys == {"up": "b"}


@pytest.mark.parametrize("bad", [None, 7, True, [], {}, "F3", "w", "UP", "other", ""])
def test_bad_keys_and_duplicates_do_not_discard_good_preferences(bad):
    assert Settings.from_dict({"keys": bad}).keys == {}
    keys = {"down": "8", "up": "8", "left": bad, "right": "PAGEDOWN", "pause": "j"}
    loaded = Settings.from_dict({"keys": keys, "turn_sound": False})
    assert loaded == Settings(keys={"up": "8", "right": "PAGEDOWN"}, turn_sound=False)


@pytest.mark.parametrize("shape", ["wide", "tall"])
def test_capturing_keeps_the_same_target_and_panel_size(shape):
    from snake.ui import panel_layout

    app = App(sound=False, store=MemoryStore('{"board_shape":"' + shape + '"}'))
    open_keys(app)

    def layout():
        return panel_layout(app.renderer.fonts, app.panel(), app.renderer.board_rect)

    initial = layout()
    assert app.renderer.board_rect.contains(initial.rect)
    app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=initial.rows[2].center))
    app.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=initial.rows[1].center))
    assert layout() == initial
    press(app, pygame.K_w)
    assert layout() == initial
    press(app, pygame.K_PAGEUP)
    assert layout() == initial and app.settings.keys == {"left": "PAGEUP"}
