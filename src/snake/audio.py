"""Playing the sound effects from synth.py. Works without a sound device: it just stays quiet."""

import random

import pygame

from snake import constants as c
from snake import synth
from snake.game import Event
from snake.settings import Settings

# What each event sounds like. Winning drowns out the eating that led to it.
EVENT_SOUNDS = {
    Event.TURNED: "turn",
    Event.ATE: "eat",
    Event.DIED: "die",
    Event.WON: "win",
}


class Audio:
    def __init__(self, enabled: bool = True, rng: random.Random | None = None):
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.muted = False
        self.turn_click = True  # the quiet click when the snake turns; a setting
        self._volumes: dict[str, float] = {}  # each sound's own level, before the master volume
        self._master = 1.0
        if not enabled:
            return
        try:
            mixer_format = self._open_mixer()
            if mixer_format is None:
                return
            rate, channels = mixer_format
            for name, (samples, volume) in synth.make_sounds(rng).items():
                sound = pygame.mixer.Sound(buffer=synth.to_format(samples, rate, channels))
                sound.set_volume(volume)
                self.sounds[name] = sound
                self._volumes[name] = volume
        except pygame.error:
            self.sounds = {}  # no audio device, say: play without sound
            self._volumes = {}

    @staticmethod
    def prepare(in_browser: bool) -> None:
        """Choose the mixer's buffer. Call before pygame.init(), which starts the mixer: the settings
        only apply to a mixer that is not running yet, and re-opening a running one stalls the browser."""
        if in_browser:
            pygame.mixer.pre_init(buffer=c.WEB_MIXER_BUFFER)

    @staticmethod
    def _open_mixer() -> tuple[int, int] | None:
        """Use the mixer as it is, starting it if need be, and say its (rate, channels).

        The sounds are converted to its format rather than the mixer being re-opened in ours:
        in a browser, closing and re-opening the audio device sometimes stops the game's loop
        for good. None if the mixer is not 16-bit, which is all the converter makes."""
        if pygame.mixer.get_init() is None:
            pygame.mixer.init()
        current = pygame.mixer.get_init()
        if current is None or current[1] != -16:
            return None
        return current[0], current[2]

    @property
    def available(self) -> bool:
        return bool(self.sounds)

    def play(self, name: str) -> None:
        if self.muted or name not in self.sounds or (name == "turn" and not self.turn_click):
            return
        self.sounds[name].play()

    def play_events(self, events: list[Event]) -> None:
        if Event.WON in events:
            events = [e for e in events if e is not Event.ATE]
        for event in events:
            self.play(EVENT_SOUNDS[event])

    def apply(self, settings: Settings) -> None:
        """Take on the player's sound settings: on or off, and how loud."""
        self.muted = not settings.sound
        self.turn_click = settings.turn_sound
        self._master = settings.volume / 100
        for name, sound in self.sounds.items():
            sound.set_volume(self._volumes[name] * self._master)
        if self.muted:
            pygame.mixer.stop()
