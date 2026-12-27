"""Player settings: difficulty, sound and graphics, saved between runs. No pygame."""

import json
from dataclasses import dataclass, field
from enum import Enum
from string import ascii_lowercase, digits

from snake import graphics as gfx
from snake import shape, touch
from snake.graphics import Graphics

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


# The settings that are one of a list of choices, cheapest or smallest first: name -> choices.
CHOICE_FIELDS: dict[str, tuple[str, ...]] = {
    "touch": touch.MODES,
    "pad_side": touch.PAD_SIDES,
    "pad_size": touch.PAD_SIZES,
    "swipe_feel": touch.SWIPE_FEELS,
    "frame_rate": gfx.FRAME_RATES,
    "board_shape": shape.CHOICES,
}
# Those that are on or off: the name a row adjusts it by -> the field it is kept in.
SWITCH_FIELDS = {"sound": "sound", "turn_sound": "turn_sound", "fps": "show_fps"}

# Extra keys use names, not platform key codes. Keep WASD, pause and mute for their usual jobs.
KEY_ROWS = ("up", "down", "left", "right")
BINDABLE_KEYS = (
    *(letter for letter in ascii_lowercase if letter not in "wasdpm"),
    *digits,
    *(f"KP{digit}" for digit in digits),
    "HOME",
    "END",
    "PAGEUP",
    "PAGEDOWN",
)


@dataclass
class Settings:
    difficulty: Difficulty = Difficulty.REGULAR
    sound: bool = True
    volume: int = 80  # percent, in steps of VOLUME_STEP
    graphics: Graphics = field(default_factory=Graphics)
    show_fps: bool = False  # the frame-rate readout (also on F3)
    touch: str = "auto"  # how to steer by touch: one of touch.MODES
    turn_sound: bool = True  # the little click when the snake turns
    frame_rate: str = "full"  # draw every refresh, every 2nd or every 3rd (graphics.FRAME_RATES)
    pad_side: str = "right"  # which corner the on-screen arrows are in
    pad_size: str = "medium"
    swipe_feel: str = "medium"  # how sensitive swipes are
    board_shape: str = (
        "auto"  # "auto" follows the page (tall on a phone held upright), or wide or tall
    )
    keys: dict[str, str] = field(default_factory=dict)  # direction -> extra key

    def key_choices(self, name: str) -> tuple[str, ...]:
        """An empty slot, then the keys not claimed by another direction."""
        taken = {key for row, key in self.keys.items() if row != name}
        return ("", *(key for key in BINDABLE_KEYS if key not in taken))

    @property
    def master_volume(self) -> float:
        """How loud sounds play, 0 to 1; silent when sound is off."""
        return self.volume / 100 if self.sound else 0.0

    def adjust(self, name: str, step: int, wrap: bool = False) -> None:
        """Move a setting one choice up (+1) or down (-1). With wrap, going past the end comes
        round to the other; without, it stops there."""
        if name == "quality":  # the graphics preset
            self.graphics.step_preset(step, wrap)
        elif name.startswith(GRAPHICS_PREFIX) and name[len(GRAPHICS_PREFIX) :] in gfx.OPTIONS:
            self.graphics.adjust(name[len(GRAPHICS_PREFIX) :], step, wrap)
        elif name in KEY_ROWS:
            keys = self.key_choices(name)
            index = keys.index(self.keys.get(name, "")) + step
            index = index % len(keys) if wrap else min(max(index, 0), len(keys) - 1)
            if index:
                self.keys[name] = keys[index]
            else:
                self.keys.pop(name, None)
        elif name in CHOICE_FIELDS:
            choices = CHOICE_FIELDS[name]
            index = choices.index(getattr(self, name)) + step
            index = index % len(choices) if wrap else min(max(index, 0), len(choices) - 1)
            setattr(self, name, choices[index])
        elif name in SWITCH_FIELDS:
            # Off then On: stepping right turns it on, left turns it off, and wrapping flips it.
            field_name = SWITCH_FIELDS[name]
            setattr(self, field_name, not getattr(self, field_name) if wrap else step > 0)
        elif name == "difficulty":
            options = list(Difficulty)
            index = options.index(self.difficulty) + step
            index = index % len(options) if wrap else min(max(index, 0), len(options) - 1)
            self.difficulty = options[index]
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
            "turn_sound": self.turn_sound,
            "keys": self.keys.copy(),
            **{name: getattr(self, name) for name in CHOICE_FIELDS},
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
        for field_name in ("sound", "show_fps", "turn_sound"):
            if isinstance(data.get(field_name), bool):
                setattr(settings, field_name, data[field_name])
        volume = data.get("volume")
        if isinstance(volume, int) and not isinstance(volume, bool) and 0 <= volume <= 100:
            settings.volume = round(volume / VOLUME_STEP) * VOLUME_STEP
        settings.graphics = Graphics.from_dict(data.get("graphics"))
        for name, choices in CHOICE_FIELDS.items():
            if data.get(name) in choices:
                setattr(settings, name, data[name])
        keys = data.get("keys")
        if isinstance(keys, dict):
            for name in KEY_ROWS:  # fixed order if two directions claim the same key
                key = keys.get(name)
                if key and key in settings.key_choices(name):
                    settings.keys[name] = key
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
