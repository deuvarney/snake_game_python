"""Movement keys a player can add to the arrows and WASD. Plain data and rules; no pygame.

A key is kept by its name (what `pygame.key.name` says: "i", "[4]", "left shift"), so a settings
file means the same thing to any version. Each direction has at most one extra key. The arrows
and WASD always work, and a few keys belong to the game and cannot be given away.
"""

DIRECTIONS = ("up", "down", "left", "right")
LABELS = {"up": "Up", "down": "Down", "left": "Left", "right": "Right"}

# Keys that always do something else (or are how the menus are driven), by pygame's name for them.
RESERVED = frozenset(
    {
        "up",
        "down",
        "left",
        "right",
        "w",
        "a",
        "s",
        "d",
        "return",
        "enter",  # the keypad's
        "space",
        "escape",
        "backspace",
        "delete",
        "tab",
        "p",  # pause
        "m",  # mute
        "f",  # fullscreen
        "f3",
        "f4",
    }
)
MAX_NAME = 8  # longer names do not fit on a row ("numlock" is the widest that does)


def label(name: str) -> str:
    """How a key is shown on a row: a letter in capitals, anything longer in words."""
    return name.upper() if len(name) == 1 else name.title()


def refusal(name: str, direction: str, bindings: dict[str, str]) -> str | None:
    """Why this key cannot be the extra key for this direction, or None if it can."""
    if not name or not name.isprintable():
        return "That key cannot be used"
    shown = label(name)
    if name in RESERVED:
        return f"{shown} is used by the game"
    if len(name) > MAX_NAME:
        return "That key's name is too long"
    for other, taken in bindings.items():
        if taken == name and other != direction:
            return f"{shown} is already {LABELS[other]}"
    return None


def clean(data: object) -> dict[str, str]:
    """Bindings read back from saved data: only known directions, with keys that are allowed,
    none given twice. Anything else is dropped."""
    found: dict[str, str] = {}
    if not isinstance(data, dict):
        return found
    for direction in DIRECTIONS:
        name = data.get(direction)
        if isinstance(name, str) and refusal(name, direction, found) is None:
            found[direction] = name
    return found
