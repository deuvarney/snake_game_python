"""Tests of the game's rules, driven through the Game class."""

import random

import pytest

from snake import constants as c
from snake.game import Direction, Game, Status
from snake.layout import cell_rects


def move(game, direction):
    game.steer(direction)
    game.step()


def test_grid_is_12_by_9(grid):
    assert (grid.columns, grid.rows) == (12, 9)


def test_first_cell_rect():
    rects = cell_rects(c.SCREEN_SIZE, c.LINE_WIDTH, c.CELL_SIZE)
    assert rects[0][0] == (0, 0, 49, 49)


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


def test_eating_grows_scores_and_moves_food(game):
    game.food = (7, 4)
    move(game, Direction.RIGHT)
    assert game.head == (7, 4)
    assert len(game.snake) == 2
    assert game.score == 1
    assert game.food not in game.snake
    assert game.running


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


def test_rules_and_layout_do_not_import_pygame():
    import subprocess
    import sys

    code = "import sys, snake.game, snake.layout; sys.exit('pygame' in sys.modules)"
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
    assert game.grew
