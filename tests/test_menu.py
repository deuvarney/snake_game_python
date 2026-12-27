from snake.game import Status
from snake.menu import (
    BACK,
    GRAPHICS_ROWS,
    MAIN_MENU,
    MAX_ROWS,
    OPEN_SCORES,
    OPEN_SETTINGS,
    OPENS,
    PAGE_ROWS,
    PARENT,
    PERFORMANCE_ROWS,
    PLAY,
    RESUME,
    SETTINGS_ROWS,
    TITLE_FOOTER,
    game_panel,
    more_panel,
    move_selection,
    settings_panel,
)
from snake.settings import Difficulty, Settings


def ids(panel):
    return [row.id for row in panel.rows]


def test_there_is_no_panel_while_playing():
    assert game_panel(Status.PLAYING) is None


def test_the_title_offers_play_settings_and_scores_and_names_the_game():
    panel = game_panel(Status.READY)
    assert panel.heading == "Fake Snake"
    assert ids(panel) == [PLAY, OPEN_SETTINGS, OPEN_SCORES]
    assert [r.label for r in panel.rows] == ["Play", "Settings", "Scores"]
    assert panel.anchor == "top"
    assert panel.note is None  # keep it short: the snake's start cell is just below
    assert panel.hints == ()  # the keys are in the line below the board (menu.TITLE_FOOTER)
    assert "P: pause" in TITLE_FOOTER and "M: sound" in TITLE_FOOTER


def test_after_losing_or_winning_you_can_play_again():
    lost, won = game_panel(Status.LOST), game_panel(Status.WON)
    assert (lost.tone, won.tone) == ("lose", "win")
    assert lost.heading == "Game over"
    assert won.heading == "You won!"
    for panel in (lost, won):
        assert ids(panel) == [PLAY, OPEN_SETTINGS, OPEN_SCORES]
        assert panel.rows[0].label == "Play again"


def test_paused_offers_resume_settings_and_the_main_menu():
    panel = game_panel(Status.PAUSED)
    assert panel.heading == "Paused"
    assert ids(panel) == [RESUME, OPEN_SETTINGS, MAIN_MENU]


def test_the_selection_is_carried_into_the_panel():
    assert game_panel(Status.PAUSED, 2).selected == 2


def test_every_game_panel_but_the_title_has_hints_for_its_keys():
    for status in (Status.PAUSED, Status.LOST, Status.WON):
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
        "speed_up": "Off",
        "sound": "Off",
        "volume": "30%",
        "quality": "High",
        "graphics": None,
        "open_more": None,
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
    assert "Regular: 4.0 moves a second." in (settings_panel(Settings()).note or "")
    expert = settings_panel(Settings(Difficulty.EXPERT)).note or ""
    assert "Expert: 8.0 moves a second." in expert


def test_the_note_warns_that_a_new_speed_waits_for_the_next_game_when_one_is_paused():
    assert "next game" not in (settings_panel(Settings()).note or "")
    assert "next game" in (settings_panel(Settings(), in_game=True).note or "")


def test_the_game_over_and_won_panels_show_the_final_score():
    lost, won = game_panel(Status.LOST, score=7), game_panel(Status.WON, score=107)
    assert lost.heading == "Game over" and "7" in (lost.note or "")
    assert won.heading == "You won!" and "107" in (won.note or "")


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


def test_the_graphics_page_has_the_looks_options_performance_and_back():
    from snake.menu import graphics_panel

    panel = graphics_panel(Settings())
    assert [r.id for r in panel.rows] == list(GRAPHICS_ROWS)
    assert [r.label for r in panel.rows] == [
        "Smooth edges",
        "Body shading",
        "Shadow",
        "Effects",
        "Face",
        "Board shape",
        "Performance",
        "Back",
    ]
    assert panel.heading == "Graphics"


def test_the_performance_page_has_the_frame_rate_smoothness_and_the_readout():
    from snake.menu import PERFORMANCE_ROWS, performance_panel

    panel = performance_panel(Settings(frame_rate="half", show_fps=True))
    assert [r.id for r in panel.rows] == list(PERFORMANCE_ROWS)
    assert [r.label for r in panel.rows] == [
        "Frame rate",
        "Body smoothness",
        "Show frame rate",
        "Back",
    ]
    values = {r.id: r.value for r in panel.rows}
    assert values["frame_rate"] == "Half" and values["gfx_smoothness"] == "Fine"
    assert values["fps"] == "On"
    rows = {r.id: r for r in panel.rows}
    assert (rows["frame_rate"].can_decrease, rows["frame_rate"].can_increase) == (True, True)


def test_every_option_is_on_exactly_one_page():
    from snake import graphics as gfx
    from snake.settings import GRAPHICS_PREFIX

    shown = [row for row in (*GRAPHICS_ROWS, *PERFORMANCE_ROWS) if row.startswith(GRAPHICS_PREFIX)]
    assert sorted(shown) == sorted(GRAPHICS_PREFIX + option for option in gfx.OPTIONS)


def test_no_page_has_more_rows_than_fit_on_the_board():
    for page, rows in PAGE_ROWS.items():
        assert len(rows) <= MAX_ROWS, page


def test_every_row_that_opens_a_page_is_on_the_page_it_belongs_to():
    for row, page in OPENS.items():
        assert any(row in rows for rows in PAGE_ROWS.values()), row
        assert page in PAGE_ROWS and PARENT[page] in PAGE_ROWS
    # every sub-page knows where Back goes (the game, for the settings, scores and initials)
    assert set(PAGE_ROWS) - {"settings", "scores", "initials"} == set(PARENT)
    for row in (BACK,):
        assert all(rows[-1] == row for rows in PAGE_ROWS.values())


def test_the_graphics_rows_show_the_choices_and_where_the_arrows_go():
    from snake.graphics import Graphics
    from snake.menu import graphics_panel

    panel = graphics_panel(Settings(graphics=Graphics(shadow="off", effects="reduced")))
    rows = {r.id: r for r in panel.rows}
    assert rows["gfx_shadow"].value == "Off"
    assert (rows["gfx_shadow"].can_decrease, rows["gfx_shadow"].can_increase) == (False, True)
    assert rows["gfx_effects"].value == "Reduced"
    assert (rows["gfx_effects"].can_decrease, rows["gfx_effects"].can_increase) == (True, True)


def test_page_panel_picks_the_page_by_name():
    from snake.menu import graphics_panel, page_panel, performance_panel, touch_panel

    settings = Settings()
    assert page_panel("settings", settings) == settings_panel(settings)
    assert page_panel("more", settings, 1) == more_panel(settings, 1)
    assert page_panel("touch", settings, 2) == touch_panel(settings, 2)
    assert page_panel("graphics", settings) == graphics_panel(settings)
    assert page_panel("performance", settings, 1) == performance_panel(settings, 1)


def test_the_turn_click_is_a_switch_on_the_more_options_page():
    on = {r.id: r for r in more_panel(Settings(turn_sound=True)).rows}["turn_sound"]
    off = {r.id: r for r in more_panel(Settings(turn_sound=False)).rows}["turn_sound"]
    assert (on.value, on.can_decrease, on.can_increase) == ("On", True, False)
    assert (off.value, off.can_decrease, off.can_increase) == ("Off", False, True)


def test_pause_game_over_and_win_panels_sit_in_the_middle_of_the_board():
    """At the top of a tall board they were out of a thumb's reach and covered the score. Only the
    title stays at the top, to keep clear of the snake's start."""
    assert game_panel(Status.READY).anchor == "top"
    for status in (Status.PAUSED, Status.LOST, Status.WON):
        assert game_panel(status).anchor == "centre", status


def test_the_more_options_page_shows_the_accessibility_switches():
    rows = {r.id: r for r in more_panel(Settings(reduced_motion=True)).rows}
    assert (rows["reduced_motion"].value, rows["reduced_motion"].can_decrease) == ("On", True)
    assert (rows["colour_blind"].value, rows["colour_blind"].can_increase) == ("Off", True)


# --- the scores and initials pages ------------------------------------------------------------------------


def test_the_scores_page_has_five_places_and_the_choices_of_board():
    from snake.menu import RANK_ROWS, SCORES_ROWS, scores_panel
    from snake.scores import Entry

    table = [Entry(30, "ABC", "2026-12-27"), Entry(20, "XYZ", "2026-01-02")]
    panel = scores_panel(Difficulty.HARD, True, table)
    assert ids(panel) == list(SCORES_ROWS) and len(RANK_ROWS) == 5
    assert [r.value for r in panel.rows[:2]] == ["Hard", "On"]
    assert panel.rows[2].label == "1.  ABC   30   2026-12-27"
    assert panel.rows[3].label == "2.  XYZ   20   2026-01-02"
    assert panel.rows[4].label == "3.  ---"
    assert all(r.value is None for r in panel.rows[2:])  # not choices: no arrows
    assert panel.rows[-1].id == BACK and len(panel.rows) <= MAX_ROWS


def test_the_initials_page_has_three_letters_a_save_and_a_skip():
    from snake.menu import INITIALS_ROWS, SAVE_SCORE, initials_panel

    panel = initials_panel("QRS", 12, 3)
    assert ids(panel) == list(INITIALS_ROWS)
    assert [r.value for r in panel.rows[:3]] == ["Q", "R", "S"]
    assert all(r.can_decrease and r.can_increase for r in panel.rows[:3])  # they go round
    assert panel.rows[3].id == SAVE_SCORE and panel.rows[-1].label == "Skip"
    assert "12" in (panel.note or "") and panel.selected == 3 and panel.anchor == "centre"


def test_the_game_over_note_says_how_the_score_compares_with_the_best():
    assert game_panel(Status.LOST, score=7).note == "Final score: 7"
    assert game_panel(Status.LOST, score=7, best=0).note == "Final score: 7"
    assert game_panel(Status.LOST, score=7, best=7).note == "Final score: 7. New best!"
    assert game_panel(Status.LOST, score=7, best=12).note == "Final score: 7. Best: 12"
    assert "New best!" in (game_panel(Status.WON, score=107, best=107).note or "")
