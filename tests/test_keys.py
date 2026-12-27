import pytest

from snake import keys
from snake.settings import Settings


def test_a_free_letter_can_be_bound():
    assert keys.refusal("i", "up", {}) is None


@pytest.mark.parametrize("name", sorted(keys.RESERVED))
def test_the_games_own_keys_cannot_be_given_away(name):
    assert "game" in (keys.refusal(name, "up", {}) or "")


def test_a_key_already_used_for_another_direction_is_refused_but_its_own_is_fine():
    taken = {"left": "j"}
    assert keys.refusal("j", "up", taken) == "J is already Left"
    assert keys.refusal("j", "left", taken) is None  # choosing it again changes nothing


def test_a_name_too_long_for_a_row_is_refused():
    assert keys.refusal("a" * (keys.MAX_NAME + 1), "up", {}) is not None
    assert keys.refusal("", "up", {}) is not None


def test_labels():
    assert keys.label("i") == "I"
    assert keys.label("left alt") == "Left Alt"


def test_clean_keeps_good_bindings_and_drops_the_rest():
    data = {"up": "i", "down": "i", "left": "escape", "right": 4, "sideways": "x"}
    assert keys.clean(data) == {"up": "i"}  # a repeat, a reserved key, a number, a stranger
    assert keys.clean("nonsense") == {} and keys.clean(None) == {}


def test_bindings_are_saved_and_loaded_with_the_settings():
    settings = Settings()
    settings.key_bindings = {"up": "i", "right": "l"}
    again = Settings.from_dict(settings.to_dict())
    assert again.key_bindings == {"up": "i", "right": "l"}
    assert Settings.from_dict({}).key_bindings == {}  # an older file has none
    assert Settings.from_dict({"keys": {"up": "escape"}}).key_bindings == {}
