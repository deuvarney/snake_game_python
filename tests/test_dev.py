"""Developer options: parsing them, and the long snake they can start with."""

import pytest

from snake import dev
from snake.dev import DevOptions, long_snake, parse_args, parse_query, serpentine
from snake.game import Direction, Grid


def test_no_options_is_the_ordinary_game():
    options = DevOptions()
    assert not options.enabled
    assert (options.seed, options.length, options.food, options.slow, options.debug) == (
        None,
        1,
        None,
        1.0,
        False,
    )
    assert parse_args([]) == options and parse_query("") == options and parse_query(None) == options


def test_the_command_line_sets_each_option():
    options = parse_args(
        ["--seed", "7", "--length", "30", "--food", "3,4", "--slow", "4", "--debug"]
    )
    assert options == DevOptions(seed=7, length=30, food=(3, 4), slow=4.0, debug=True)
    assert options.enabled


def test_an_unknown_command_line_argument_is_an_error():
    with pytest.raises(SystemExit):
        parse_args(["--nonsense"])


def test_the_address_sets_each_option():
    options = parse_query("?seed=7&length=30&food=3,4&slow=4&debug=1")
    assert options == DevOptions(seed=7, length=30, food=(3, 4), slow=4.0, debug=True)


@pytest.mark.parametrize(
    "query",
    [
        "?seed=abc",
        "?length=0&slow=0.5",
        "?length=-3",
        "?food=3",
        "?food=a,b",
        "?food=1,2,3",
        "?slow=nan",
        "?slow=oops",
        "?debug=0",
        "?debug=false",
        "?unrelated=1&seed=",
    ],
)
def test_a_bad_value_in_the_address_means_the_default(query):
    assert parse_query(query) == DevOptions()


def test_slow_motion_has_a_limit_so_a_typo_does_not_stop_the_game():
    assert parse_query("?slow=100000").slow == dev.MAX_SLOW
    assert parse_query("?slow=2.5").slow == 2.5


# --- the long snake -------------------------------------------------------------------------------

GRID = Grid(12, 9)


def test_the_serpentine_visits_every_cell_once_and_each_step_is_one_cell():
    path = serpentine(GRID)
    assert sorted(path) == sorted(GRID.positions())
    assert all(
        abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(path, path[1:], strict=False)
    )


def test_a_length_of_one_is_the_ordinary_start():
    assert long_snake(GRID, 1) is None
    assert long_snake(GRID, 0) is None
    assert long_snake(GRID, -5) is None


@pytest.mark.parametrize("length", [2, 3, 12, 13, 30, 60, 107])
def test_a_long_snake_is_joined_on_the_board_and_faces_a_free_cell(length):
    made = long_snake(GRID, length)
    assert made is not None
    snake, direction = made
    assert len(snake) == length == len(set(snake))
    assert all(GRID.contains(p) for p in snake)
    assert all(
        abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(snake, snake[1:], strict=False)
    )
    ahead = (snake[0][0] + direction.value[0], snake[0][1] + direction.value[1])
    assert GRID.contains(ahead) and ahead not in snake
    assert (
        direction is not Direction((snake[0][0] - snake[1][0], snake[0][1] - snake[1][1])).opposite
    )


def test_a_snake_cannot_fill_the_whole_board():
    made = long_snake(GRID, 5000)
    assert made is not None
    snake, _ = made
    assert len(snake) == GRID.columns * GRID.rows - 1
