"""Draw the tab icon, web/icon.png: the snake's head on a teal tile. Run again after changing it.

uv run python tools/make_icon.py
"""

import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame  # noqa: E402

OUTPUT = Path(__file__).resolve().parents[1] / "web" / "icon.png"
SIZE = 256
SCALE = 4  # drawn at 4x and scaled down, for smooth edges


def draw() -> pygame.Surface:
    n = SIZE * SCALE
    surface = pygame.Surface((n, n), pygame.SRCALPHA)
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
    return pygame.transform.smoothscale(surface, (SIZE, SIZE))


if __name__ == "__main__":
    pygame.init()
    pygame.image.save(draw(), OUTPUT)
    print(f"wrote {OUTPUT}")
