"""The leaderboard's tables: adding, ordering, and loading damaged data."""

import json

import pytest

from snake.scores import (
    DEFAULT_INITIALS,
    TABLE_SIZE,
    Entry,
    Scores,
    board_key,
    clean_initials,
    load_scores,
    save_scores,
)
from snake.storage import FileStore, MemoryStore

DATE = "2026-12-27"


def filled(*scores, key="regular"):
    table = Scores()
    for score in scores:
        table.add(key, score, "AAA", DATE)
    return table


def test_a_new_board_is_empty():
    scores = Scores()
    assert scores.table("regular") == [] and scores.best("regular") == 0


def test_boards_are_kept_apart_by_difficulty_and_speed_up():
    assert board_key("regular", False) == "regular"
    assert board_key("regular", True) != board_key("regular", False)
    assert board_key("hard", False) != board_key("regular", False)
    scores = Scores()
    scores.add(board_key("easy", False), 9, "AAA", DATE)
    assert scores.best(board_key("easy", False)) == 9
    assert scores.best(board_key("hard", False)) == 0 == scores.best(board_key("easy", True))


def test_scores_are_kept_best_first_with_the_place_they_got():
    scores = Scores()
    assert scores.add("regular", 10, "AAA", DATE) == 0
    assert scores.add("regular", 30, "BBB", DATE) == 0
    assert scores.add("regular", 20, "CCC", DATE) == 1
    assert [e.score for e in scores.table("regular")] == [30, 20, 10]
    assert scores.best("regular") == 30


def test_an_equal_score_goes_below_the_earlier_one():
    scores = Scores()
    scores.add("regular", 10, "OLD", DATE)
    assert scores.add("regular", 10, "NEW", DATE) == 1
    assert [e.initials for e in scores.table("regular")] == ["OLD", "NEW"]


def test_nothing_is_kept_beyond_the_table_size_and_the_lowest_falls_off():
    scores = filled(*range(10, 10 + TABLE_SIZE))
    assert len(scores.table("regular")) == TABLE_SIZE
    assert scores.add("regular", 100, "TOP", DATE) == 0
    assert len(scores.table("regular")) == TABLE_SIZE
    assert 10 not in [e.score for e in scores.table("regular")]


def test_a_score_qualifies_if_there_is_room_or_it_beats_the_lowest():
    assert not Scores().qualifies("regular", 0)
    assert Scores().qualifies("regular", 1)
    full = filled(*range(10, 10 + TABLE_SIZE))  # lowest is 10
    assert not full.qualifies("regular", 10)  # a tie with the lowest does not get in
    assert not full.qualifies("regular", 5)
    assert full.qualifies("regular", 11)
    assert full.add("regular", 5, "AAA", DATE) is None
    assert full.add("regular", 0, "AAA", DATE) is None
    assert full.table("regular")[-1].score == 10


def test_table_returns_a_copy():
    scores = filled(5)
    scores.table("regular").clear()
    assert scores.best("regular") == 5


def test_initials_are_three_capital_letters_or_the_default():
    assert clean_initials("ABC") == "ABC"
    for bad in ("abc", "AB", "ABCD", "A1C", "", None, 123, "A C"):
        assert clean_initials(bad) == DEFAULT_INITIALS
    scores = Scores()
    scores.add("regular", 3, "no", DATE)
    assert scores.table("regular")[0].initials == DEFAULT_INITIALS


def test_scores_survive_saving_and_loading():
    store = MemoryStore()
    scores = filled(30, 10)
    scores.add("hard+", 7, "ZED", "2026-01-02")
    save_scores(scores, store)
    loaded = load_scores(store)
    assert loaded.table("regular") == scores.table("regular")
    assert loaded.table("hard+") == [Entry(7, "ZED", "2026-01-02")]


def test_scores_are_saved_to_a_file_the_safe_way(tmp_path):
    store = FileStore(tmp_path / "scores.json")
    save_scores(filled(4), store)
    assert json.loads((tmp_path / "scores.json").read_text())["tables"]["regular"][0]["score"] == 4
    assert [p.name for p in tmp_path.iterdir()] == ["scores.json"]


def test_there_is_nothing_to_load_from_no_store_or_an_empty_one():
    assert load_scores(None).tables == {}
    assert load_scores(MemoryStore()).tables == {}
    save_scores(filled(4), None)  # nowhere to keep them: no complaint


@pytest.mark.parametrize(
    "text",
    ["not json", "[]", "null", '"x"', "{}", '{"tables": 5}', '{"tables": {"regular": 5}}', "\x00"],
)
def test_damaged_data_means_an_empty_table(text):
    assert load_scores(MemoryStore(text)).tables == {}


def test_bad_entries_are_dropped_and_the_good_ones_kept():
    data = {
        "tables": {
            "regular": [
                {"score": 12, "initials": "abc", "date": "2026-12-27"},  # lowercase: the default
                {"score": "12", "initials": "AAA", "date": DATE},
                {"score": True, "initials": "AAA", "date": DATE},
                {"score": -4, "initials": "AAA", "date": DATE},
                {"score": 0, "initials": "AAA", "date": DATE},
                {"score": 10**9, "initials": "AAA", "date": DATE},
                {"score": 20, "initials": "XYZ", "date": "yesterday"},  # date dropped
                "nonsense",
                None,
            ],
            "other": "not a list",
            "empty": [],
        }
    }
    table = load_scores(MemoryStore(json.dumps(data))).table("regular")
    assert table == [Entry(20, "XYZ", ""), Entry(12, DEFAULT_INITIALS, DATE)]
    assert load_scores(MemoryStore(json.dumps(data))).tables.keys() == {"regular"}


def test_a_file_that_is_out_of_order_or_too_long_is_put_right():
    rows = [{"score": s, "initials": "AAA", "date": DATE} for s in (3, 9, 1, 7, 5, 8, 2)]
    table = load_scores(MemoryStore(json.dumps({"tables": {"regular": rows}}))).table("regular")
    assert [e.score for e in table] == [9, 8, 7, 5, 3]


def test_clear_forgets_every_board():
    scores = Scores()
    scores.add("regular", 5, "AAA", "2026-01-01")
    scores.add("hard+", 3, "BBB", "2026-01-02")
    assert not scores.is_empty()
    scores.clear()
    assert scores.is_empty() and scores.tables == {} and scores.best("regular") == 0


def test_a_new_table_is_empty():
    assert Scores().is_empty()
