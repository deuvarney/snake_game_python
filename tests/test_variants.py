import random

import pytest

from snake import game as rules
from snake.game import BONUS_EVERY, BONUS_MOVES, BONUS_POINTS, Direction, Game, Grid, Status


def make(**options):
    return Game(Grid(12, 9), (5, 4), random.Random(3), **options)


def run(game, moves):
    for _ in range(moves):
        game.step()


# --- wrap-around walls ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("direction", "snake", "arrives"),
    [
        (Direction.RIGHT, [(11, 4)], (0, 4)),
        (Direction.LEFT, [(0, 4)], (11, 4)),
        (Direction.UP, [(5, 0)], (5, 8)),
        (Direction.DOWN, [(5, 8)], (5, 0)),
    ],
)
def test_with_wrap_a_wall_is_a_door_to_the_other_side(direction, snake, arrives):
    game = make(wrap=True)
    game.start(snake, direction, food=(2, 2))
    game.step()
    assert game.status is Status.PLAYING and game.head == arrives


def test_without_wrap_the_same_move_is_fatal():
    game = make()
    game.start([(11, 4)], Direction.RIGHT, food=(2, 2))
    game.step()
    assert game.status is Status.LOST


def test_wrap_still_loses_to_the_snake_itself():
    game = make(wrap=True)
    game.start([(5, 4)], Direction.RIGHT, food=(2, 2))
    # a body that curls round the seam: the head's next cell, across the edge, is part of it
    game.snake = [(11, 4), (11, 5), (0, 5), (0, 4), (0, 3)]
    game.step()
    assert game.status is Status.LOST


def test_wrap_lets_the_head_into_the_cell_the_tail_is_leaving():
    game = make(wrap=True)
    game.start([(5, 4)], Direction.RIGHT, food=(2, 2))
    game.snake = [(11, 4), (11, 5), (0, 5), (0, 4)]
    game.step()
    assert game.status is Status.PLAYING and game.head == (0, 4)


def test_food_can_be_eaten_across_the_seam():
    game = make(wrap=True)
    game.start([(11, 4)], Direction.RIGHT, food=(0, 4))
    game.step()
    assert game.score == 1 and game.last_eaten == (0, 4)


# --- obstacles -----------------------------------------------------------------------------


def test_there_are_no_obstacles_unless_asked_for():
    game = make()
    game.start()
    assert game.obstacles == frozenset()


@pytest.mark.parametrize(("level", "count"), [("few", 5), ("many", 11)])
def test_obstacles_are_scattered_when_a_game_starts(level, count):
    game = make(obstacles=level)
    assert game.obstacles == frozenset()  # not before
    game.start()
    assert len(game.obstacles) == count
    assert all(game.grid.contains(p) for p in game.obstacles)


def test_obstacles_keep_clear_of_the_snake_the_food_and_the_way_ahead():
    for seed in range(40):
        game = Game(Grid(12, 9), (5, 4), random.Random(seed), obstacles="many")
        game.start()
        ahead = {(x, y) for x in range(4, 10) for y in range(3, 6)}
        assert not game.obstacles & ahead, seed
        assert game.food not in game.obstacles and game.head not in game.obstacles


def test_obstacles_never_cut_the_board_in_two():
    for seed in range(60):
        for wrap in (False, True):
            game = Game(Grid(8, 13), (3, 6), random.Random(seed), wrap=wrap, obstacles="many")
            game.start()
            assert game._connected(set(game.obstacles)), (seed, wrap)


def test_hitting_an_obstacle_ends_the_game():
    game = make(obstacles="few")
    game.start([(5, 4)], Direction.RIGHT, food=(0, 0))
    game.obstacles = frozenset({(6, 4)})
    game.step()
    assert game.status is Status.LOST


def test_food_never_lands_on_an_obstacle():
    game = make(obstacles="many")
    game.start()
    for _ in range(30):
        assert game._random_free_cell() not in game.obstacles


def test_a_win_is_the_board_less_its_obstacles():
    game = Game(Grid(3, 1), (0, 0), random.Random(1), obstacles="off")
    game.start([(0, 0)], Direction.RIGHT, food=(1, 0))
    game.obstacles = frozenset({(2, 0)})
    assert game.open_cells == 2
    game.step()  # eats at (1, 0): the snake and its meal fill the two open cells
    assert game.status is Status.WON


def test_a_given_snake_and_food_are_respected_with_obstacles():
    game = make(obstacles="many")
    game.start([(2, 2), (1, 2)], Direction.RIGHT, food=(7, 7))
    assert game.food == (7, 7) and (2, 2) not in game.obstacles and (1, 2) not in game.obstacles
    assert (7, 7) not in game.obstacles


# --- bonus food ----------------------------------------------------------------------------


def feed(game, times):
    """Eat `times` foods in a row by putting each one in front of the head."""
    for _ in range(times):
        game.direction = Direction.RIGHT
        game.snake = [(2, 4)]
        game.previous_snake = [(2, 4)]
        game.meals = []
        game.food = (3, 4)
        game.step()


def test_no_bonus_unless_asked_for():
    game = make()
    game.start()
    feed(game, BONUS_EVERY * 2)
    assert game.bonus is None


def test_a_bonus_appears_after_every_few_foods_and_goes_when_its_time_is_up():
    game = make(bonus=True)
    game.start()
    feed(game, BONUS_EVERY - 1)
    assert game.bonus is None
    feed(game, 1)
    assert game.bonus is not None and game.bonus_left == BONUS_MOVES
    assert game.bonus != game.food and game.bonus not in game.snake
    game.snake = [(0, 0)]
    game.food = (11, 8)
    game.bonus = (11, 0)
    game.bonus_left = 2
    game.direction = Direction.DOWN
    game.step()
    assert game.bonus is not None and game.bonus_left == 1
    game.step()
    assert game.bonus is None  # nobody got it


def test_eating_the_bonus_scores_more_and_grows_the_snake_without_new_food():
    game = make(bonus=True)
    game.start([(2, 4)], Direction.RIGHT, food=(9, 8))
    game.bonus, game.bonus_left = (3, 4), 5
    game.step()
    assert game.score == BONUS_POINTS and game.bonus_eaten and game.bonus is None
    assert game.food == (9, 8)  # the ordinary food stays where it was
    assert game.meals == [0]  # and it is digested like any meal
    game.step()
    assert not game.bonus_eaten


def test_only_one_bonus_at_a_time():
    game = make(bonus=True)
    game.start()
    feed(game, BONUS_EVERY)
    first = game.bonus
    feed(game, BONUS_EVERY)
    assert game.bonus is not None
    assert first is not None


def test_the_options_default_to_off():
    game = Game(Grid(4, 4), (1, 1))
    assert not game.wrap and game.obstacle_level == "off" and not game.bonus_on
    assert rules.OBSTACLE_SHARE["off"] == 0
