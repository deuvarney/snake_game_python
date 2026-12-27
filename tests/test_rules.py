"""Tests of the game's rules, driven through the Game class."""

import random

import pytest

from snake import constants as c
from snake.game import Direction, Event, Game, Grid, Status


def move(game, direction):
    game.steer(direction)
    game.step()


def test_grid_is_12_by_9(grid):
    assert (grid.columns, grid.rows) == (12, 9)


def test_cell_outside_grid(grid):
    assert not grid.contains((12, 0))
    assert not grid.contains((0, 9))
    assert not grid.contains((-1, 0))
    assert grid.contains((11, 8))


def test_new_game_state(grid):
    game = Game(grid, c.START_POSITION, random.Random(1))
    assert game.head == (6, 4)
    assert len(game.snake) == 1
    assert game.score == 0
    assert game.status is Status.READY
    assert game.food != (6, 4)


def test_food_never_spawns_on_snake(game):
    game.snake = [(0, 0), (1, 0), (2, 0)]
    for _ in range(50):
        game.food = game._random_free_cell()
        assert game.food not in game.snake


@pytest.mark.parametrize(
    ("direction", "delta", "moves_to_wall"),
    [
        (Direction.RIGHT, (1, 0), 6),
        (Direction.LEFT, (-1, 0), 7),
        (Direction.DOWN, (0, 1), 5),
        (Direction.UP, (0, -1), 5),
    ],
)
def test_snake_moves_one_cell_and_dies_at_wall(game, direction, delta, moves_to_wall):
    game.food = (0, 8)  # out of the way of every path
    start = game.head
    move(game, direction)
    assert game.head == (start[0] + delta[0], start[1] + delta[1])
    assert game.status is Status.PLAYING

    moves = 1
    while game.status is Status.PLAYING:
        game.step()
        moves += 1
        assert moves < 30
    assert moves == moves_to_wall
    assert game.status is Status.LOST
    assert not game.running


def test_eating_scores_and_moves_the_food(game):
    game.food = (7, 4)
    move(game, Direction.RIGHT)
    assert game.head == (7, 4)
    assert game.score == 1
    assert game.food != (7, 4)
    assert game.food not in game.snake
    assert game.running


# --- digestion: a meal travels down the body and the snake grows when it reaches the tail -----


def test_eating_does_not_lengthen_the_snake_at_once(game):
    game.snake = [(5, 4), (4, 4), (3, 4)]
    game.food = (6, 4)
    move(game, Direction.RIGHT)
    assert len(game.snake) == 3
    assert game.meals == [0]  # the meal is at the head
    assert not game.grew


def test_the_meal_moves_one_cell_down_the_body_per_move(game):
    game.snake = [(5, 4), (4, 4), (3, 4)]
    game.food = (6, 4)
    move(game, Direction.RIGHT)
    game.food = (0, 8)
    game.step()
    assert game.meals == [1]
    game.step()
    assert game.meals == [2]


def test_the_snake_grows_when_the_meal_reaches_the_tail(game):
    game.snake = [(5, 4), (4, 4), (3, 4)]
    game.food = (6, 4)
    move(game, Direction.RIGHT)
    game.food = (0, 8)
    game.step()
    game.step()
    assert len(game.snake) == 3  # not yet
    game.step()
    assert len(game.snake) == 4
    assert game.grew
    assert game.meals == []
    game.step()
    assert len(game.snake) == 4
    assert not game.grew


def test_a_one_cell_snake_grows_on_the_move_after_eating(game):
    game.food = (7, 4)
    move(game, Direction.RIGHT)
    assert len(game.snake) == 1
    game.food = (0, 8)
    game.step()
    assert len(game.snake) == 2


def test_two_meals_stay_in_order_and_are_delivered_one_after_the_other(game):
    game.snake = [(5, 4), (4, 4), (3, 4)]
    game.food = (6, 4)
    move(game, Direction.RIGHT)
    game.food = (7, 4)
    game.step()  # eats again
    assert game.meals == [0, 1]
    game.food = (0, 8)
    lengths = []
    for _ in range(6):
        game.step()
        lengths.append(len(game.snake))
    # The second meal has a cell further to go once the first has lengthened the snake.
    assert lengths == [3, 4, 4, 5, 5, 5]
    assert game.meals == []
    assert game.score == 2


def test_the_tail_cell_is_not_free_when_the_tail_is_about_to_stay(game):
    # A meal sits in the tail's cell, so the tail won't move on this step.
    game.snake = [(6, 4), (6, 5), (5, 5), (5, 4)]
    game.direction = Direction.UP
    game.meals = [3]
    game.food = (0, 0)
    move(game, Direction.LEFT)  # into the tail's cell
    assert game.status is Status.LOST


def test_a_new_game_has_no_meals(game):
    game.food = (7, 4)
    move(game, Direction.RIGHT)
    assert game.meals
    game.start()
    assert game.meals == []


def test_moving_without_food_keeps_length(game):
    game.snake = [(6, 4), (5, 4), (4, 4)]
    game.food = (0, 0)
    move(game, Direction.RIGHT)
    assert game.snake == [(7, 4), (6, 4), (5, 4)]


def test_hitting_own_body_loses(game):
    game.snake = [(5, 5), (5, 4), (6, 4), (6, 5), (6, 6)]
    game.food = (0, 0)
    move(game, Direction.RIGHT)
    assert game.status is Status.LOST
    assert not game.running


def test_filling_the_grid_wins(game, grid):
    # The snake covers every cell but one, its head next to the last one, which holds the food.
    cells = [p for p in grid.positions() if p not in {(10, 8), (11, 8)}]
    game.snake = [(10, 8), *cells]
    game.food = (11, 8)
    move(game, Direction.RIGHT)
    assert game.status is Status.WON
    assert not game.running
    assert game.score == 1


def test_restart_resets_state(game):
    move(game, Direction.UP)
    game.score = 5
    game.status = Status.LOST
    game.start()
    assert game.score == 0
    assert game.status is Status.PLAYING
    assert game.head == (6, 4)


def test_the_pure_modules_do_not_import_pygame():
    import subprocess
    import sys

    modules = "game layout motion face particles synth settings menu storage graphics stats touch shape palette dev scores fullscreen keys".split()
    code = (
        "import sys, " + ", ".join(f"snake.{m}" for m in modules) + ";"
        " sys.exit('pygame' in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, env={"PYTHONPATH": "src"}
    )
    assert result.returncode == 0


def test_snake_may_move_into_the_cell_its_tail_is_leaving(game):
    # Head at (6, 4) chasing its own tail at (5, 4) round a 2x2 block.
    game.snake = [(6, 4), (6, 5), (5, 5), (5, 4)]
    game.direction = Direction.UP  # it arrived at (6, 4) from (6, 5)
    game.food = (0, 0)
    move(game, Direction.LEFT)
    assert game.status is Status.PLAYING
    assert game.snake == [(5, 4), (6, 4), (6, 5), (5, 5)]


# --- turns: buffering and reversal -----------------------------------------------------


def test_turns_are_queued_and_made_one_per_move(game):
    game.steer(Direction.UP)
    game.steer(Direction.LEFT)
    game.step()
    assert game.head == (6, 3)
    game.step()
    assert game.head == (5, 3)


def test_a_steer_does_nothing_until_the_next_move(game):
    game.steer(Direction.UP)
    assert game.head == (6, 4)
    assert game.direction is Direction.RIGHT


def test_only_two_turns_are_buffered(game):
    game.steer(Direction.UP)
    game.steer(Direction.LEFT)
    game.steer(Direction.DOWN)  # dropped
    game.step()
    game.step()
    game.step()
    assert game.head == (4, 3)  # up, left, left: the third turn never happened


def test_steering_the_way_the_snake_already_goes_is_ignored(game):
    game.steer(Direction.RIGHT)
    game.steer(Direction.UP)
    game.steer(Direction.LEFT)  # buffer would be full had RIGHT been queued
    game.step()
    game.step()
    assert game.head == (5, 3)


def test_snake_cannot_reverse_onto_itself(game):
    game.snake = [(6, 4), (5, 4)]
    game.steer(Direction.LEFT)
    game.step()
    assert game.status is Status.PLAYING
    assert game.head == (7, 4)


def test_reversal_is_judged_against_the_last_queued_turn(game):
    game.snake = [(6, 4), (5, 4)]
    game.steer(Direction.UP)
    game.steer(Direction.DOWN)  # straight back on the queued UP
    game.step()
    game.step()
    assert game.head == (6, 2)


def test_a_single_cell_snake_may_turn_round(game):
    game.steer(Direction.LEFT)
    game.step()
    assert game.head == (5, 4)


def test_steer_is_ignored_when_not_playing(game):
    game.status = Status.LOST
    game.steer(Direction.UP)
    assert not game.turns


def test_a_new_game_starts_with_no_queued_turns(game):
    game.steer(Direction.UP)
    game.start()
    assert not game.turns
    assert game.direction is Direction.RIGHT


def test_previous_snake_and_growth_are_recorded(game):
    game.food = (0, 0)
    game.step()
    assert game.previous_snake == [(6, 4)]
    assert game.snake == [(7, 4)]
    assert not game.grew
    game.food = (8, 4)
    game.step()
    assert game.previous_snake == [(7, 4)]
    assert not game.grew  # eating is not growing: the meal is only at the head
    game.food = (0, 8)
    game.step()
    assert game.previous_snake == [(8, 4)]
    assert game.snake == [(9, 4), (8, 4)]
    assert game.grew  # the meal reached the tail, so the tail stayed


def test_eating_with_room_left_for_the_snake_to_grow_does_not_win_yet(game, grid):
    # The snake covers all but two cells (the food's, and a spare one).
    spare = (11, 8)
    body = [p for p in grid.positions() if p not in {(10, 8), (9, 8), spare}]
    game.snake = [(9, 8), *body]
    tail = game.snake[-1]
    game.food = (10, 8)
    move(game, Direction.RIGHT)
    assert game.status is Status.PLAYING
    assert game.meals == [0]
    assert game.food in {spare, tail}  # the free cells: the spare one and the tail's, just left


# --- pausing ---------------------------------------------------------------------------------


def test_pausing_stops_the_snake_and_resuming_carries_on(game):
    game.pause()
    assert game.status is Status.PAUSED
    assert game.paused and not game.running
    game.step()
    assert game.head == (6, 4)
    game.resume()
    assert game.running
    game.step()
    assert game.head == (7, 4)


def test_toggle_pause_goes_both_ways(game):
    game.toggle_pause()
    assert game.paused
    game.toggle_pause()
    assert game.running


def test_only_a_game_in_progress_can_be_paused_or_resumed(grid):
    fresh = Game(grid, c.START_POSITION, random.Random(1))
    fresh.pause()
    assert fresh.status is Status.READY
    fresh.resume()
    assert fresh.status is Status.READY
    fresh.status = Status.LOST
    fresh.toggle_pause()
    assert fresh.status is Status.LOST


def test_turns_are_ignored_while_paused(game):
    game.pause()
    game.steer(Direction.UP)
    assert not game.turns


def test_a_queued_turn_survives_a_pause(game):
    game.steer(Direction.UP)
    game.pause()
    game.resume()
    game.step()
    assert game.head == (6, 3)


# --- events, for sound and effects -----------------------------------------------------------


def test_a_quiet_move_has_no_events(game):
    game.food = (0, 8)
    game.step()
    assert game.take_events() == []


def test_turning_eating_dying_and_winning_are_reported(game, grid):
    game.food = (0, 8)
    game.steer(Direction.UP)
    game.step()
    assert game.take_events() == [Event.TURNED]

    game.food = (6, 2)
    game.step()
    assert game.take_events() == [Event.ATE]

    game.snake = [(6, 0)]
    game.food = (0, 8)
    game.step()  # off the top
    assert game.take_events() == [Event.DIED]

    game.start()
    cells = [p for p in grid.positions() if p not in {(10, 8), (11, 8)}]
    game.snake = [(10, 8), *cells]
    game.food = (11, 8)
    game.steer(Direction.RIGHT)
    game.step()
    assert game.take_events() == [Event.ATE, Event.WON]


def test_events_are_handed_over_once(game):
    game.food = (7, 4)
    game.step()
    assert game.take_events() == [Event.ATE]
    assert game.take_events() == []


def test_a_new_game_forgets_old_events(game):
    game.food = (7, 4)
    game.step()
    game.start()
    assert game.take_events() == []


# --- starting from somewhere else (developer mode) ---------------------------------------------------


def test_a_game_can_start_with_a_given_snake_direction_and_food():
    game = Game(Grid(6, 4), (0, 0), random.Random(1))
    game.start([(3, 1), (2, 1), (1, 1)], Direction.UP, (3, 0))
    assert game.snake == [(3, 1), (2, 1), (1, 1)] == game.previous_snake
    assert game.direction is Direction.UP and game.food == (3, 0)
    assert game.status is Status.PLAYING and game.score == 0
    game.step()
    assert game.score == 1 and game.head == (3, 0)


def test_a_given_snake_without_food_gets_food_on_a_free_cell():
    game = Game(Grid(6, 4), (0, 0), random.Random(1))
    game.start([(3, 1), (2, 1)], Direction.RIGHT)
    assert game.food is not None and game.food not in game.snake


def test_food_alone_can_be_given_for_the_ordinary_start():
    game = Game(Grid(6, 4), (2, 2), random.Random(1))
    game.start(food=(5, 3))
    assert game.snake == [(2, 2)] and game.food == (5, 3) and game.direction is Direction.RIGHT


@pytest.mark.parametrize(
    "snake",
    [[], [(0, 0), (2, 0)], [(0, 0), (1, 0), (0, 0)], [(5, 0), (6, 0)], [(0, 0), (1, 1)]],
)
def test_a_snake_that_does_not_fit_is_refused(snake):
    game = Game(Grid(6, 4), (0, 0), random.Random(1))
    with pytest.raises(ValueError):
        game.start(snake, Direction.RIGHT)


@pytest.mark.parametrize("food", [(1, 0), (6, 0), (0, 4), (-1, 0)])
def test_food_on_the_snake_or_off_the_board_is_refused(food):
    game = Game(Grid(6, 4), (0, 0), random.Random(1))
    with pytest.raises(ValueError):
        game.start([(1, 0), (0, 0)], Direction.RIGHT, food)


def test_the_last_free_cell_of_a_long_snake_is_a_win():
    """The check developer mode is for: a snake one short of the board, eating the last food."""
    grid = Grid(4, 3)
    game = Game(grid, (0, 0), random.Random(1))
    path = [(x, y) for y in range(3) for x in (range(4) if y % 2 == 0 else range(3, -1, -1))]
    game.start(list(reversed(path[:-1])), Direction.RIGHT, path[-1])
    game.step()
    assert game.status is Status.WON
