from snake.game import Status
from snake.menu import (
    BACK,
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
    assert values == {"difficulty": "Hard", "sound": "Off", "volume": "30%", BACK: None}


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
