"""The board's shape, wide or tall, and the pixel geometry that follows from it. No pygame.

The window is the board plus a frame and a score bar, so a shape fixes the window's size, where
the menu button and the readout sit, and where the snake starts. The page scales the window to
fit the screen, so a wide board on a phone held upright is a small strip with empty space above
and below; a tall board fills it. The app picks one from the shape of the page's window
(`choose`), only between games.

`constants.py` keeps the numbers for the wide shape (COLUMNS, SCREEN_SIZE, ...), which is what the
desktop window always is; a test checks that `WIDE` agrees with them.
"""

from dataclasses import dataclass
from typing import Any

from snake import constants as c

Point = tuple[int, int]


@dataclass(frozen=True)
class Shape:
    name: str
    columns: int
    rows: int
    side_margin: int = c.MARGIN  # the frame left and right of the board; the bottom keeps MARGIN

    @property
    def board_width(self) -> int:
        return self.columns * c.CELL_SIZE + (self.columns - 1) * c.GAP

    @property
    def board_height(self) -> int:
        return self.rows * c.CELL_SIZE + (self.rows - 1) * c.GAP

    @property
    def board_origin(self) -> Point:
        return (self.side_margin, c.HUD_HEIGHT)

    @property
    def screen_size(self) -> Point:
        return (
            self.board_width + 2 * self.side_margin,
            c.HUD_HEIGHT + self.board_height + c.MARGIN,
        )

    @property
    def menu_button(self) -> tuple[int, int, int, int]:
        """x, y, width, height of the corner button in the score bar."""
        width, height = c.MENU_BUTTON_SIZE
        return (
            self.screen_size[0] - self.side_margin - width,
            c.HUD_HEIGHT // 2 - 13,
            width,
            height,
        )

    @property
    def stats_y(self) -> int:
        """Where the frame-rate readout sits, in the frame below the board."""
        return self.screen_size[1] - c.MARGIN // 2 + 1

    @property
    def start(self) -> Point:
        """The snake's first cell: the middle of the board."""
        return (self.columns // 2, self.rows // 2)


WIDE = Shape("wide", c.COLUMNS, c.ROWS)
TALL = Shape("tall", c.TALL_COLUMNS, c.TALL_ROWS, c.TALL_SIDE_MARGIN)
SHAPES = {shape.name: shape for shape in (WIDE, TALL)}  # TALL is the shortest tall board
CHOICES = ("auto", *SHAPES)  # the setting: follow the page's size, or always one of the shapes


def choose(width: float, height: float, current: str = WIDE.name) -> str:
    """Which shape suits a window of this size. A window much taller than it is wide (a phone
    held upright) takes the tall board, a wide one the wide board, and in between the current
    shape stays, so a window near the line does not flip back and forth."""
    if width <= 0 or height <= 0:
        return current
    ratio = width / height
    if ratio < c.TALL_BELOW:
        return TALL.name
    if ratio > c.WIDE_ABOVE:
        return WIDE.name
    return current if current in SHAPES else WIDE.name


def tall_for(width: float, height: float) -> Shape:
    """The tall board for a window of this size: as many rows as make the board about as tall,
    for its width, as the window is. The page scales the board to the window's width (or its
    height if that is smaller), so rows that do not reach the bottom of a phone's long screen leave
    a gap, and more than it has room for would shrink every cell."""
    if width <= 0 or height <= 0:
        return TALL
    board_width = TALL.screen_size[0]
    wanted_height = board_width * height / width
    rows = int((wanted_height - c.HUD_HEIGHT - c.MARGIN + c.GAP) // (c.CELL_SIZE + c.GAP))
    rows = min(max(rows, c.TALL_ROWS), c.TALL_MAX_ROWS)
    return Shape("tall", TALL.columns, rows, TALL.side_margin)


def pick(width: float, height: float, current: Shape, choice: str = "auto") -> Shape:
    """The shape to use for a window: the one the setting names, or on Auto the one `choose`
    gives. A tall board already in use stays unless the window now wants a clearly different
    number of rows, so a little change in the window's height (a toolbar) does not rebuild it."""
    name = choose(width, height, current.name) if choice == "auto" else choice
    if name != TALL.name:
        return WIDE
    shape = tall_for(width, height)
    if current.name == TALL.name and abs(shape.rows - current.rows) < c.TALL_ROWS_SLACK:
        return current
    return shape


def window_size(window: Any) -> tuple[float, float] | None:
    """The browser page's inner size, or None if there is no page or it cannot say."""
    try:
        return float(window.innerWidth), float(window.innerHeight)
    except Exception:
        return None
