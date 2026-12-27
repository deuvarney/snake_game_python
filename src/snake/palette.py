"""The snake's and the apple's colours, in a standard set and one for colour-blind players. No pygame.

Red and green are the pair most often confused, and the standard set is a red apple and a green
snake on a teal board. The other set is blue and orange, which stay apart for red-green colour
blindness, and puts a white ring with a dark edge round the apple, so that it is told apart by its
outline and not by its colour alone.
"""

from dataclasses import dataclass

from snake import constants as c

Colour = c.Colour
Layers = tuple[tuple[float, float, Colour], ...]  # (radius fraction, light offset fraction, colour)


@dataclass(frozen=True)
class Palette:
    body: Layers
    head: Layers
    mark: Colour  # the dark spots along the back, and their highlights
    mark_light: Colour
    apple: Layers
    apple_bits: tuple[Colour, ...]  # what an eaten apple bursts into
    snake_bits: tuple[Colour, ...]  # and a dead snake
    ring: tuple[Colour, Colour] | None = None  # (dark edge, bright ring) round the apple
    bonus: Layers = ()  # the timed bonus food: gold, and never ringed, so it is not the apple


STANDARD = Palette(
    body=tuple(c.BODY_LAYERS),
    head=tuple(c.HEAD_LAYERS),
    mark=c.MARK_COLOUR,
    mark_light=c.MARK_LIGHT_COLOUR,
    apple=tuple(c.APPLE_LAYERS),
    apple_bits=tuple(c.APPLE_BITS),
    snake_bits=tuple(c.SNAKE_BITS),
    bonus=tuple(c.BONUS_LAYERS),
)

COLOUR_BLIND = Palette(
    body=(
        (1.00, 0.00, (10, 36, 96)),
        (0.92, 0.18, (24, 78, 170)),
        (0.78, 0.45, (52, 122, 222)),
        (0.58, 0.70, (104, 172, 246)),
        (0.32, 0.95, (194, 226, 255)),
    ),
    head=(
        (1.00, 0.00, (12, 42, 108)),
        (0.92, 0.18, (30, 90, 186)),
        (0.78, 0.45, (64, 136, 232)),
        (0.58, 0.70, (120, 184, 250)),
        (0.32, 0.95, (206, 232, 255)),
    ),
    mark=(8, 30, 84),
    mark_light=(70, 128, 214),
    apple=(
        (1.00, 0.00, (120, 58, 0)),
        (0.94, 0.15, (196, 104, 0)),
        (0.80, 0.40, (248, 156, 12)),
        (0.60, 0.65, (255, 198, 64)),
        (0.30, 0.90, (255, 232, 140)),
        (0.12, 1.00, (255, 250, 220)),
    ),
    apple_bits=((248, 156, 12), (196, 104, 0), (255, 198, 64), (255, 232, 140), (255, 255, 255)),
    snake_bits=((24, 78, 170), (52, 122, 222), (104, 172, 246), (194, 226, 255)),
    ring=((14, 24, 32), (255, 255, 255)),
    bonus=tuple(c.BONUS_LAYERS),
)

PALETTES = {"standard": STANDARD, "colour_blind": COLOUR_BLIND}


def get(name: str) -> Palette:
    """The palette with this name; the standard one if there is none."""
    return PALETTES.get(name, STANDARD)
