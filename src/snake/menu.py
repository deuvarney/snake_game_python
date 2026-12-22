"""What the menus say and how they move. Plain data and logic; no pygame.

The app decides which panel to show; the renderer draws it. A Panel is a heading, some
rows (buttons or choices), which row is selected, and the keys to show at the bottom.
"""

from dataclasses import dataclass

from snake import graphics as gfx
from snake import touch
from snake.game import Direction, Status
from snake.settings import GRAPHICS_PREFIX, Difficulty, Settings

# Row ids: what choosing a row does.
PLAY = "play"
RESUME = "resume"
OPEN_SETTINGS = "settings"
MAIN_MENU = "menu"
BACK = "back"
OPEN_GRAPHICS = "graphics"


@dataclass(frozen=True)
class Row:
    id: str
    label: str
    value: str | None = None  # for a choice: what it is set to now
    can_decrease: bool = False  # whether there is a lower choice to go to
    can_increase: bool = False


@dataclass(frozen=True)
class Panel:
    heading: str
    rows: tuple[Row, ...]
    selected: int = 0
    tone: str = "normal"  # "normal", "win" or "lose": the heading's colour
    note: str | None = None
    hints: tuple[tuple[tuple[str, ...], str], ...] = ()  # (keys, what they do)
    anchor: str = "top"  # "top" keeps clear of the snake's start; "centre" for the big one
    min_width: int = 0  # at least this wide, so a panel whose text changes keeps its size


@dataclass(frozen=True)
class View:
    """Everything the renderer needs besides the game itself."""

    panel: Panel | None = None
    difficulty: str = ""  # shown in the score bar
    muted: bool = False
    button: str | None = None  # the corner button: "menu" opens the menu, "close" closes it
    button_hot: bool = False  # the mouse is over it
    countdown: tuple[int, float] | None = None  # (the number to show, how far through it, 0 to 1)
    stats: str | None = None  # the frame-rate readout, when it is turned on
    dpad: bool = False  # draw the on-screen arrows
    dpad_pressed: Direction | None = None  # the arrow a finger is on


MOVE = (("UP", "DOWN"), "Move")
SELECT = (("Enter",), "Select")
CHANGE = (("LEFT", "RIGHT"), "Change")
GO_BACK = (("Esc",), "Back")
RESUME_HINT = (("P",), "Resume")
PAUSE_HINT = (("P",), "Pause")
SOUND_HINT = (("M",), "Sound")


TOUCH_NOTES = {"swipe": "Swipe to steer", "buttons": "Use the arrows to steer"}


def move_selection(selected: int, step: int, count: int) -> int:
    """Move the highlight up or down, coming round at the ends."""
    return (selected + step) % count


def game_panel(
    status: Status, selected: int = 0, score: int = 0, touch_mode: str = "off"
) -> Panel | None:
    """The title, pause or game-over panel for the game's status; none while playing.
    touch_mode ("swipe", "buttons" or "off") changes how the title says to steer."""
    if status is Status.PLAYING:
        return None
    if status is Status.PAUSED:
        rows = (
            Row(RESUME, "Resume"),
            Row(OPEN_SETTINGS, "Settings"),
            Row(MAIN_MENU, "Main menu"),
        )
        return Panel("Paused", rows, selected, hints=(MOVE, SELECT, RESUME_HINT))
    rows = (
        Row(PLAY, "Play again" if status in (Status.LOST, Status.WON) else "Play"),
        Row(OPEN_SETTINGS, "Settings"),
    )
    if status is Status.WON:
        return Panel(
            "You won!",
            rows,
            selected,
            tone="win",
            note=f"You filled the whole board. Final score: {score}",
            hints=(MOVE, SELECT, SOUND_HINT),
        )
    if status is Status.LOST:
        return Panel(
            "Game over",
            rows,
            selected,
            tone="lose",
            note=f"Final score: {score}",
            hints=(MOVE, SELECT, SOUND_HINT),
        )
    if touch_mode in TOUCH_NOTES:  # fingers, not keys: the key hints would not help
        return Panel("Fake Snake", rows, selected, note=TOUCH_NOTES[touch_mode])
    return Panel("Fake Snake", rows, selected, hints=(MOVE, SELECT, PAUSE_HINT, SOUND_HINT))


SETTINGS_ROWS = ("difficulty", "sound", "volume", "touch", "quality", OPEN_GRAPHICS, BACK)
GRAPHICS_ROWS = (
    *(GRAPHICS_PREFIX + option for option in gfx.OPTIONS),
    "fps",
    BACK,
)
SETTINGS_WIDTH = 520  # wide enough for the longest note, so the page never changes size


def settings_panel(settings: Settings, selected: int = 0, in_game: bool = False) -> Panel:
    """The settings page. in_game says a game is paused behind it, so a new speed has to wait."""
    options = list(Difficulty)
    index = options.index(settings.difficulty)
    preset = settings.graphics.preset
    rows = (
        Row(
            "difficulty",
            "Difficulty",
            settings.difficulty.label,
            can_decrease=index > 0,
            can_increase=index < len(options) - 1,
        ),
        Row(
            "sound",
            "Sound",
            "On" if settings.sound else "Off",
            can_decrease=settings.sound,
            can_increase=not settings.sound,
        ),
        Row(
            "volume",
            "Volume",
            f"{settings.volume}%",
            can_decrease=settings.volume > 0,
            can_increase=settings.volume < 100,
        ),
        Row(
            "touch",
            "Touch controls",
            touch.LABELS[settings.touch],
            can_decrease=settings.touch != touch.MODES[0],
            can_increase=settings.touch != touch.MODES[-1],
        ),
        Row(
            "quality",
            "Graphics",
            gfx.label(preset),
            can_decrease=preset != "low",
            can_increase=preset in ("low", "medium"),
        ),
        Row(OPEN_GRAPHICS, "Customise graphics"),
        Row(BACK, "Back"),
    )
    speed = (
        f"{settings.difficulty.label}: {settings.difficulty.moves_per_second:.1f} moves a second."
    )
    note = speed + (" Applies to the next game." if in_game else "")
    return Panel(
        "Settings",
        rows,
        selected,
        note=note,
        hints=(MOVE, CHANGE, GO_BACK),
        anchor="centre",
        min_width=SETTINGS_WIDTH,
    )


GRAPHICS_NOTE = "Lower these if the game stutters. They apply at once."


def graphics_panel(settings: Settings, selected: int = 0) -> Panel:
    """The page where each graphics option is chosen on its own, and the frame-rate readout."""
    graphics = settings.graphics
    rows = [
        Row(
            GRAPHICS_PREFIX + option,
            name,
            gfx.label(getattr(graphics, option)),
            can_decrease=graphics.can_decrease(option),
            can_increase=graphics.can_increase(option),
        )
        for option, (name, _) in gfx.OPTIONS.items()
    ]
    rows.append(
        Row(
            "fps",
            "Show frame rate",
            "On" if settings.show_fps else "Off",
            can_decrease=settings.show_fps,
            can_increase=not settings.show_fps,
        )
    )
    rows.append(Row(BACK, "Back"))
    return Panel(
        "Graphics",
        tuple(rows),
        selected,
        note=GRAPHICS_NOTE,
        hints=(MOVE, CHANGE, GO_BACK),
        anchor="centre",
        min_width=SETTINGS_WIDTH,
    )
