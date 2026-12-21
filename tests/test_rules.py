"""Tests of the game's current behaviour, driven through the Game class."""

import pytest

from conftest import place_food, place_snake


def head(game):
    return (game.snake.x_pos, game.snake.y_pos)


def test_grid_is_12_by_9(m):
    assert len(m.all_grid_cells) == 9
    assert all(len(row) == 12 for row in m.all_grid_cells)


def test_first_cell_rect(m):
    assert m.get_cell_rect(m.all_grid_cells, 0, 0) == (0, 0, 49, 49, 0, 0)


def test_cell_outside_grid_is_none(m):
    assert m.get_cell_rect(m.all_grid_cells, 12, 0) is None
    assert m.get_cell_rect(m.all_grid_cells, 0, 9) is None


def test_new_game_state(m):
    game = m.Game()
    assert head(game) == (6, 4)
    assert len(game.snake.cells_rects) == 1
    assert game.score == 0
    assert not game.running and not game.lost and not game.won
    assert game.food.rect[4:] != (6, 4)


def test_food_never_spawns_on_snake(m, game):
    place_snake(m, game, [(0, 0), (1, 0), (2, 0)])
    for _ in range(50):
        game.food.place_random(game.snake)
        assert game.food.rect not in game.snake.cells_rects


@pytest.mark.parametrize(
    ("direction", "delta", "moves_to_wall"),
    [("right", (1, 0), 6), ("left", (-1, 0), 7), ("down", (0, 1), 5), ("up", (0, -1), 5)],
)
def test_snake_moves_one_cell_and_dies_at_wall(m, game, direction, delta, moves_to_wall):
    place_food(m, game, 0, 8)  # out of the way of every path
    start = head(game)
    game.update_snake_position(direction)
    assert head(game) == (start[0] + delta[0], start[1] + delta[1])
    assert not game.lost

    moves = 1
    while not game.lost:
        game.update_snake_position(direction)
        moves += 1
        assert moves < 30
    assert moves == moves_to_wall
    assert not game.running


def test_eating_grows_scores_and_moves_food(m, game):
    place_food(m, game, 7, 4)
    game.update_snake_position("right")
    assert head(game) == (7, 4)
    assert len(game.snake.cells_rects) == 2
    assert game.score == 1
    assert game.food.rect not in game.snake.cells_rects
    assert game.running


def test_moving_without_food_keeps_length(m, game):
    place_snake(m, game, [(6, 4), (5, 4), (4, 4)])
    place_food(m, game, 0, 0)
    game.update_snake_position("right")
    assert [c[4:] for c in game.snake.cells_rects] == [(7, 4), (6, 4), (5, 4)]


def test_hitting_own_body_loses(m, game):
    place_snake(m, game, [(5, 5), (5, 4), (6, 4), (6, 5), (6, 6)])
    place_food(m, game, 0, 0)
    game.update_snake_position("right")
    assert game.lost
    assert not game.running


def test_filling_the_grid_wins(m, game):
    cells = [(x, y) for y in range(9) for x in range(12)]
    cells.remove((11, 8))
    # Snake covers every cell but one, head next to the last one; food is on it.
    ordered = [(10, 8), *[c for c in cells if c != (10, 8)]]
    place_snake(m, game, ordered)
    place_food(m, game, 11, 8)
    game.update_snake_position("right")
    assert game.won
    assert not game.running
    assert game.score == 1


def test_restart_resets_state(m, game):
    game.update_snake_position("up")
    game.score = 5
    game.lost = True
    game.start(running=True)
    assert game.score == 0
    assert not game.lost
    assert head(game) == (6, 4)
