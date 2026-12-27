"""What the menus say and how they move. Plain data and logic; no pygame.

The app decides which panel to show; the renderer draws it. A Panel is a heading, some
rows (buttons or choices), which row is selected, and the keys to show at the bottom.
"""

from dataclasses import dataclass
from typing import Literal, overload

from snake import graphics as gfx
from snake import keys, shape, touch
from snake import scores as board
from snake.game import Direction, Status
from snake.settings import (
    CAMERAS,
    GRAPHICS_PREFIX,
    OBSTACLES,
    WALLS,
    Difficulty,
    Settings,
)

# Row ids: what choosing a row does.
PLAY = "play"
RESUME = "resume"
OPEN_SETTINGS = "settings"
MAIN_MENU = "menu"
BACK = "back"
OPEN_GRAPHICS = "graphics"
OPEN_MORE = "open_more"
OPEN_SCORES = "open_scores"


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
    footer: str | None = None  # a line of small text in the frame under the board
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


# The title had its key hints in the panel, but with a third row (Scores) the panel would cover the
# snake's start cell, so they are a line in the frame below the board.
TITLE_FOOTER = "Arrows: move   Enter: select   P: pause   M: sound"

TOUCH_NOTES = {
    "swipe": "Swipe to steer",
    "buttons": "Use the arrows to steer",
    "joystick": "Use the stick to steer",
}


def move_selection(selected: int, step: int, count: int) -> int:
    """Move the highlight up or down, coming round at the ends."""
    return (selected + step) % count


def _result(score: int, best: int | None) -> str:
    """The game-over note: the score, and how it stands against the best on its board."""
    if not best:
        return f"Final score: {score}"
    if score >= best:
        return f"Final score: {score}. New best!"
    return f"Final score: {score}. Best: {best}"


@overload
def game_panel(
    status: Literal[Status.PLAYING],
    selected: int = 0,
    score: int = 0,
    touch_mode: str = "off",
    best: int | None = None,
) -> None: ...


@overload
def game_panel(
    status: Literal[Status.READY, Status.PAUSED, Status.LOST, Status.WON],
    selected: int = 0,
    score: int = 0,
    touch_mode: str = "off",
    best: int | None = None,
) -> Panel: ...


@overload
def game_panel(
    status: Status,
    selected: int = 0,
    score: int = 0,
    touch_mode: str = "off",
    best: int | None = None,
) -> Panel | None: ...


def game_panel(
    status: Status,
    selected: int = 0,
    score: int = 0,
    touch_mode: str = "off",
    best: int | None = None,
) -> Panel | None:
    """The title, pause or game-over panel for the game's status; none while playing.
    touch_mode ("swipe", "buttons" or "off") changes how the title says to steer. best is the
    best score on the board the game was played on, for the game-over note."""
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
        Row(OPEN_SCORES, "Scores"),
    )
    if status is Status.WON:
        return Panel(
            "You won!",
            rows,
            selected,
            tone="win",
            anchor="centre",
            note=f"You filled the whole board. {_result(score, best)}",
            hints=(MOVE, SELECT, SOUND_HINT),
        )
    if status is Status.LOST:
        return Panel(
            "Game over",
            rows,
            selected,
            tone="lose",
            anchor="centre",
            note=_result(score, best),
            hints=(MOVE, SELECT, SOUND_HINT),
        )
    if touch_mode in TOUCH_NOTES:  # fingers, not keys: the key hints would not help
        return Panel("Fake Snake", rows, selected, note=TOUCH_NOTES[touch_mode])
    return Panel("Fake Snake", rows, selected)


# --- the settings pages -------------------------------------------------------------------------
#
# The settings page opens sub-pages (touch controls, graphics, and performance inside graphics).
# A page is a list of row ids; a row that opens a page is in OPENS. Rows that adjust a setting
# are named as Settings.adjust names them. A page holds at most MAX_ROWS rows, or the panel
# would not fit on the board (a test checks).

SETTINGS = "settings"
MORE = "more"
SCORES = "scores"
INITIALS = "initials"
EXTRAS = "extras"
KEYS = "keys"
VARIANTS = "variants"
EXPERIMENTS = "experiments"
TOUCH = "touch"
GRAPHICS = "graphics"
PERFORMANCE = "performance"
OPEN_TOUCH = "open_touch"
OPEN_PERFORMANCE = "open_performance"
OPEN_EXTRAS = "open_extras"
OPEN_KEYS = "open_keys"
OPEN_VARIANTS = "open_variants"
OPEN_EXPERIMENTS = "open_experiments"
KEY_PREFIX = "key_"
CLEAR_SCORES = "clear_scores"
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
RANK_ROWS = tuple(f"rank_{i}" for i in range(1, board.TABLE_SIZE + 1))  # shown, and do nothing
LETTER_ROWS = tuple(f"letter_{i}" for i in range(board.INITIALS_LENGTH))
SAVE_SCORE = "save_score"
SCORES_ROWS = ("scores_difficulty", "scores_speed_up", *RANK_ROWS, BACK)
INITIALS_ROWS = (*LETTER_ROWS, SAVE_SCORE, BACK)
MORE_ROWS = (
    OPEN_TOUCH,
    OPEN_KEYS,
    "turn_sound",
    "reduced_motion",
    "colour_blind",
    "fullscreen",
    OPEN_EXTRAS,
    BACK,
)
EXTRAS_ROWS = (OPEN_VARIANTS, OPEN_EXPERIMENTS, CLEAR_SCORES, BACK)
EXPERIMENTS_ROWS = ("auto_quality", "fast_scaling", "camera", BACK)
VARIANTS_ROWS = ("walls", "obstacles", "bonus_food", BACK)
KEYS_ROWS = (*(KEY_PREFIX + d for d in keys.DIRECTIONS), BACK)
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
NOT_SETTINGS = (
    "fullscreen",
    CLEAR_SCORES,
    *KEYS_ROWS[:-1],
)  # rows that change something other than the settings
PAGE_ROWS = {
    SETTINGS: SETTINGS_ROWS,
    MORE: MORE_ROWS,
    SCORES: SCORES_ROWS,
    INITIALS: INITIALS_ROWS,
    EXTRAS: EXTRAS_ROWS,
    VARIANTS: VARIANTS_ROWS,
    EXPERIMENTS: EXPERIMENTS_ROWS,
    KEYS: KEYS_ROWS,
    TOUCH: TOUCH_ROWS,
    GRAPHICS: GRAPHICS_ROWS,
    PERFORMANCE: PERFORMANCE_ROWS,
}
OPENS = {
    OPEN_MORE: MORE,
    OPEN_TOUCH: TOUCH,
    OPEN_GRAPHICS: GRAPHICS,
    OPEN_PERFORMANCE: PERFORMANCE,
    OPEN_EXTRAS: EXTRAS,
    OPEN_KEYS: KEYS,
    OPEN_VARIANTS: VARIANTS,
    OPEN_EXPERIMENTS: EXPERIMENTS,
}
PARENT = {
    MORE: SETTINGS,
    EXTRAS: MORE,
    VARIANTS: EXTRAS,
    EXPERIMENTS: EXTRAS,
    KEYS: MORE,
    TOUCH: MORE,
    GRAPHICS: SETTINGS,
    PERFORMANCE: GRAPHICS,
}  # where Back goes

SETTINGS_WIDTH = 520  # wide enough for the longest note, so the pages never change size


_DIFFICULTIES = tuple(d.key for d in Difficulty)
_DIFFICULTY_NAMES = {d.key: d.label for d in Difficulty}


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


def more_panel(settings: Settings, selected: int = 0, fullscreen: bool | None = None) -> Panel:
    """Options that do not fit on the settings page. `fullscreen` is whether the page is
    fullscreen now, or None where it cannot be (the desktop, an iPhone)."""
    rows = [
        Row(OPEN_TOUCH, "Touch controls"),
        Row(OPEN_KEYS, "Keyboard controls"),
        _switch("turn_sound", "Turn click", settings.turn_sound),
        _switch("reduced_motion", "Reduced motion", settings.reduced_motion),
        _switch("colour_blind", "Colour-blind", settings.colour_blind),
        Row("fullscreen", "Fullscreen", "Not here")
        if fullscreen is None
        else _switch("fullscreen", "Fullscreen", fullscreen),
        Row(OPEN_EXTRAS, "Extras"),
        Row(BACK, "Back"),
    ]
    return _page("More options", rows, selected, MORE_NOTE)


KEYS_NOTE = "Enter picks a key. Esc cancels, Del clears it."
KEYS_WAIT_NOTE = "Press the key to use. Esc cancels."


def keys_panel(
    settings: Settings, selected: int = 0, waiting: str | None = None, note: str | None = None
) -> Panel:
    """One extra key for each direction, beside the arrows and WASD. `waiting` is the direction
    that is listening for a key now; `note` says why the last key was refused."""
    rows = []
    for direction in keys.DIRECTIONS:
        if direction == waiting:
            value = "Press"
        else:
            name = settings.key_bindings.get(direction)
            value = keys.label(name) if name else "None"
        rows.append(Row(KEY_PREFIX + direction, keys.LABELS[direction], value))
    rows.append(Row(BACK, "Back"))
    return _page(
        "Keyboard controls", rows, selected, note or (KEYS_WAIT_NOTE if waiting else KEYS_NOTE)
    )


VARIANTS_NOTE = "Next game. Games with a variant are not scored."
_WALL_NAMES = {"solid": "Solid", "wrap": "Wrap"}


def variants_panel(settings: Settings, selected: int = 0) -> Panel:
    """Other ways to play. They change the rules, so each is off by default."""
    rows = [
        _choice("walls", "Walls", WALLS, settings.walls, _WALL_NAMES),
        _choice("obstacles", "Obstacles", OBSTACLES, settings.obstacles),
        _switch("bonus_food", "Bonus food", settings.bonus_food),
        Row(BACK, "Back"),
    ]
    return _page("Variants", rows, selected, VARIANTS_NOTE)


EXPERIMENTS_NOTE = "Experiments: they may look odd or change."
_CAMERA_NAMES = {"flat": "Flat", "tilted": "Tilted"}


def experiments_panel(settings: Settings, selected: int = 0) -> Panel:
    """Things being tried, each off by default: quality that follows how fast drawing is,
    scaling the snake's layer in tiles, and a tilted view of the board."""
    rows = [
        _switch("auto_quality", "Auto quality", settings.auto_quality),
        _switch("fast_scaling", "Fast scaling", settings.fast_scaling),
        _choice("camera", "Camera", CAMERAS, settings.camera, _CAMERA_NAMES),
        Row(BACK, "Back"),
    ]
    return _page("Experiments", rows, selected, EXPERIMENTS_NOTE)


def extras_panel(selected: int = 0, confirm_clear: bool = False, any_scores: bool = True) -> Panel:
    """Things that are not settings: for now, forgetting the best scores (which asks twice)."""
    if not any_scores:
        clear = Row(CLEAR_SCORES, "Clear all scores", "None saved")
    elif confirm_clear:
        clear = Row(CLEAR_SCORES, "Sure? Enter again")
    else:
        clear = Row(CLEAR_SCORES, "Clear all scores")
    note = "Clearing removes every best score, on every difficulty."
    rows = [
        Row(OPEN_VARIANTS, "Variants"),
        Row(OPEN_EXPERIMENTS, "Experiments"),
        clear,
        Row(BACK, "Back"),
    ]
    return _page("Extras", rows, selected, note)


def scores_panel(
    difficulty: Difficulty, speed_up: bool, table: list[board.Entry], selected: int = 0
) -> Panel:
    """The best scores for one difficulty (and with or without Speed-up), five places."""
    rows = [
        _choice(
            "scores_difficulty", "Difficulty", _DIFFICULTIES, difficulty.key, _DIFFICULTY_NAMES
        ),
        _switch("scores_speed_up", "Speed-up", speed_up),
    ]
    for place, row_id in enumerate(RANK_ROWS):
        if place < len(table):
            entry = table[place]
            label = f"{place + 1}.  {entry.initials}   {entry.score}   {entry.date}".rstrip()
            rows.append(Row(row_id, label))  # no value: it is not a choice, so no arrows
        else:
            rows.append(Row(row_id, f"{place + 1}.  ---"))
    rows.append(Row(BACK, "Back"))
    note = "Scores are kept for each difficulty, and for Speed-up, apart."
    return _page("Best scores", rows, selected, note)


def initials_panel(letters: str, score: int, selected: int = 0) -> Panel:
    """Three letters to put against a score that made the table, set like an arcade machine's."""
    rows = [
        Row(row_id, f"Letter {i + 1}", letter, can_decrease=True, can_increase=True)
        for i, (row_id, letter) in enumerate(zip(LETTER_ROWS, letters, strict=True))
    ]
    rows += [Row(SAVE_SCORE, "Save"), Row(BACK, "Skip")]
    return Panel(
        "New high score!",
        tuple(rows),
        selected,
        tone="win",
        note=f"Score: {score}. Choose your initials.",
        hints=(MOVE, CHANGE, SELECT),
        anchor="centre",
        min_width=SETTINGS_WIDTH,
    )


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


def page_panel(
    page: str,
    settings: Settings,
    selected: int = 0,
    in_game: bool = False,
    fullscreen: bool | None = None,
    confirm_clear: bool = False,
    any_scores: bool = True,
    waiting: str | None = None,
    key_note: str | None = None,
) -> Panel:
    """The panel for a settings page, by name."""
    if page == EXPERIMENTS:
        return experiments_panel(settings, selected)
    if page == VARIANTS:
        return variants_panel(settings, selected)
    if page == KEYS:
        return keys_panel(settings, selected, waiting, key_note)
    if page == EXTRAS:
        return extras_panel(selected, confirm_clear, any_scores)
    if page == MORE:
        return more_panel(settings, selected, fullscreen)
    if page == TOUCH:
        return touch_panel(settings, selected)
    if page == GRAPHICS:
        return graphics_panel(settings, selected)
    if page == PERFORMANCE:
        return performance_panel(settings, selected)
    return settings_panel(settings, selected, in_game)
