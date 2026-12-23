"""Draw the icons in web/: icon.png (the tab icon) and the app icons the manifest lists
(icon-192.png, icon-512.png, and icon-maskable-512.png, which fills its whole square so a phone
can cut it to any shape). The snake's head on a teal tile. Run again after changing it.

uv run python tools/make_icon.py
"""

import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame  # noqa: E402

WEB = Path(__file__).resolve().parents[1] / "web"
SIZE = 256
BACKGROUND = (44, 200, 178)  # the tile, and what a maskable icon is filled with
MASKABLE_SAFE = 0.66  # a phone may cut a maskable icon to a circle: keep the picture in the middle
SCALE = 4  # drawn at 4x and scaled down, for smooth edges


def draw(size: int = SIZE, tile: bool = True) -> pygame.Surface:
    n = size * SCALE
    surface = pygame.Surface((n, n), pygame.SRCALPHA)
    if tile:
        pygame.draw.rect(
            surface, (14, 90, 84), (0, n * 0.04, n, n * 0.96), border_radius=n // 4
        )  # side
        pygame.draw.rect(surface, (44, 200, 178), (0, 0, n, n * 0.94), border_radius=n // 4)  # top
    # A body curling in from the lower left, and the head.
    body = [(0.18, 0.80), (0.28, 0.66), (0.42, 0.62), (0.56, 0.62), (0.66, 0.54)]
    for width, colour, lift in ((0.25, (18, 96, 52), 0.025), (0.22, (46, 168, 84), 0.0)):
        for x, y in body:
            pygame.draw.circle(surface, colour, (x * n, (y - lift) * n), width * n / 2)
    head = (0.68 * n, 0.46 * n)
    pygame.draw.circle(surface, (18, 96, 52), (head[0], head[1] + 0.03 * n), 0.25 * n)
    pygame.draw.circle(surface, (72, 200, 104), head, 0.25 * n)
    pygame.draw.circle(surface, (150, 232, 158), (head[0] - 0.07 * n, head[1] - 0.08 * n), 0.09 * n)
    for dx in (-0.09, 0.09):  # the eyes, looking up and to the right at an apple
        eye = (head[0] + dx * n, head[1] - 0.03 * n)
        pygame.draw.circle(surface, (255, 255, 255), eye, 0.075 * n)
        pygame.draw.circle(surface, (20, 30, 40), (eye[0] + 0.02 * n, eye[1] - 0.015 * n), 0.04 * n)
    apple = (0.86 * n, 0.2 * n)
    pygame.draw.circle(surface, (150, 20, 28), (apple[0], apple[1] + 0.012 * n), 0.085 * n)
    pygame.draw.circle(surface, (232, 52, 52), apple, 0.085 * n)
    pygame.draw.circle(
        surface, (255, 190, 190), (apple[0] - 0.03 * n, apple[1] - 0.03 * n), 0.025 * n
    )
    return pygame.transform.smoothscale(surface, (size, size))


def draw_maskable(size: int = 512) -> pygame.Surface:
    """The picture alone on a full square of the tile colour, small enough to survive any cut."""
    surface = pygame.Surface((size, size))
    surface.fill(BACKGROUND)
    inner = round(size * MASKABLE_SAFE)
    picture = draw(inner, tile=False)
    surface.blit(picture, picture.get_rect(center=(size // 2, size // 2)))
    return surface


ICONS = {
    "icon.png": lambda: draw(SIZE),
    "icon-192.png": lambda: draw(192),
    "icon-512.png": lambda: draw(512),
    "icon-maskable-512.png": lambda: draw_maskable(512),
}

if __name__ == "__main__":
    pygame.init()
    for name, make in ICONS.items():
        pygame.image.save(make(), WEB / name)
        print(f"wrote {WEB / name}")
