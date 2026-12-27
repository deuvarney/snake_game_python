"""Surfaces that are drawn once and reused every frame: the board, the apple and the d-pad."""

from dataclasses import replace

import pygame

from snake import constants as c
from snake import touch
from snake.game import Direction
from snake.layout import Rect
from snake.palette import STANDARD, Palette
from snake.shape import WIDE, Shape

_SCALE = 4  # sprites are drawn this much larger, then scaled down, to smooth the edges


def _blend(a: c.Colour, b: c.Colour, t: float) -> c.Colour:
    return (
        round(a[0] + (b[0] - a[0]) * t),
        round(a[1] + (b[1] - a[1]) * t),
        round(a[2] + (b[2] - a[2]) * t),
    )


def make_board(rects: list[list[Rect]], shape: Shape = WIDE) -> pygame.Surface:
    """The frame, the raised board with its checkered tiles, and the grooves between them."""
    surface = pygame.Surface(shape.screen_size)
    surface.fill(c.FRAME)
    ox, oy = shape.board_origin
    board = pygame.Rect(ox, oy, shape.board_width, shape.board_height)

    # The board's thickness, seen from a little above, then its top.
    pygame.draw.rect(
        surface, c.FRAME_EDGE, board.move(0, c.BOARD_DEPTH + 3).inflate(6, 0), border_radius=8
    )
    pygame.draw.rect(surface, c.BOARD_SIDE, board.move(0, c.BOARD_DEPTH), border_radius=6)
    pygame.draw.rect(surface, c.GROOVE, board, border_radius=6)

    for y, row in enumerate(rects):
        for x, (left, top, w, h) in enumerate(row):
            tile = pygame.Rect(left, top, w, h)
            pygame.draw.rect(
                surface, c.TILE_A if (x + y) % 2 == 0 else c.TILE_B, tile, border_radius=5
            )
            # A light edge top and left and a dark one bottom and right make each tile look raised.
            pygame.draw.line(
                surface,
                c.TILE_LIGHT,
                tile.topleft + pygame.Vector2(5, 0),
                tile.topright - pygame.Vector2(6, 0),
            )
            pygame.draw.line(
                surface,
                c.TILE_LIGHT,
                tile.topleft + pygame.Vector2(0, 5),
                tile.bottomleft - pygame.Vector2(0, 6),
            )
            pygame.draw.line(
                surface,
                c.TILE_DARK,
                tile.bottomleft + pygame.Vector2(5, -1),
                tile.bottomright - pygame.Vector2(6, 1),
            )
            pygame.draw.line(
                surface,
                c.TILE_DARK,
                tile.topright + pygame.Vector2(-1, 5),
                tile.bottomright - pygame.Vector2(1, 6),
            )

    # A soft shadow inside the board's rim.
    rim = pygame.Surface(board.size, pygame.SRCALPHA)
    for i in range(6):
        pygame.draw.rect(
            rim,
            (0, 30, 30, 70 - i * 11),
            rim.get_rect().inflate(-2 * i, -2 * i),
            width=1,
            border_radius=6,
        )
    surface.blit(rim, board.topleft)
    return surface


def make_apple(radius: int, palette: Palette = STANDARD) -> pygame.Surface:
    """A shaded apple with a stalk and a leaf, on a transparent background. In a palette with a
    ring (the colour-blind one) a bright ring with a dark edge goes round it."""
    margin = c.APPLE_RING * 2 + 2 if palette.ring else 0  # room for the ring and its edge
    size = radius * 2 + 4 + 2 * margin
    big = pygame.Surface((size * _SCALE, size * _SCALE), pygame.SRCALPHA)
    big.fill((0, 0, 0, 0))
    centre = (size * _SCALE / 2, size * _SCALE / 2 + radius * _SCALE * 0.12)
    r = radius * _SCALE
    if palette.ring:
        edge, bright = palette.ring
        pygame.draw.circle(big, edge, centre, r + (c.APPLE_RING + 1) * _SCALE)
        pygame.draw.circle(big, bright, centre, r + c.APPLE_RING * _SCALE)
    lx, ly = c.LIGHT
    for scale, shift, colour in palette.apple:
        pos = (centre[0] + lx * r * 0.55 * shift, centre[1] + ly * r * 0.55 * shift)
        pygame.draw.circle(big, colour, pos, r * scale)
    # Stalk and leaf.
    top = (centre[0], centre[1] - r * 0.92)
    pygame.draw.line(
        big, (86, 52, 30), top, (top[0] + r * 0.08, top[1] - r * 0.34), max(2, int(r * 0.09))
    )
    leaf = [
        (top[0] + r * 0.1, top[1] - r * 0.18),
        (top[0] + r * 0.62, top[1] - r * 0.42),
        (top[0] + r * 0.4, top[1] + r * 0.02),
    ]
    pygame.draw.polygon(big, (70, 170, 70), leaf)
    pygame.draw.line(big, (40, 120, 50), leaf[0], leaf[1], max(1, int(r * 0.04)))
    return pygame.transform.smoothscale(big, (size, size))


def make_wrap_board(board: pygame.Surface, shape: Shape = WIDE) -> pygame.Surface:
    """The board with a dashed line along its edge: the walls are doors, not walls."""
    picture = board.copy()
    ox, oy = shape.board_origin
    area = pygame.Rect(ox, oy, shape.board_width, shape.board_height).inflate(-6, -6)
    dash, gap = 10, 8
    for x in range(area.left, area.right, dash + gap):
        end = min(x + dash, area.right)
        for y in (area.top, area.bottom):
            pygame.draw.line(picture, c.BONUS_RING, (x, y), (end, y), 3)
    for y in range(area.top, area.bottom, dash + gap):
        end = min(y + dash, area.bottom)
        for x in (area.left, area.right):
            pygame.draw.line(picture, c.BONUS_RING, (x, y), (x, end), 3)
    return picture


def make_bonus(radius: int, palette: Palette = STANDARD) -> pygame.Surface:
    """The timed bonus: the apple's shape in gold, never ringed (the apple is, in the colour-blind
    palette), so the two are told apart."""
    return make_apple(radius, replace(palette, apple=palette.bonus, ring=None))


def make_rock(width: int, height: int) -> pygame.Surface:
    """An obstacle: a raised stone block that fills a cell, on a transparent background."""
    big = pygame.Surface((width * _SCALE, height * _SCALE), pygame.SRCALPHA)
    big.fill((0, 0, 0, 0))
    w, h = big.get_size()
    inset = int(w * 0.07)
    body = pygame.Rect(inset, inset, w - 2 * inset, h - 2 * inset)
    radius = int(w * 0.18)
    lift = int(h * 0.09)  # how far the top face sits above its side
    pygame.draw.rect(big, c.ROCK_DARK, body.move(0, lift // 2), border_radius=radius)
    pygame.draw.rect(
        big, c.ROCK_BASE, body.inflate(0, -lift).move(0, -lift // 2), border_radius=radius
    )
    top = body.inflate(-int(w * 0.14), -int(h * 0.14) - lift).move(
        -int(w * 0.02), -lift // 2 - int(h * 0.02)
    )
    pygame.draw.rect(big, c.ROCK_LIGHT, top, border_radius=int(radius * 0.7))
    pygame.draw.rect(
        big,
        c.ROCK_TOP,
        top.inflate(-int(w * 0.18), -int(h * 0.2)).move(-int(w * 0.03), -int(h * 0.03)),
        border_radius=int(radius * 0.5),
    )
    return pygame.transform.smoothscale(big, (width, height))


def make_blob_shadow(radius: int) -> pygame.Surface:
    """A soft dark ellipse, for under the food."""
    w, h = radius * 2 + 8, radius + 8
    big = pygame.Surface((w * _SCALE, h * _SCALE), pygame.SRCALPHA)
    big.fill((0, 0, 0, 0))
    for i in range(5):
        shrink = i * _SCALE * 1.2
        alpha = 28 + i * 9
        pygame.draw.ellipse(
            big, (0, 25, 25, alpha), big.get_rect().inflate(-2 * shrink, -2 * shrink)
        )
    return pygame.transform.smoothscale(big, (w, h))


def make_dpad_buttons(
    size: int = c.DPAD_BUTTON,
) -> dict[Direction, tuple[pygame.Surface, pygame.Surface]]:
    """The on-screen arrow buttons, each as (at rest, pressed): a translucent rounded square
    with an arrow. Drawn once; where they go comes from touch.dpad_buttons."""
    big = size * _SCALE
    buttons = {}
    for direction in Direction:
        pair = []
        for pressed in (False, True):
            surface = pygame.Surface((big, big), pygame.SRCALPHA)
            fill = c.DPAD_PRESSED if pressed else c.DPAD_FILL
            alpha = min(255, c.DPAD_ALPHA + 70) if pressed else c.DPAD_ALPHA
            body = surface.get_rect().inflate(-_SCALE * 4, -_SCALE * 4)
            pygame.draw.rect(surface, (*fill, alpha), body, border_radius=_SCALE * 12)
            pygame.draw.rect(
                surface, (255, 255, 255, 90), body, width=_SCALE * 2, border_radius=_SCALE * 12
            )
            ink = (*c.DPAD_FILL, 255) if pressed else (*c.DPAD_ARROW, 235)
            dx, dy = direction.value
            cx, cy = big / 2, big / 2
            tip, base, half = big * 0.24, big * 0.14, big * 0.2  # how far out, back and wide
            pygame.draw.polygon(
                surface,
                ink,
                [
                    (cx + dx * tip - dy * 0, cy + dy * tip + dx * 0),
                    (cx - dx * base + dy * half, cy - dy * base - dx * half),
                    (cx - dx * base - dy * half, cy - dy * base + dx * half),
                ],
            )
            pair.append(pygame.transform.smoothscale(surface, (size, size)))
        buttons[direction] = (pair[0], pair[1])
    return buttons


def make_joystick(
    size: int = c.DPAD_BUTTON,
) -> tuple[pygame.Surface, pygame.Surface, pygame.Surface]:
    """The virtual joystick as (base, knob at rest, knob held): a translucent disc with a tick
    for each way, and a knob. Drawn once; the renderer moves the knob with a blit, so the stick
    costs next to nothing each frame. It fills the square the d-pad of that size would."""
    radius = touch.joystick_radius(size)
    side = round(2 * radius)
    big = side * _SCALE
    base = pygame.Surface((big, big), pygame.SRCALPHA)
    middle = big / 2
    pygame.draw.circle(base, (*c.DPAD_FILL, c.DPAD_ALPHA), (middle, middle), middle - _SCALE * 3)
    pygame.draw.circle(
        base, (255, 255, 255, 90), (middle, middle), middle - _SCALE * 3, width=_SCALE * 2
    )
    pygame.draw.circle(
        base,
        (255, 255, 255, 40),
        (middle, middle),
        middle * c.JOYSTICK_TRAVEL,
        width=_SCALE * 2,
    )
    for direction in Direction:  # a small arrow head for each way, near the rim
        dx, dy = direction.value
        out, back, half = middle * 0.8, middle * 0.68, middle * 0.09
        pygame.draw.polygon(
            base,
            (*c.DPAD_ARROW, 150),
            [
                (middle + dx * out, middle + dy * out),
                (middle + dx * back + dy * half, middle + dy * back - dx * half),
                (middle + dx * back - dy * half, middle + dy * back + dx * half),
            ],
        )
    knob_radius = radius * c.JOYSTICK_KNOB
    knobs = []
    for held in (False, True):
        k = round(2 * knob_radius)
        surface = pygame.Surface((k * _SCALE, k * _SCALE), pygame.SRCALPHA)
        centre = k * _SCALE / 2
        fill = c.DPAD_PRESSED if held else c.DPAD_ARROW
        alpha = 230 if held else c.JOYSTICK_KNOB_ALPHA
        pygame.draw.circle(surface, (*fill, alpha), (centre, centre), centre - _SCALE * 2)
        pygame.draw.circle(
            surface, (*c.DPAD_FILL, 120), (centre, centre), centre - _SCALE * 2, width=_SCALE * 2
        )
        knobs.append(pygame.transform.smoothscale(surface, (k, k)))
    return pygame.transform.smoothscale(base, (side, side)), knobs[0], knobs[1]
