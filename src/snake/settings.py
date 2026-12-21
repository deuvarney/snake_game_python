"""Player settings: difficulty and sound, saved between runs. No pygame."""

import json
import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

VERSION = 1
VOLUME_STEP = 10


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


CHOICES = ("difficulty", "sound", "volume")


@dataclass
class Settings:
    difficulty: Difficulty = Difficulty.REGULAR
    sound: bool = True
    volume: int = 80  # percent, in steps of VOLUME_STEP

    @property
    def master_volume(self) -> float:
        """How loud sounds play, 0 to 1; silent when sound is off."""
        return self.volume / 100 if self.sound else 0.0

    def adjust(self, name: str, step: int, wrap: bool = False) -> None:
        """Move a setting one choice up (+1) or down (-1). With wrap, going past the end comes
        round to the other; without, it stops there."""
        if name == "difficulty":
            options = list(Difficulty)
            index = options.index(self.difficulty) + step
            index = index % len(options) if wrap else min(max(index, 0), len(options) - 1)
            self.difficulty = options[index]
        elif name == "sound":
            # Off then On: stepping right turns it on, left turns it off, and wrapping flips it.
            self.sound = not self.sound if wrap else step > 0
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
        return settings


def load_settings(path: Path | None) -> Settings:
    """Settings from the file, or the defaults if there is no file or it is damaged."""
    if path is None:
        return Settings()
    try:
        return Settings.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return Settings()


def save_settings(settings: Settings, path: Path | None) -> None:
    """Save to the file by writing a temporary one and renaming it, so a crash can't leave half a file."""
    if path is None:
        return
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(settings.to_dict()), encoding="utf-8")
    os.replace(temporary, path)
