"""The two colour sets."""

import pytest

from snake import constants as c
from snake import palette
from snake.palette import COLOUR_BLIND, STANDARD


def test_the_standard_palette_is_the_colours_the_game_always_had():
    assert list(STANDARD.body) == c.BODY_LAYERS and list(STANDARD.head) == c.HEAD_LAYERS
    assert list(STANDARD.apple) == c.APPLE_LAYERS
    assert STANDARD.ring is None


@pytest.mark.parametrize("name", list(palette.PALETTES))
def test_every_palette_has_the_layers_the_renderer_counts_on(name):
    p = palette.get(name)
    assert len(p.body) == len(c.BODY_LAYERS) == len(c.BODY_STRIDES)
    assert len(p.head) == len(c.HEAD_LAYERS)
    assert len(p.apple) == len(c.APPLE_LAYERS)
    assert [layer[:2] for layer in p.body] == [layer[:2] for layer in c.BODY_LAYERS]
    assert p.apple_bits and p.snake_bits


def test_an_unknown_name_gives_the_standard_palette():
    assert palette.get("nonsense") is STANDARD


def _tone(colour):
    """Red minus blue: positive for oranges and reds, negative for blues."""
    return colour[0] - colour[2]


def test_the_colour_blind_palette_is_blue_against_orange_not_green_against_red():
    for _, _, colour in COLOUR_BLIND.body[1:4]:
        assert _tone(colour) < 0, colour  # the snake is blue
    for _, _, colour in COLOUR_BLIND.apple[1:4]:
        assert _tone(colour) > 100, colour  # the apple is orange
        assert colour[1] > 60  # not red: green is what separates orange from red


def test_the_colour_blind_apple_has_a_bright_ring_with_a_dark_edge():
    assert COLOUR_BLIND.ring is not None
    edge, bright = COLOUR_BLIND.ring
    assert sum(bright) > sum(edge) + 400 and sum(edge) < 150


@pytest.mark.parametrize("name", list(palette.PALETTES))
def test_every_palette_has_a_bonus_as_deep_as_its_apple_and_not_ringed(name):
    p = palette.get(name)
    assert len(p.bonus) == len(p.apple)  # the apple's sprite code draws either
    from snake.sprites import make_bonus

    pygame = __import__("pygame")
    pygame.init()
    assert make_bonus(17, p).get_width() == make_bonus(17, STANDARD).get_width()  # no ring's room
