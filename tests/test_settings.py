import json

import pytest

from snake.settings import (
    Difficulty,
    Settings,
    load_settings,
    save_settings,
)


def test_difficulties_get_faster_and_regular_is_the_default_pace():
    intervals = [d.interval_ms for d in Difficulty]
    assert intervals == sorted(intervals, reverse=True)
    assert len(set(intervals)) == 4
    assert [d.label for d in Difficulty] == ["Easy", "Regular", "Hard", "Expert"]
    assert Settings().difficulty is Difficulty.REGULAR
    assert Difficulty.REGULAR.interval_ms == 250


def test_moves_per_second():
    assert Difficulty.REGULAR.moves_per_second == pytest.approx(4.0)
    assert Difficulty.EXPERT.moves_per_second == pytest.approx(8.0)


def test_from_key_finds_a_difficulty_or_nothing():
    assert Difficulty.from_key("hard") is Difficulty.HARD
    assert Difficulty.from_key("impossible") is None
    assert Difficulty.from_key(3) is None


def test_difficulty_stops_at_the_ends_unless_wrapping():
    s = Settings(difficulty=Difficulty.EXPERT)
    s.adjust("difficulty", +1)
    assert s.difficulty is Difficulty.EXPERT
    s.adjust("difficulty", -1)
    assert s.difficulty is Difficulty.HARD
    s.difficulty = Difficulty.EASY
    s.adjust("difficulty", -1)
    assert s.difficulty is Difficulty.EASY
    s.adjust("difficulty", -1, wrap=True)
    assert s.difficulty is Difficulty.EXPERT
    s.adjust("difficulty", +1, wrap=True)
    assert s.difficulty is Difficulty.EASY


def test_sound_right_is_on_left_is_off_and_wrapping_flips_it():
    s = Settings(sound=True)
    s.adjust("sound", +1)
    assert s.sound
    s.adjust("sound", -1)
    assert not s.sound
    s.adjust("sound", -1)
    assert not s.sound
    s.adjust("sound", +1)
    assert s.sound
    s.adjust("sound", +1, wrap=True)
    assert not s.sound
    s.adjust("sound", +1, wrap=True)
    assert s.sound


def test_volume_moves_in_tens_and_stops_at_the_ends():
    s = Settings(volume=90)
    s.adjust("volume", +1)
    assert s.volume == 100
    s.adjust("volume", +1)
    assert s.volume == 100
    s.volume = 10
    s.adjust("volume", -1)
    s.adjust("volume", -1)
    assert s.volume == 0
    s.adjust("volume", -1, wrap=True)
    assert s.volume == 100


def test_master_volume_is_zero_when_sound_is_off():
    assert Settings(sound=True, volume=50).master_volume == pytest.approx(0.5)
    assert Settings(sound=False, volume=50).master_volume == 0.0


def test_an_unknown_setting_is_an_error():
    with pytest.raises(ValueError):
        Settings().adjust("brightness", +1)


# --- saving and loading --------------------------------------------------------------------


def test_settings_survive_a_save_and_load(tmp_path):
    path = tmp_path / "settings.json"
    save_settings(Settings(Difficulty.EXPERT, sound=False, volume=30), path)
    assert load_settings(path) == Settings(Difficulty.EXPERT, sound=False, volume=30)


def test_saving_leaves_no_temporary_file_behind(tmp_path):
    path = tmp_path / "settings.json"
    save_settings(Settings(), path)
    save_settings(Settings(Difficulty.HARD), path)
    assert [p.name for p in tmp_path.iterdir()] == ["settings.json"]


def test_the_saved_file_has_a_version():
    assert json.loads(json.dumps(Settings().to_dict()))["version"] == 1


def test_a_missing_file_gives_the_defaults(tmp_path):
    assert load_settings(tmp_path / "nope.json") == Settings()


def test_no_path_means_defaults_and_saving_does_nothing():
    assert load_settings(None) == Settings()
    save_settings(Settings(), None)


@pytest.mark.parametrize("text", ["", "{not json", "[1, 2]", "null", '"hello"', "42"])
def test_a_damaged_file_gives_the_defaults(tmp_path, text):
    path = tmp_path / "settings.json"
    path.write_text(text)
    assert load_settings(path) == Settings()


def test_a_binary_file_gives_the_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_bytes(b"\xff\xfe\x00\x01")
    assert load_settings(path) == Settings()


def test_bad_fields_are_ignored_one_by_one():
    s = Settings.from_dict({"difficulty": "hard", "sound": "yes", "volume": 9000, "extra": 1})
    assert s.difficulty is Difficulty.HARD  # the good field is kept
    assert s.sound is True  # the bad ones fall back to defaults
    assert s.volume == 80


def test_odd_volumes_are_rounded_to_a_step_and_booleans_are_not_numbers():
    assert Settings.from_dict({"volume": 47}).volume == 50
    assert Settings.from_dict({"volume": True}).volume == 80
    assert Settings.from_dict({"volume": -5}).volume == 80
    assert Settings.from_dict({"volume": 2.5}).volume == 80


def test_an_unknown_difficulty_falls_back_to_regular():
    assert Settings.from_dict({"difficulty": "nightmare"}).difficulty is Difficulty.REGULAR
