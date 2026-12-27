"""Fonts and menu panels: the text and dialogs of the game."""

from dataclasses import dataclass
from pathlib import Path

import pygame

from snake import constants as c
from snake.menu import Panel, Row

FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
FONT_FILES = {"display": "LilitaOne-Regular.ttf", "body": "VarelaRound-Regular.ttf"}
ARROW_KEYS = {"UP", "DOWN", "LEFT", "RIGHT"}
_MAX_CACHED_TEXTS = 300


def _blend(a: c.Colour, b: c.Colour, t: float) -> c.Colour:
    return (
        round(a[0] + (b[0] - a[0]) * t),
        round(a[1] + (b[1] - a[1]) * t),
        round(a[2] + (b[2] - a[2]) * t),
    )


class Fonts:
    """The game's two fonts, loaded once, with rendered text kept so it isn't redrawn every frame."""

    def __init__(self):
        self._fonts: dict[tuple[str, int], pygame.font.Font] = {}
        self._texts: dict[tuple, pygame.Surface] = {}
        self._hints: dict[tuple, pygame.Surface] = {}
        self._panels: dict[tuple, pygame.Surface] = {}  # finished panels, see draw_panel

    def font(self, kind: str, size: int) -> pygame.font.Font:
        key = (kind, size)
        if key not in self._fonts:
            self._fonts[key] = pygame.font.Font(FONT_DIR / FONT_FILES[kind], size)
        return self._fonts[key]

    def text(
        self,
        kind: str,
        size: int,
        text: str,
        colour: c.Colour,
        outline: c.Colour | None = None,
        outline_width: int = 2,
    ) -> pygame.Surface:
        """Text as a surface, with an optional outline round it."""
        key = (kind, size, text, colour, outline, outline_width)
        cached = self._texts.get(key)
        if cached is not None:
            return cached
        font = self.font(kind, size)
        face = font.render(text, True, colour)
        if outline is None:
            surface = face
        else:
            w = outline_width
            surface = pygame.Surface(
                (face.get_width() + 2 * w, face.get_height() + 2 * w), pygame.SRCALPHA
            )
            edge = font.render(text, True, outline)
            for dx in range(-w, w + 1):
                for dy in range(-w, w + 1):
                    if (dx or dy) and dx * dx + dy * dy <= w * w + 1:
                        surface.blit(edge, (w + dx, w + dy))
            surface.blit(face, (w, w))
        if len(self._texts) >= _MAX_CACHED_TEXTS:
            self._texts.clear()  # the score changes, so old numbers pile up; start again
        self._texts[key] = surface
        return surface


def _centred(surface: pygame.Surface, centre: tuple[float, float]) -> pygame.Rect:
    return surface.get_rect(center=(round(centre[0]), round(centre[1])))


def draw_text(
    target: pygame.Surface,
    fonts: Fonts,
    kind: str,
    size: int,
    text: str,
    colour: c.Colour,
    centre: tuple[float, float],
    outline: c.Colour | None = c.OUTLINE,
) -> pygame.Rect:
    surface = fonts.text(kind, size, text, colour, outline)
    rect = _centred(surface, centre)
    target.blit(surface, rect)
    return rect


# --- key caps ----------------------------------------------------------------------------------


def _keycap(fonts: Fonts, key: str) -> pygame.Surface:
    height = c.KEY_HEIGHT
    if key in ARROW_KEYS:
        width = 26
        label = None
    else:
        label = fonts.text("body", c.KEY_SIZE, key, c.KEY_TEXT)
        width = max(26, label.get_width() + 14)
    cap = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.rect(cap, c.KEY_EDGE, (0, 2, width, height - 2), border_radius=6)  # its side
    pygame.draw.rect(cap, c.KEY_FILL, (0, 0, width, height - 3), border_radius=6)  # its top
    if label is not None:
        cap.blit(label, label.get_rect(center=(width // 2, (height - 3) // 2 + 1)))
    else:
        cx, cy, r = width // 2, (height - 3) // 2 + 1, 5
        points = {
            "UP": [(cx, cy - r), (cx - r, cy + r - 1), (cx + r, cy + r - 1)],
            "DOWN": [(cx, cy + r), (cx - r, cy - r + 1), (cx + r, cy - r + 1)],
            "LEFT": [(cx - r, cy), (cx + r - 1, cy - r), (cx + r - 1, cy + r)],
            "RIGHT": [(cx + r, cy), (cx - r + 1, cy - r), (cx - r + 1, cy + r)],
        }[key]
        pygame.draw.polygon(cap, c.KEY_TEXT, points)
    return cap


def _hints_surface(fonts: Fonts, hints) -> pygame.Surface:
    """A row of key caps, each group followed by what it does. Made once per set of hints."""
    if hints not in fonts._hints:
        fonts._hints[hints] = _make_hints(fonts, hints)
    return fonts._hints[hints]


def _make_hints(fonts: Fonts, hints) -> pygame.Surface:
    parts = []  # (surface, gap before it)
    for group, (keys, action) in enumerate(hints):
        for i, key in enumerate(keys):
            parts.append((_keycap(fonts, key), 18 if group and i == 0 else 3 if i else 0))
        parts.append((fonts.text("body", c.SMALL_SIZE, action, c.MUTED), 6))
    width = sum(s.get_width() + gap for s, gap in parts)
    height = max(s.get_height() for s, _ in parts)
    row = pygame.Surface((width, height), pygame.SRCALPHA)
    x = 0
    for surface, gap in parts:
        x += gap
        row.blit(surface, (x, (height - surface.get_height()) // 2))
        x += surface.get_width()
    return row


# --- the panel -----------------------------------------------------------------------------------


def _arrow(
    surface: pygame.Surface, centre: tuple[int, int], pointing: str, colour: c.Colour
) -> None:
    x, y = centre
    if pointing == "left":
        points = [(x - 5, y), (x + 4, y - 7), (x + 4, y + 7)]
    else:
        points = [(x + 5, y), (x - 4, y - 7), (x - 4, y + 7)]
    pygame.draw.polygon(surface, colour, points)


def _draw_row(fonts: Fonts, row: Row, selected: bool, width: int) -> pygame.Surface:
    height = c.ROW_HEIGHT
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    if selected:
        pygame.draw.rect(
            surface, c.ROW_FILL_BOTTOM, (0, 0, width, height), border_radius=height // 2
        )
        pygame.draw.rect(
            surface,
            c.ROW_FILL_TOP,
            (0, 0, width, int(height * 0.58)),
            border_top_left_radius=height // 2,
            border_top_right_radius=height // 2,
        )
    label_colour = c.ROW_TEXT_SELECTED if selected else c.TEXT
    outline = None if selected else c.OUTLINE
    label = fonts.text("display", c.ROW_SIZE, row.label, label_colour, outline)
    if row.value is None:
        surface.blit(label, label.get_rect(center=(width // 2, height // 2 + 1)))
        return surface

    surface.blit(label, label.get_rect(midleft=(20, height // 2 + 1)))
    value_colour = c.ROW_VALUE_SELECTED if selected else c.ROW_VALUE
    value = fonts.text(
        "display", c.ROW_SIZE, row.value, value_colour, None if selected else c.OUTLINE
    )
    middle = width - 20 - 12 - c.VALUE_SPREAD  # the value is centred between the two arrows
    surface.blit(value, value.get_rect(center=(middle, height // 2 + 1)))
    live = c.ROW_TEXT_SELECTED if selected else c.ROW_VALUE
    for pointing, available, x in (
        ("left", row.can_decrease, middle - c.VALUE_SPREAD),
        ("right", row.can_increase, middle + c.VALUE_SPREAD),
    ):
        _arrow(surface, (x, height // 2), pointing, live if available else c.ROW_DISABLED)
    return surface


@dataclass(frozen=True)
class PanelLayout:
    """Where a panel and its rows are on screen. Drawing and the mouse both use it. A panel wider
    than the board (the tall board is narrow) is drawn smaller to fit, by `scale`, and its rows
    and arrows are placed to match."""

    rect: pygame.Rect
    rows: tuple[pygame.Rect, ...]
    # For a choice row, the clickable areas of its left and right arrows; else None.
    arrows: tuple[tuple[pygame.Rect, pygame.Rect] | None, ...]
    scale: float = 1.0


PANEL_CACHE_SIZE = 64  # finished panels kept; far more than the screens a player visits
ARROW_HIT_WIDTH = 44  # wider than the arrow itself, so a finger can hit it


def _panel_top(panel: Panel, board: pygame.Rect, height: int) -> int:
    """Where a panel's top edge goes. A "top" panel keeps clear of the snake's start cell, which is
    mid-board. On a wide board that means the top; on a tall one (a phone held upright) the top
    is the far end from the thumb, so it goes in the room below the start cell instead."""
    if panel.anchor != "top":
        return board.centery - height // 2
    if board.height <= board.width:
        return board.top + c.PANEL_TOP
    pitch = c.CELL_SIZE + c.GAP
    rows = (board.height + c.GAP) // pitch
    start_bottom = board.top + (rows // 2 + 1) * pitch - c.GAP
    middle = (start_bottom + board.bottom) // 2
    return max(middle - height // 2, start_bottom + c.PANEL_TOP)


def _measure(fonts: Fonts, panel: Panel, board: pygame.Rect):
    tone = c.HEADING_TONES.get(panel.tone, c.HEADING_TONES["normal"])
    heading = fonts.text("display", c.HEADING_SIZE, panel.heading, tone, c.OUTLINE, 3)
    note = fonts.text("body", c.SMALL_SIZE, panel.note, c.MUTED) if panel.note else None
    hints = _hints_surface(fonts, panel.hints) if panel.hints else None

    inner = max(
        c.PANEL_MIN_WIDTH - 2 * c.PANEL_PAD_X,
        panel.min_width - 2 * c.PANEL_PAD_X,
        heading.get_width(),
        note.get_width() if note else 0,
        hints.get_width() if hints else 0,
    )
    width = inner + 2 * c.PANEL_PAD_X
    row_width = inner
    rows_height = len(panel.rows) * c.ROW_HEIGHT + c.ROW_GAP * (len(panel.rows) - 1)
    height = c.PANEL_PAD_Y * 2 + heading.get_height() + c.SECTION_GAP + rows_height
    if note:
        height += c.SECTION_GAP + note.get_height()
    if hints:
        height += c.SECTION_GAP + hints.get_height()

    # The panel as it is drawn, at its natural size, and where it goes: smaller if the board is
    # narrower than it is.
    natural = pygame.Rect(0, 0, width, height)
    scale = min(1.0, board.width / width)
    rect = pygame.Rect(0, 0, round(width * scale), round(height * scale))
    rect.centerx = board.centerx
    rect.top = _panel_top(panel, board, rect.height)
    return natural, rect, scale, heading, note, hints, row_width


def _row_rects(panel: Panel, rect: pygame.Rect, heading_height: int, row_width: int):
    """Each row's rectangle, and for choice rows the areas of their arrows, in the panel's own
    pixels (`rect` is the panel at its natural size)."""
    rows, arrows = [], []
    y = rect.top + c.PANEL_PAD_Y + heading_height + c.SECTION_GAP
    for row in panel.rows:
        area = pygame.Rect(0, y, row_width, c.ROW_HEIGHT)
        area.centerx = rect.centerx
        rows.append(area)
        if row.value is None:
            arrows.append(None)
        else:
            middle = area.left + row_width - 20 - 12 - c.VALUE_SPREAD
            left = pygame.Rect(0, area.top, ARROW_HIT_WIDTH, c.ROW_HEIGHT)
            right = left.copy()
            left.centerx, right.centerx = middle - c.VALUE_SPREAD, middle + c.VALUE_SPREAD
            arrows.append((left, right))
        y += c.ROW_HEIGHT + c.ROW_GAP
    return tuple(rows), tuple(arrows)


def _placed(area: pygame.Rect, origin: tuple[int, int], rect: pygame.Rect, scale: float):
    """A rectangle in the panel's own pixels, as it is on screen."""
    return pygame.Rect(
        rect.left + round((area.left - origin[0]) * scale),
        rect.top + round((area.top - origin[1]) * scale),
        round(area.width * scale),
        round(area.height * scale),
    )


def panel_layout(fonts: Fonts, panel: Panel, board: pygame.Rect) -> PanelLayout:
    natural, rect, scale, heading, _, _, row_width = _measure(fonts, panel, board)
    rows, arrows = _row_rects(panel, natural, heading.get_height(), row_width)
    origin = natural.topleft
    rows = tuple(_placed(r, origin, rect, scale) for r in rows)
    arrows = tuple(
        None
        if a is None
        else (_placed(a[0], origin, rect, scale), _placed(a[1], origin, rect, scale))
        for a in arrows
    )
    return PanelLayout(rect, rows, arrows, scale)


def draw_panel(
    target: pygame.Surface, fonts: Fonts, panel: Panel, board: pygame.Rect
) -> pygame.Rect:
    """Draw a menu panel over the board and return where it went."""
    natural, rect, scale, heading, note, hints, row_width = _measure(fonts, panel, board)
    key = (panel, scale)  # a panel is a frozen value, so the finished picture can be kept
    surface = fonts._panels.get(key)
    if surface is None:
        surface = _make_panel(fonts, panel, natural.size, heading, note, hints, row_width)
        if scale < 1.0:
            surface = pygame.transform.smoothscale(surface, rect.size)
        if len(fonts._panels) >= PANEL_CACHE_SIZE:
            fonts._panels.clear()  # a highlight moving makes a new one each time: keep it bounded
        fonts._panels[key] = surface
    target.blit(surface, rect)
    return rect


def _make_panel(fonts, panel, size, heading, note, hints, row_width) -> pygame.Surface:
    """A panel at its natural size."""
    width, height = size
    rows = [
        _draw_row(fonts, row, i == panel.selected, row_width) for i, row in enumerate(panel.rows)
    ]

    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.rect(surface, c.PANEL_BG, surface.get_rect(), border_radius=16)
    pygame.draw.rect(surface, c.PANEL_BORDER, surface.get_rect(), width=2, border_radius=16)

    y = c.PANEL_PAD_Y
    surface.blit(heading, heading.get_rect(midtop=(width // 2, y)))
    y += heading.get_height() + c.SECTION_GAP
    for row in rows:
        surface.blit(row, row.get_rect(midtop=(width // 2, y)))
        y += row.get_height() + c.ROW_GAP
    y += c.SECTION_GAP - c.ROW_GAP
    if note:
        surface.blit(note, note.get_rect(midtop=(width // 2, y)))
        y += note.get_height() + c.SECTION_GAP
    if hints:
        surface.blit(hints, hints.get_rect(midtop=(width // 2, y)))
    return surface


# --- the menu button -----------------------------------------------------------------------------


def draw_menu_button(
    target: pygame.Surface,
    state: str,
    hot: bool,
    button: tuple[int, int, int, int] = c.MENU_BUTTON,
) -> None:
    """The button in the corner of the score bar: three bars to open the menu, a cross to close it."""
    rect = pygame.Rect(button)
    top = c.KEY_FILL if hot else c.MENU_BUTTON_FILL
    pygame.draw.rect(target, c.KEY_EDGE, rect.move(0, 3), border_radius=10)  # its side
    pygame.draw.rect(target, top, rect, border_radius=10)
    ink = c.KEY_TEXT
    cx, cy = rect.center
    if state == "close":
        for a, b in (((-6, -6), (6, 6)), ((-6, 6), (6, -6))):
            pygame.draw.line(target, ink, (cx + a[0], cy + a[1]), (cx + b[0], cy + b[1]), 3)
    else:
        for dy in (-7, 0, 7):
            pygame.draw.rect(target, ink, (cx - 9, cy + dy - 1, 18, 3), border_radius=2)
