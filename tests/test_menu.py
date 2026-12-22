from snake.game import Status
from snake.menu import (
    BACK,
    GRAPHICS_ROWS,
    MAIN_MENU,
    OPEN_SETTINGS,
    PLAY,
    RESUME,
    SETTINGS_ROWS,
    game_panel,
    move_selection,
    settings_panel,
)
from snake.settings import Difficulty, Settings


def ids(panel):
    return [row.id for row in panel.rows]


def test_there_is_no_panel_while_playing():
    assert game_panel(Status.PLAYING) is None


def test_the_title_offers_play_and_settings_and_names_the_game():
    panel = game_panel(Status.READY)
    assert panel.heading == "Fake Snake"
    assert ids(panel) == [PLAY, OPEN_SETTINGS]
    assert [r.label for r in panel.rows] == ["Play", "Settings"]
    assert panel.anchor == "top"
    assert panel.note is None  # keep it short: the snake's start cell is just below
    keys = [k for ks, _ in panel.hints for k in ks]
    assert "P" in keys and "M" in keys


def test_after_losing_or_winning_you_can_play_again():
    lost, won = game_panel(Status.LOST), game_panel(Status.WON)
    assert (lost.tone, won.tone) == ("lose", "win")
    assert lost.heading == "Game over"
    assert won.heading == "You won!"
    for panel in (lost, won):
        assert ids(panel) == [PLAY, OPEN_SETTINGS]
        assert panel.rows[0].label == "Play again"


def test_paused_offers_resume_settings_and_the_main_menu():
    panel = game_panel(Status.PAUSED)
    assert panel.heading == "Paused"
    assert ids(panel) == [RESUME, OPEN_SETTINGS, MAIN_MENU]


def test_the_selection_is_carried_into_the_panel():
    assert game_panel(Status.PAUSED, 2).selected == 2


def test_every_game_panel_has_hints_for_its_keys():
    for status in (Status.READY, Status.PAUSED, Status.LOST, Status.WON):
        panel = game_panel(status)
        keys = [k for ks, _ in panel.hints for k in ks]
        assert "Enter" in keys and "UP" in keys


def test_the_selection_wraps_round_the_ends():
    assert move_selection(0, +1, 3) == 1
    assert move_selection(2, +1, 3) == 0
    assert move_selection(0, -1, 3) == 2


# --- settings -------------------------------------------------------------------------------


def test_the_settings_page_has_a_row_for_each_setting_and_a_back_button():
    panel = settings_panel(Settings())
    assert ids(panel) == list(SETTINGS_ROWS)
    assert panel.rows[-1].id == BACK
    assert panel.anchor == "centre"


def test_the_settings_rows_show_the_current_values():
    panel = settings_panel(Settings(Difficulty.HARD, sound=False, volume=30))
    values = {r.id: r.value for r in panel.rows}
    assert values == {
        "difficulty": "Hard",
        "sound": "Off",
        "volume": "30%",
        "touch": "Auto",
        "quality": "High",
        "graphics": None,
        BACK: None,
    }


def test_arrows_are_offered_only_where_there_is_somewhere_to_go():
    rows = {r.id: r for r in settings_panel(Settings(Difficulty.EASY, True, 100)).rows}
    assert (rows["difficulty"].can_decrease, rows["difficulty"].can_increase) == (False, True)
    assert (rows["sound"].can_decrease, rows["sound"].can_increase) == (True, False)
    assert (rows["volume"].can_decrease, rows["volume"].can_increase) == (True, False)
    rows = {r.id: r for r in settings_panel(Settings(Difficulty.EXPERT, False, 0)).rows}
    assert (rows["difficulty"].can_decrease, rows["difficulty"].can_increase) == (True, False)
    assert (rows["sound"].can_decrease, rows["sound"].can_increase) == (False, True)
    assert (rows["volume"].can_decrease, rows["volume"].can_increase) == (False, True)


def test_the_note_says_how_fast_the_difficulty_is():
    assert "Regular: 4.0 moves a second." in settings_panel(Settings()).note
    assert "Expert: 8.0 moves a second." in settings_panel(Settings(Difficulty.EXPERT)).note


def test_the_note_warns_that_a_new_speed_waits_for_the_next_game_when_one_is_paused():
    assert "next game" not in settings_panel(Settings()).note
    assert "next game" in settings_panel(Settings(), in_game=True).note


def test_the_game_over_and_won_panels_show_the_final_score():
    lost, won = game_panel(Status.LOST, score=7), game_panel(Status.WON, score=107)
    assert lost.heading == "Game over" and "7" in lost.note
    assert won.heading == "You won!" and "107" in won.note


def test_the_title_and_pause_panels_have_no_score_note():
    assert game_panel(Status.READY, score=5).note is None
    assert game_panel(Status.PAUSED, score=5).note is None


# --- graphics ---------------------------------------------------------------------------------


def test_the_settings_page_shows_the_graphics_preset_and_a_way_to_customise():
    from snake.graphics import Graphics

    panel = settings_panel(Settings(graphics=Graphics(shadow="off")))
    rows = {r.id: r for r in panel.rows}
    assert rows["quality"].value == "Custom"
    assert rows["graphics"].value is None  # a button, not a choice
    for preset, expected in (
        ("low", (False, True)),
        ("medium", (True, True)),
        ("high", (True, False)),
    ):
        g = Graphics()
        g.use_preset(preset)
        row = {r.id: r for r in settings_panel(Settings(graphics=g)).rows}["quality"]
        assert row.value == preset.capitalize()
        assert (row.can_decrease, row.can_increase) == expected, preset
    custom = rows["quality"]
    assert (custom.can_decrease, custom.can_increase) == (True, False)


def test_the_graphics_page_has_a_row_for_each_option_the_readout_and_back():
    from snake.menu import graphics_panel

    panel = graphics_panel(Settings())
    assert [r.id for r in panel.rows] == list(GRAPHICS_ROWS)
    assert [r.label for r in panel.rows] == [
        "Smooth edges",
        "Body shading",
        "Shadow",
        "Effects",
        "Face",
        "Show frame rate",
        "Back",
    ]
    assert panel.heading == "Graphics"


def test_the_graphics_rows_show_the_choices_and_where_the_arrows_go():
    from snake.graphics import Graphics
    from snake.menu import graphics_panel

    panel = graphics_panel(
        Settings(graphics=Graphics(shadow="off", effects="reduced"), show_fps=True)
    )
    rows = {r.id: r for r in panel.rows}
    assert rows["gfx_shadow"].value == "Off"
    assert (rows["gfx_shadow"].can_decrease, rows["gfx_shadow"].can_increase) == (False, True)
    assert rows["gfx_effects"].value == "Reduced"
    assert (rows["gfx_effects"].can_decrease, rows["gfx_effects"].can_increase) == (True, True)
    assert rows["fps"].value == "On" and rows["fps"].can_decrease


# --- touch ------------------------------------------------------------------------------------


def test_the_settings_page_has_a_touch_controls_choice():
    rows = {r.id: r for r in settings_panel(Settings(touch="swipe")).rows}
    assert (rows["touch"].label, rows["touch"].value) == ("Touch controls", "Swipe")
    assert (rows["touch"].can_decrease, rows["touch"].can_increase) == (True, True)
    first = {r.id: r for r in settings_panel(Settings(touch="auto")).rows}["touch"]
    last = {r.id: r for r in settings_panel(Settings(touch="off")).rows}["touch"]
    assert (first.can_decrease, first.can_increase) == (False, True)
    assert (last.can_decrease, last.can_increase) == (True, False)


def test_the_title_says_how_to_steer_by_touch_instead_of_showing_keys():
    swipe = game_panel(Status.READY, touch_mode="swipe")
    buttons = game_panel(Status.READY, touch_mode="buttons")
    assert swipe.note == "Swipe to steer" and not swipe.hints
    assert "arrows" in buttons.note and not buttons.hints
    assert [r.id for r in swipe.rows] == [r.id for r in game_panel(Status.READY).rows]


def test_without_touch_the_title_keeps_its_key_hints():
    for mode in ("off", "auto"):
        panel = game_panel(Status.READY, touch_mode=mode)
        assert panel.hints and panel.note is None
    assert game_panel(Status.READY).hints


def test_only_the_title_changes_for_touch():
    for status in (Status.PAUSED, Status.LOST, Status.WON):
        assert game_panel(status, touch_mode="swipe") == game_panel(status)
