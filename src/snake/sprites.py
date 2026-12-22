"""Surfaces that are drawn once and reused every frame: the board, the apple and the d-pad."""

import pygame

from snake import constants as c
from snake.game import Direction
from snake.layout import Rect

_SCALE = 4  # sprites are drawn this much larger, then scaled down, to smooth the edges


def _blend(a: c.Colour, b: c.Colour, t: float) -> c.Colour:
    return (
        round(a[0] + (b[0] - a[0]) * t),
        round(a[1] + (b[1] - a[1]) * t),
        round(a[2] + (b[2] - a[2]) * t),
    )


def make_board(rects: list[list[Rect]]) -> pygame.Surface:
    """The frame, the raised board with its checkered tiles, and the grooves between them."""
    surface = pygame.Surface(c.SCREEN_SIZE)
    surface.fill(c.FRAME)
    ox, oy = c.BOARD_ORIGIN
    board = pygame.Rect(ox, oy, c.BOARD_WIDTH, c.BOARD_HEIGHT)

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


def make_apple(radius: int) -> pygame.Surface:
    """A shaded red apple with a stalk and a leaf, on a transparent background."""
    size = radius * 2 + 4
    big = pygame.Surface((size * _SCALE, size * _SCALE), pygame.SRCALPHA)
    big.fill((0, 0, 0, 0))
    centre = (size * _SCALE / 2, size * _SCALE / 2 + radius * _SCALE * 0.12)
    r = radius * _SCALE
    layers = [
        (1.00, 0.00, (110, 16, 24)),
        (0.94, 0.15, (176, 30, 36)),
        (0.80, 0.40, (214, 52, 48)),
        (0.60, 0.65, (238, 96, 80)),
        (0.30, 0.90, (255, 170, 150)),
        (0.12, 1.00, (255, 235, 225)),
    ]
    lx, ly = c.LIGHT
    for scale, shift, colour in layers:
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
