import json

import pytest

from snake import constants as c
from snake.graphics import Graphics
from snake.settings import (
    Difficulty,
    Settings,
    load_settings,
    save_settings,
    speed_up_interval,
)
from snake.storage import FileStore, MemoryStore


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
    store = FileStore(tmp_path / "settings.json")
    save_settings(Settings(Difficulty.EXPERT, sound=False, volume=30), store)
    assert load_settings(store) == Settings(Difficulty.EXPERT, sound=False, volume=30)


def test_settings_survive_a_save_and_load_in_memory():
    store = MemoryStore()
    save_settings(Settings(Difficulty.HARD, volume=10), store)
    assert load_settings(store) == Settings(Difficulty.HARD, volume=10)


def test_the_saved_data_has_a_version():
    assert json.loads(json.dumps(Settings().to_dict()))["version"] == 1


def test_nothing_saved_yet_gives_the_defaults(tmp_path):
    assert load_settings(FileStore(tmp_path / "nope.json")) == Settings()
    assert load_settings(MemoryStore()) == Settings()


def test_no_store_means_defaults_and_saving_does_nothing():
    assert load_settings(None) == Settings()
    save_settings(Settings(), None)


@pytest.mark.parametrize("text", ["", "{not json", "[1, 2]", "null", '"hello"', "42"])
def test_damaged_data_gives_the_defaults(text):
    assert load_settings(MemoryStore(text)) == Settings()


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


# --- graphics and the frame-rate readout ---------------------------------------------------


def test_graphics_start_on_high_and_the_readout_off():
    s = Settings()
    assert s.graphics.preset == "high" and not s.show_fps


def test_the_graphics_preset_and_single_options_adjust_through_settings():
    s = Settings()
    s.adjust("quality", -1)
    assert s.graphics.preset == "medium"
    s.adjust("gfx_face", -1)
    assert s.graphics.face == "simple" and s.graphics.preset == "custom"
    assert s.graphics.effects == "reduced"  # Medium's choice
    s.adjust("gfx_effects", +1)
    s.adjust("gfx_effects", +1, wrap=True)  # full goes round to off
    assert s.graphics.effects == "off"


def test_an_unknown_graphics_option_is_an_error():
    with pytest.raises(ValueError):
        Settings().adjust("gfx_sparkle", +1)


def test_the_frame_rate_readout_works_like_sound():
    s = Settings()
    s.adjust("fps", +1)
    assert s.show_fps
    s.adjust("fps", -1)
    assert not s.show_fps
    s.adjust("fps", 0, wrap=True)
    assert s.show_fps


def test_graphics_settings_survive_a_save_and_load():
    store = MemoryStore()
    mine = Settings(graphics=Graphics(shadow="off", effects="reduced"), show_fps=True)
    save_settings(mine, store)
    loaded = load_settings(store)
    assert loaded == mine and loaded.graphics.preset == "custom"


def test_settings_saved_before_graphics_existed_still_load():
    store = MemoryStore()
    store.write(json.dumps({"version": 1, "difficulty": "hard", "sound": False, "volume": 30}))
    loaded = load_settings(store)
    assert loaded.difficulty is Difficulty.HARD and loaded.graphics == Graphics()
    assert not loaded.show_fps


def test_damaged_graphics_in_a_saved_file_are_ignored():
    store = MemoryStore()
    store.write(json.dumps({"difficulty": "hard", "graphics": {"shadow": 7}, "show_fps": "yes"}))
    loaded = load_settings(store)
    assert loaded.difficulty is Difficulty.HARD
    assert loaded.graphics == Graphics() and not loaded.show_fps


# --- touch controls ---------------------------------------------------------------------------


def test_touch_controls_start_on_auto_and_go_round_in_order():
    s = Settings()
    assert s.touch == "auto"
    seen = []
    for _ in range(4):
        s.adjust("touch", +1)
        seen.append(s.touch)
    assert seen == ["swipe", "buttons", "joystick", "off"]  # it stops at the end
    s.adjust("touch", +1)
    assert s.touch == "off"
    s.adjust("touch", +1, wrap=True)
    assert s.touch == "auto"
    s.adjust("touch", -1)
    assert s.touch == "auto"
    s.adjust("touch", -1, wrap=True)
    assert s.touch == "off"


def test_touch_controls_survive_a_save_and_load_and_old_files_get_auto():
    store = MemoryStore()
    save_settings(Settings(touch="buttons"), store)
    assert load_settings(store).touch == "buttons"
    store.write(json.dumps({"difficulty": "hard"}))
    assert load_settings(store).touch == "auto"


def test_a_damaged_touch_choice_is_ignored():
    store = MemoryStore()
    for bad in ("tap", 3, None, ["swipe"]):
        store.write(json.dumps({"touch": bad}))
        assert load_settings(store).touch == "auto"


# --- the other options: turn click, frame rate, arrows and swipes ----------------------------------


def test_the_new_settings_start_where_the_game_has_always_been():
    s = Settings()
    assert s.turn_sound and s.frame_rate == "full"
    assert (s.pad_side, s.pad_size, s.swipe_feel) == ("right", "medium", "medium")


def test_the_turn_click_works_like_sound():
    s = Settings()
    s.adjust("turn_sound", -1)
    assert not s.turn_sound
    s.adjust("turn_sound", +1)
    assert s.turn_sound
    s.adjust("turn_sound", 0, wrap=True)
    assert not s.turn_sound


@pytest.mark.parametrize(
    ("name", "first", "last", "start"),
    [
        ("frame_rate", "third", "full", "full"),
        ("pad_side", "left", "right", "right"),
        ("pad_size", "small", "large", "medium"),
        ("swipe_feel", "low", "high", "medium"),
        ("board_shape", "auto", "tall", "auto"),
    ],
)
def test_each_choice_stops_at_its_ends_unless_wrapping(name, first, last, start):
    s = Settings()
    assert getattr(s, name) == start
    for _ in range(5):
        s.adjust(name, +1)
    assert getattr(s, name) == last
    for _ in range(5):
        s.adjust(name, -1)
    assert getattr(s, name) == first
    s.adjust(name, -1, wrap=True)
    assert getattr(s, name) == last
    s.adjust(name, +1, wrap=True)
    assert getattr(s, name) == first


def test_the_new_settings_survive_a_save_and_load():
    store = MemoryStore()
    mine = Settings(
        turn_sound=False,
        frame_rate="half",
        pad_side="left",
        pad_size="large",
        swipe_feel="high",
        graphics=Graphics(smoothness="coarse"),
    )
    save_settings(mine, store)
    assert load_settings(store) == mine


def test_files_from_before_these_settings_still_load():
    store = MemoryStore()
    store.write(json.dumps({"difficulty": "easy", "touch": "swipe", "graphics": {"shadow": "off"}}))
    loaded = load_settings(store)
    assert loaded.touch == "swipe" and loaded.graphics.shadow == "off"
    assert loaded.graphics.smoothness == "fine" and loaded.frame_rate == "full"
    assert loaded.turn_sound and loaded.pad_side == "right"


def test_damaged_values_for_the_new_settings_are_ignored():
    store = MemoryStore()
    store.write(
        json.dumps(
            {
                "turn_sound": "no",
                "frame_rate": "fast",
                "pad_side": 1,
                "pad_size": None,
                "swipe_feel": [],
            }
        )
    )
    assert load_settings(store) == Settings()


def test_the_board_shape_is_auto_until_chosen_and_is_kept():
    assert Settings().board_shape == "auto"
    store = MemoryStore()
    save_settings(Settings(board_shape="tall"), store)
    assert load_settings(store).board_shape == "tall"


@pytest.mark.parametrize("damaged", ["round", 3, None, ["tall"]])
def test_a_damaged_board_shape_is_ignored(damaged):
    assert Settings.from_dict({"board_shape": damaged}).board_shape == "auto"


def test_reduced_motion_and_colour_blind_colours_are_off_switches_that_are_saved():
    s = Settings()
    assert not s.reduced_motion and not s.colour_blind
    for name in ("reduced_motion", "colour_blind"):
        s.adjust(name, +1)
        assert getattr(s, name)
    store = MemoryStore()
    save_settings(s, store)
    loaded = load_settings(store)
    assert loaded.reduced_motion and loaded.colour_blind
    damaged = Settings.from_dict({"reduced_motion": 1, "colour_blind": "on"})
    assert not damaged.reduced_motion and not damaged.colour_blind


# --- speed-up -------------------------------------------------------------------------------------


def test_speed_up_is_off_by_default_and_is_a_switch():
    s = Settings()
    assert not s.speed_up
    s.adjust("speed_up", +1)
    assert s.speed_up
    s.adjust("speed_up", -1)
    assert not s.speed_up
    s.adjust("speed_up", 0, wrap=True)
    assert s.speed_up


def test_speed_up_is_saved_and_a_damaged_value_means_off():
    store = MemoryStore()
    save_settings(Settings(speed_up=True), store)
    assert load_settings(store).speed_up
    assert not Settings.from_dict({"speed_up": "yes"}).speed_up
    assert not Settings.from_dict({}).speed_up


def test_the_interval_starts_at_the_difficultys_own_and_shrinks_with_each_point():
    base = Difficulty.REGULAR.interval_ms
    assert speed_up_interval(base, 0) == base
    intervals = [speed_up_interval(base, score) for score in range(40)]
    assert intervals == sorted(intervals, reverse=True)
    assert intervals[1] < intervals[0]


def test_the_interval_never_goes_below_the_floor():
    for difficulty in Difficulty:
        base = difficulty.interval_ms
        floor = round(base * c.SPEEDUP_FLOOR)
        assert speed_up_interval(base, 1000) == floor
        assert speed_up_interval(base, 20) >= floor
        assert speed_up_interval(base, -5) == base  # a score below zero is not a slow-down


def test_the_initials_are_saved_and_a_damaged_value_means_the_default():
    store = MemoryStore()
    save_settings(Settings(initials="QRS"), store)
    assert load_settings(store).initials == "QRS"
    assert Settings().initials == "AAA"
    for bad in ("qrs", "QR", "QRST", 5, None, "Q S"):
        assert Settings.from_dict({"initials": bad}).initials == "AAA"


def test_variants_default_to_off_and_are_saved_and_loaded():
    from snake.settings import variant_in_use

    settings = Settings()
    assert (settings.walls, settings.obstacles, settings.bonus_food) == ("solid", "off", False)
    assert not variant_in_use(settings)
    settings.walls, settings.obstacles, settings.bonus_food = "wrap", "few", True
    again = Settings.from_dict(settings.to_dict())
    assert (again.walls, again.obstacles, again.bonus_food) == ("wrap", "few", True)
    assert variant_in_use(again)
    assert variant_in_use(Settings(walls="wrap"))
    assert variant_in_use(Settings(obstacles="many"))
    assert variant_in_use(Settings(bonus_food=True))


def test_a_damaged_variant_falls_back_to_the_ordinary_game():
    settings = Settings.from_dict({"walls": "teleport", "obstacles": 7, "bonus_food": "yes"})
    assert (settings.walls, settings.obstacles, settings.bonus_food) == ("solid", "off", False)


def test_the_variants_adjust_like_other_choices():
    settings = Settings()
    settings.adjust("walls", +1)
    settings.adjust("obstacles", +1, wrap=True)
    settings.adjust("bonus_food", +1)
    assert (settings.walls, settings.obstacles, settings.bonus_food) == ("wrap", "few", True)


def test_the_experiments_are_off_and_are_saved_and_loaded():
    settings = Settings()
    assert (settings.auto_quality, settings.fast_scaling, settings.camera) == (False, False, "flat")
    settings.auto_quality, settings.fast_scaling, settings.camera = True, True, "tilted"
    again = Settings.from_dict(settings.to_dict())
    assert (again.auto_quality, again.fast_scaling, again.camera) == (True, True, "tilted")
    broken = Settings.from_dict({"camera": "upside-down", "auto_quality": 1})
    assert (broken.camera, broken.auto_quality) == ("flat", False)
