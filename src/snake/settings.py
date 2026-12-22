"""Player settings: difficulty, sound and graphics, saved between runs. No pygame."""

import json
from dataclasses import dataclass, field
from enum import Enum

from snake import touch
from snake.graphics import OPTIONS, Graphics

VERSION = 1
VOLUME_STEP = 10
GRAPHICS_PREFIX = "gfx_"  # a single graphics option is adjusted as "gfx_" + its name


class Difficulty(Enum):
    """How fast the snake moves: the time, in milliseconds, for one move."""

    EASY = ("easy", "Easy", 350)
    REGULAR = ("regular", "Regular", 250)
    HARD = ("hard", "Hard", 180)
    EXPERT = ("expert", "Expert", 125)

    @property
    def key(self) -> str:
        return self.value[0]

    @property
    def label(self) -> str:
        return self.value[1]

    @property
    def interval_ms(self) -> int:
        return self.value[2]

    @property
    def moves_per_second(self) -> float:
        return 1000 / self.interval_ms

    @classmethod
    def from_key(cls, key: object) -> "Difficulty | None":
        return next((d for d in cls if d.key == key), None)


@dataclass
class Settings:
    difficulty: Difficulty = Difficulty.REGULAR
    sound: bool = True
    volume: int = 80  # percent, in steps of VOLUME_STEP
    graphics: Graphics = field(default_factory=Graphics)
    show_fps: bool = False  # the frame-rate readout (also on F3)
    touch: str = "auto"  # how to steer by touch: one of touch.MODES

    @property
    def master_volume(self) -> float:
        """How loud sounds play, 0 to 1; silent when sound is off."""
        return self.volume / 100 if self.sound else 0.0

    def adjust(self, name: str, step: int, wrap: bool = False) -> None:
        """Move a setting one choice up (+1) or down (-1). With wrap, going past the end comes
        round to the other; without, it stops there."""
        if name == "quality":  # the graphics preset
            self.graphics.step_preset(step, wrap)
        elif name.startswith(GRAPHICS_PREFIX) and name[len(GRAPHICS_PREFIX) :] in OPTIONS:
            self.graphics.adjust(name[len(GRAPHICS_PREFIX) :], step, wrap)
        elif name == "difficulty":
            options = list(Difficulty)
            index = options.index(self.difficulty) + step
            index = index % len(options) if wrap else min(max(index, 0), len(options) - 1)
            self.difficulty = options[index]
        elif name == "sound":
            # Off then On: stepping right turns it on, left turns it off, and wrapping flips it.
            self.sound = not self.sound if wrap else step > 0
        elif name == "touch":
            index = touch.MODES.index(self.touch) + step
            index = index % len(touch.MODES) if wrap else min(max(index, 0), len(touch.MODES) - 1)
            self.touch = touch.MODES[index]
        elif name == "fps":
            self.show_fps = not self.show_fps if wrap else step > 0
        elif name == "volume":
            levels = 100 // VOLUME_STEP + 1
            index = self.volume // VOLUME_STEP + step
            index = index % levels if wrap else min(max(index, 0), levels - 1)
            self.volume = index * VOLUME_STEP
        else:
            raise ValueError(f"no such setting: {name}")

    def to_dict(self) -> dict:
        return {
            "version": VERSION,
            "difficulty": self.difficulty.key,
            "sound": self.sound,
            "volume": self.volume,
            "graphics": self.graphics.to_dict(),
            "show_fps": self.show_fps,
            "touch": self.touch,
        }

    @classmethod
    def from_dict(cls, data: object) -> "Settings":
        """Read settings from saved data, ignoring anything missing or damaged."""
        settings = cls()
        if not isinstance(data, dict):
            return settings
        difficulty = Difficulty.from_key(data.get("difficulty"))
        if difficulty is not None:
            settings.difficulty = difficulty
        if isinstance(data.get("sound"), bool):
            settings.sound = data["sound"]
        volume = data.get("volume")
        if isinstance(volume, int) and not isinstance(volume, bool) and 0 <= volume <= 100:
            settings.volume = round(volume / VOLUME_STEP) * VOLUME_STEP
        settings.graphics = Graphics.from_dict(data.get("graphics"))
        if isinstance(data.get("show_fps"), bool):
            settings.show_fps = data["show_fps"]
        if data.get("touch") in touch.MODES:
            settings.touch = data["touch"]
        return settings


def load_settings(store) -> Settings:
    """Settings from a store, or the defaults if there is none or what it holds is damaged."""
    if store is None:
        return Settings()
    try:
        return Settings.from_dict(json.loads(store.read() or ""))
    except ValueError:
        return Settings()


def save_settings(settings: Settings, store) -> None:
    """Save to the store. A store that cannot be written to raises OSError."""
    if store is not None:
        store.write(json.dumps(settings.to_dict()))
