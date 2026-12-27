"""What the menus say and how they move. Plain data and logic; no pygame.

The app decides which panel to show; the renderer draws it. A Panel is a heading, some
rows (buttons or choices), which row is selected, and the keys to show at the bottom.
"""

from dataclasses import dataclass

from snake import graphics as gfx
from snake import shape, touch
from snake.game import Direction, Status
from snake.settings import GRAPHICS_PREFIX, Difficulty, Settings

# Row ids: what choosing a row does.
PLAY = "play"
RESUME = "resume"
OPEN_SETTINGS = "settings"
MAIN_MENU = "menu"
BACK = "back"
OPEN_GRAPHICS = "graphics"
OPEN_MORE = "open_more"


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
    anchor: str = "top"  # "top" keeps clear of the snake's start (the title); "centre" for the rest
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
    debug: tuple[str, ...] | None = None  # developer mode: the overlay's lines of text, or none
    dpad: bool = False  # draw the on-screen arrows
    dpad_pressed: Direction | None = None  # the arrow a finger is on
    joystick: bool = False  # draw the virtual joystick
    stick: tuple[float, float] | None = None  # where its knob is, from the middle, while held


MOVE = (("UP", "DOWN"), "Move")
SELECT = (("Enter",), "Select")
CHANGE = (("LEFT", "RIGHT"), "Change")
GO_BACK = (("Esc",), "Back")
RESUME_HINT = (("P",), "Resume")
PAUSE_HINT = (("P",), "Pause")
SOUND_HINT = (("M",), "Sound")


TOUCH_NOTES = {
    "swipe": "Swipe to steer",
    "buttons": "Use the arrows to steer",
    "joystick": "Use the stick to steer",
}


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
        return Panel("Paused", rows, selected, hints=(MOVE, SELECT, RESUME_HINT), anchor="centre")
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
            anchor="centre",
            note=f"You filled the whole board. Final score: {score}",
            hints=(MOVE, SELECT, SOUND_HINT),
        )
    if status is Status.LOST:
        return Panel(
            "Game over",
            rows,
            selected,
            tone="lose",
            anchor="centre",
            note=f"Final score: {score}",
            hints=(MOVE, SELECT, SOUND_HINT),
        )
    if touch_mode in TOUCH_NOTES:  # fingers, not keys: the key hints would not help
        return Panel("Fake Snake", rows, selected, note=TOUCH_NOTES[touch_mode])
    return Panel("Fake Snake", rows, selected, hints=(MOVE, SELECT, PAUSE_HINT, SOUND_HINT))


# --- the settings pages -------------------------------------------------------------------------
#
# The settings page opens sub-pages (touch controls, graphics, and performance inside graphics).
# A page is a list of row ids; a row that opens a page is in OPENS. Rows that adjust a setting
# are named as Settings.adjust names them. A page holds at most MAX_ROWS rows, or the panel
# would not fit on the board (a test checks).

SETTINGS = "settings"
MORE = "more"
TOUCH = "touch"
GRAPHICS = "graphics"
PERFORMANCE = "performance"
OPEN_TOUCH = "open_touch"
OPEN_PERFORMANCE = "open_performance"
MAX_ROWS = 8

SETTINGS_ROWS = (
    "difficulty",
    "speed_up",
    "sound",
    "volume",
    "quality",
    OPEN_GRAPHICS,
    OPEN_MORE,
    BACK,
)
MORE_ROWS = (OPEN_TOUCH, "turn_sound", "reduced_motion", "colour_blind", BACK)
TOUCH_ROWS = ("touch", "pad_side", "pad_size", "swipe_feel", BACK)
GRAPHICS_ROWS = (
    *(GRAPHICS_PREFIX + option for option in gfx.LOOKS_OPTIONS),
    "board_shape",
    OPEN_PERFORMANCE,
    BACK,
)
PERFORMANCE_ROWS = (
    "frame_rate",
    *(GRAPHICS_PREFIX + option for option in gfx.PERFORMANCE_OPTIONS),
    "fps",
    BACK,
)
PAGE_ROWS = {
    SETTINGS: SETTINGS_ROWS,
    MORE: MORE_ROWS,
    TOUCH: TOUCH_ROWS,
    GRAPHICS: GRAPHICS_ROWS,
    PERFORMANCE: PERFORMANCE_ROWS,
}
OPENS = {
    OPEN_MORE: MORE,
    OPEN_TOUCH: TOUCH,
    OPEN_GRAPHICS: GRAPHICS,
    OPEN_PERFORMANCE: PERFORMANCE,
}
PARENT = {MORE: SETTINGS, TOUCH: MORE, GRAPHICS: SETTINGS, PERFORMANCE: GRAPHICS}  # where Back goes

SETTINGS_WIDTH = 520  # wide enough for the longest note, so the pages never change size


def _switch(row_id: str, label: str, on: bool) -> Row:
    return Row(row_id, label, "On" if on else "Off", can_decrease=on, can_increase=not on)


def _choice(row_id: str, label: str, choices: tuple[str, ...], current: str, names=None) -> Row:
    """A row for a setting that is one of an ordered list of choices."""
    index = choices.index(current)
    shown = (names or {}).get(current, current.capitalize())
    return Row(row_id, label, shown, can_decrease=index > 0, can_increase=index < len(choices) - 1)


def _page(heading: str, rows: list[Row], selected: int, note: str | None) -> Panel:
    return Panel(
        heading,
        tuple(rows),
        selected,
        note=note,
        hints=(MOVE, CHANGE, GO_BACK),
        anchor="centre",
        min_width=SETTINGS_WIDTH,
    )


def settings_panel(settings: Settings, selected: int = 0, in_game: bool = False) -> Panel:
    """The settings page. in_game says a game is paused behind it, so a new speed has to wait."""
    options = list(Difficulty)
    index = options.index(settings.difficulty)
    preset = settings.graphics.preset
    rows = [
        Row(
            "difficulty",
            "Difficulty",
            settings.difficulty.label,
            can_decrease=index > 0,
            can_increase=index < len(options) - 1,
        ),
        _switch("speed_up", "Speed-up", settings.speed_up),
        _switch("sound", "Sound", settings.sound),
        Row(
            "volume",
            "Volume",
            f"{settings.volume}%",
            can_decrease=settings.volume > 0,
            can_increase=settings.volume < 100,
        ),
        Row(
            "quality",
            "Graphics",
            gfx.label(preset),
            can_decrease=preset != "low",
            can_increase=preset in ("low", "medium"),
        ),
        Row(OPEN_GRAPHICS, "Customise graphics"),
        Row(OPEN_MORE, "More options"),
        Row(BACK, "Back"),
    ]
    speed = (
        f"{settings.difficulty.label}: {settings.difficulty.moves_per_second:.1f} moves a second"
    )
    speed += " to start, then faster." if settings.speed_up else "."
    return _page(
        "Settings", rows, selected, speed + (" Applies to the next game." if in_game else "")
    )


MORE_NOTE = "Reduced motion: no shake, flash or flying bits."


def more_panel(settings: Settings, selected: int = 0) -> Panel:
    """Options that do not fit on the settings page."""
    rows = [
        Row(OPEN_TOUCH, "Touch controls"),
        _switch("turn_sound", "Turn click", settings.turn_sound),
        _switch("reduced_motion", "Reduced motion", settings.reduced_motion),
        _switch("colour_blind", "Colour-blind", settings.colour_blind),
        Row(BACK, "Back"),
    ]
    return _page("More options", rows, selected, MORE_NOTE)


TOUCH_NOTE = "Auto swipes once a touch screen is detected."


def touch_panel(settings: Settings, selected: int = 0) -> Panel:
    """Touch controls: how to steer, and where the arrows or joystick go and how big they are."""
    rows = [
        _choice("touch", "Controls", touch.MODES, settings.touch, touch.LABELS),
        _choice("pad_side", "Control side", touch.PAD_SIDES, settings.pad_side),
        _choice("pad_size", "Control size", touch.PAD_SIZES, settings.pad_size),
        _choice("swipe_feel", "Swipe sensitivity", touch.SWIPE_FEELS, settings.swipe_feel),
        Row(BACK, "Back"),
    ]
    return _page("Touch controls", rows, selected, TOUCH_NOTE)


GRAPHICS_NOTE = "Lower these if it stutters. Board shape: next game."


def _graphics_row(settings: Settings, option: str) -> Row:
    graphics = settings.graphics
    return Row(
        GRAPHICS_PREFIX + option,
        gfx.OPTIONS[option][0],
        gfx.label(getattr(graphics, option)),
        can_decrease=graphics.can_decrease(option),
        can_increase=graphics.can_increase(option),
    )


def graphics_panel(settings: Settings, selected: int = 0) -> Panel:
    """The page where each way the picture is drawn is chosen on its own."""
    rows = [_graphics_row(settings, option) for option in gfx.LOOKS_OPTIONS]
    rows.append(_choice("board_shape", "Board shape", shape.CHOICES, settings.board_shape))
    rows += [Row(OPEN_PERFORMANCE, "Performance"), Row(BACK, "Back")]
    return _page("Graphics", rows, selected, GRAPHICS_NOTE)


PERFORMANCE_NOTE = "Half draws every 2nd refresh, Third every 3rd."


def performance_panel(settings: Settings, selected: int = 0) -> Panel:
    """How often to draw, how finely to draw the body, and the frame-rate readout."""
    rows = [
        _choice(
            "frame_rate",
            "Frame rate",
            gfx.FRAME_RATES,
            settings.frame_rate,
            gfx.FRAME_RATE_LABELS,
        ),
        *(_graphics_row(settings, option) for option in gfx.PERFORMANCE_OPTIONS),
        _switch("fps", "Show frame rate", settings.show_fps),
        Row(BACK, "Back"),
    ]
    return _page("Performance", rows, selected, PERFORMANCE_NOTE)


def page_panel(page: str, settings: Settings, selected: int = 0, in_game: bool = False) -> Panel:
    """The panel for a settings page, by name."""
    if page == MORE:
        return more_panel(settings, selected)
    if page == TOUCH:
        return touch_panel(settings, selected)
    if page == GRAPHICS:
        return graphics_panel(settings, selected)
    if page == PERFORMANCE:
        return performance_panel(settings, selected)
    return settings_panel(settings, selected, in_game)
