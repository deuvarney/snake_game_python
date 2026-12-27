import pygame
import pytest

from snake import constants as c
from snake import synth
from snake.audio import Audio
from snake.game import Event
from snake.settings import Settings


@pytest.fixture
def played(monkeypatch):
    """Record which sounds Audio.play is asked for."""
    log = []
    monkeypatch.setattr(Audio, "play", lambda self, name: log.append(name))
    return log


def test_every_sound_is_loaded():
    audio = Audio()
    assert audio.available
    assert set(audio.sounds) == {"eat", "turn", "die", "win", "pause"}


@pytest.mark.parametrize(("rate", "channels"), [(22050, 1), (44100, 2), (48000, 2), (44100, 1)])
def test_the_mixer_is_used_as_it_is_and_a_sound_lasts_as_long_as_it_was_made_to(
    rate, channels, monkeypatch
):
    pygame.mixer.quit()
    pygame.mixer.init(frequency=rate, size=-16, channels=channels)
    before = pygame.mixer.get_init()

    def never(*a, **k):
        raise AssertionError("the mixer must not be closed and re-opened")

    monkeypatch.setattr(pygame.mixer, "quit", never)
    monkeypatch.setattr(pygame.mixer, "init", never)
    audio = Audio()
    assert pygame.mixer.get_init() == before
    samples, _ = synth.make_sounds()["eat"]
    assert audio.sounds["eat"].get_length() == pytest.approx(len(samples) / synth.RATE, abs=0.01)


def test_the_mixer_is_started_if_nothing_has_started_it():
    pygame.mixer.quit()
    assert pygame.mixer.get_init() is None
    assert Audio().available
    assert pygame.mixer.get_init() is not None


def test_a_mixer_that_is_not_16_bit_means_silence(monkeypatch):
    monkeypatch.setattr(pygame.mixer, "get_init", lambda: (44100, 32, 2))
    audio = Audio()
    assert not audio.available
    audio.play("eat")  # and nothing goes wrong


def test_playing_works_and_unknown_names_are_ignored():
    audio = Audio()
    audio.play("eat")
    audio.play("no such sound")


def test_muted_settings_stop_the_sounds_playing():
    plays = []

    class FakeSound:
        def play(self):
            plays.append(1)

        def set_volume(self, volume):
            pass

    audio = Audio(enabled=False)
    audio.sounds = {"eat": FakeSound()}  # ty: ignore[invalid-assignment]
    audio._volumes = {"eat": 1.0}
    audio.play("eat")
    assert plays == [1]
    audio.apply(Settings(sound=False))
    assert audio.muted
    audio.play("eat")
    assert plays == [1]
    audio.apply(Settings(sound=True))
    assert not audio.muted
    audio.play("eat")
    assert plays == [1, 1]


def test_the_volume_setting_scales_every_sound():
    audio = Audio()
    audio.apply(Settings(volume=50))
    for name, sound in audio.sounds.items():
        expected = audio._volumes[name] * 0.5
        assert sound.get_volume() == pytest.approx(expected, abs=0.01), name
    audio.apply(Settings(volume=100))
    for name, sound in audio.sounds.items():
        assert sound.get_volume() == pytest.approx(audio._volumes[name], abs=0.01), name


def test_applying_settings_to_audio_with_no_device_is_harmless(monkeypatch):
    audio = Audio(enabled=False)
    audio.apply(Settings(sound=False, volume=0))
    assert audio.muted


def test_events_map_to_their_sounds(played):
    Audio(enabled=False).play_events([Event.TURNED, Event.ATE, Event.DIED])
    assert played == ["turn", "eat", "die"]


def test_winning_drowns_out_the_eating_that_led_to_it(played):
    Audio(enabled=False).play_events([Event.ATE, Event.WON])
    assert played == ["win"]


def test_a_missing_audio_device_means_silence_not_a_crash(monkeypatch):
    def broken(*a, **k):
        raise pygame.error("no audio device")

    monkeypatch.setattr(pygame.mixer, "init", broken)
    monkeypatch.setattr(pygame.mixer, "get_init", lambda: None)
    monkeypatch.setattr(pygame.mixer, "quit", lambda: None)
    audio = Audio()
    assert not audio.available
    audio.play("eat")


def test_the_turn_click_can_be_turned_off_and_nothing_else_is_affected():
    plays = []

    class FakeSound:
        def play(self):
            plays.append(1)

        def set_volume(self, volume):
            pass

    audio = Audio()
    audio.sounds = {"turn": FakeSound(), "eat": FakeSound()}  # ty: ignore[invalid-assignment]
    audio._volumes = {"turn": 0.1, "eat": 0.1}
    audio.play("turn")
    assert len(plays) == 1
    audio.apply(Settings(turn_sound=False))
    audio.play("turn")
    assert len(plays) == 1  # silent now
    audio.play("eat")
    assert len(plays) == 2  # but the others still play
    audio.apply(Settings(turn_sound=True))
    audio.play("turn")
    assert len(plays) == 3


def test_the_browser_gets_a_bigger_mixer_buffer_than_the_desktop(monkeypatch):
    """In a browser the sound is mixed on the same thread that draws, so a long frame starves a
    small buffer and it crackles. Measured: at 512 samples (11 ms) the page's audio callbacks came
    up to 35 ms apart under load; at 2048 (43 ms) they kept up."""
    asked = []
    monkeypatch.setattr(pygame.mixer, "pre_init", lambda **kw: asked.append(kw))
    Audio.prepare(in_browser=False)
    assert asked == []  # the desktop keeps pygame's own default, which is quicker to respond
    Audio.prepare(in_browser=True)
    assert asked == [{"buffer": c.WEB_MIXER_BUFFER}]
    assert c.WEB_MIXER_BUFFER >= 2048


def test_the_app_prepares_the_mixer_before_pygame_starts_it(monkeypatch):
    order = []
    monkeypatch.setattr(Audio, "prepare", staticmethod(lambda in_browser: order.append("prepare")))
    real_init = pygame.init
    monkeypatch.setattr(pygame, "init", lambda: (order.append("init"), real_init())[1])
    from snake.app import App

    App(sound=False)
    assert order[:2] == ["prepare", "init"]
