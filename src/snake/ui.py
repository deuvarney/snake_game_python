"""Fonts and menu panels: the text and dialogs of the game."""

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
    """A row of key caps, each group followed by what it does."""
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


def draw_panel(
    target: pygame.Surface, fonts: Fonts, panel: Panel, board: pygame.Rect
) -> pygame.Rect:
    """Draw a menu panel over the board and return where it went."""
    tone = c.HEADING_TONES.get(panel.tone, c.HEADING_TONES["normal"])
    heading = fonts.text("display", c.HEADING_SIZE, panel.heading, tone, c.OUTLINE, 3)
    note = fonts.text("body", c.SMALL_SIZE, panel.note, c.MUTED) if panel.note else None
    hints = _hints_surface(fonts, panel.hints) if panel.hints else None

    inner = max(
        c.PANEL_MIN_WIDTH - 2 * c.PANEL_PAD_X,
        heading.get_width(),
        note.get_width() if note else 0,
        hints.get_width() if hints else 0,
    )
    width = inner + 2 * c.PANEL_PAD_X
    rows = [
        _draw_row(fonts, row, i == panel.selected, c.PANEL_MIN_WIDTH - 2 * c.PANEL_PAD_X)
        for i, row in enumerate(panel.rows)
    ]
    rows_height = sum(r.get_height() for r in rows) + c.ROW_GAP * (len(rows) - 1)
    height = c.PANEL_PAD_Y * 2 + heading.get_height() + c.SECTION_GAP + rows_height
    if note:
        height += c.SECTION_GAP + note.get_height()
    if hints:
        height += c.SECTION_GAP + hints.get_height()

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

    rect = surface.get_rect(centerx=board.centerx)
    rect.top = board.top + c.PANEL_TOP if panel.anchor == "top" else board.centery - height // 2
    target.blit(surface, rect)
    return rect
