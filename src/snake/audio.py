"""Playing the sound effects from synth.py. Works without a sound device: it just stays quiet."""

import random

import pygame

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
        self._volumes: dict[str, float] = {}  # each sound's own level, before the master volume
        self._master = 1.0
        if not enabled:
            return
        try:
            self._start_mixer()
            for name, (samples, volume) in synth.make_sounds(rng).items():
                sound = pygame.mixer.Sound(buffer=synth.to_bytes(samples))
                sound.set_volume(volume)
                self.sounds[name] = sound
                self._volumes[name] = volume
        except pygame.error:
            self.sounds = {}  # no audio device, say: play without sound
            self._volumes = {}

    @staticmethod
    def _start_mixer() -> None:
        """Make sure the mixer matches the format the sounds were made in."""
        wanted = (synth.RATE, -16, 1)
        current = pygame.mixer.get_init()
        if current is None or (current[0], current[1], current[2]) != wanted:
            pygame.mixer.quit()
            pygame.mixer.init(frequency=synth.RATE, size=-16, channels=1)

    @property
    def available(self) -> bool:
        return bool(self.sounds)

    def play(self, name: str) -> None:
        if self.muted or name not in self.sounds:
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
        self._master = settings.volume / 100
        for name, sound in self.sounds.items():
            sound.set_volume(self._volumes[name] * self._master)
        if self.muted:
            pygame.mixer.stop()
