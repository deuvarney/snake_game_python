"""The smooth-motion maths. Pure functions, so no pygame is needed."""

import math

import pytest

from snake.motion import mark_distances, points_at, resample, smooth, snake_path


def length(points):
    return sum(math.dist(a, b) for a, b in zip(points, points[1:], strict=False))


def approx_points(points):
    return [pytest.approx(p) for p in points]


def test_path_at_start_of_move_is_the_old_snake():
    previous = [(3, 2), (2, 2), (1, 2)]
    current = [(4, 2), (3, 2), (2, 2)]
    path = snake_path(previous, current, 0.0, grew=False)
    assert path[0] == pytest.approx((3.5, 2.5))
    assert path[-1] == pytest.approx((1.5, 2.5))


def test_path_at_end_of_move_is_the_new_snake():
    previous = [(3, 2), (2, 2), (1, 2)]
    current = [(4, 2), (3, 2), (2, 2)]
    path = snake_path(previous, current, 1.0, grew=False)
    assert path[0] == pytest.approx((4.5, 2.5))
    assert path[-1] == pytest.approx((2.5, 2.5))


def test_head_and_tail_slide_together_so_length_stays_constant():
    previous = [(3, 2), (2, 2), (2, 3), (1, 3)]
    current = [(4, 2), (3, 2), (2, 2), (2, 3)]
    for progress in (0, 0.25, 0.5, 0.75, 1):
        path = snake_path(previous, current, progress, grew=False)
        assert length(path) == pytest.approx(3)


def test_growing_snake_keeps_its_tail_and_gets_longer():
    previous = [(3, 2), (2, 2)]
    current = [(4, 2), (3, 2), (2, 2)]
    start = snake_path(previous, current, 0.0, grew=True)
    end = snake_path(previous, current, 1.0, grew=True)
    assert start[-1] == end[-1] == pytest.approx((2.5, 2.5))
    assert length(start) == pytest.approx(1)
    assert length(end) == pytest.approx(2)


def test_a_one_cell_snake_is_a_point_that_moves():
    path = snake_path([(3, 2)], [(4, 2)], 0.5, grew=False)
    assert path[0] == path[-1] == pytest.approx((4.0, 2.5))


def test_progress_outside_zero_to_one_is_clamped():
    previous, current = [(3, 2), (2, 2)], [(4, 2), (3, 2)]
    assert snake_path(previous, current, 7, False) == snake_path(previous, current, 1, False)
    assert snake_path(previous, current, -1, False) == snake_path(previous, current, 0, False)


def test_path_after_a_finished_move_matches_the_cells_exactly():
    # When a move has finished the path should run through the cell centres.
    previous = [(3, 2), (2, 2), (2, 3)]
    current = [(4, 2), (3, 2), (2, 2)]
    path = snake_path(previous, current, 1.0, grew=False)
    assert path == approx_points([(4.5, 2.5), (3.5, 2.5), (2.5, 2.5)])


def test_smooth_keeps_the_ends_and_cuts_the_corner():
    corner = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]
    out = smooth(corner)
    assert out[0] == (0.0, 0.0)
    assert out[-1] == (1.0, 1.0)
    assert (1.0, 0.0) not in out
    # Every point of the rounded path stays inside the original corner's box.
    assert all(0 <= x <= 1 and 0 <= y <= 1 for x, y in out)


def test_smooth_leaves_a_straight_line_straight():
    out = smooth([(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)])
    assert all(y == 0 for _, y in out)
    assert length(out) == pytest.approx(2)


def test_smooth_does_nothing_to_a_segment():
    assert smooth([(0.0, 0.0), (1.0, 1.0)]) == [(0.0, 0.0), (1.0, 1.0)]


def test_resample_spaces_points_evenly_and_keeps_both_ends():
    out = resample([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)], 0.25)
    assert out[0] == (0.0, 0.0)
    assert out[-1] == (1.0, 1.0)
    gaps = [math.dist(a, b) for a, b in zip(out, out[1:], strict=False)]
    assert max(gaps) == pytest.approx(0.25, abs=1e-9)
    assert len(out) == 9


def test_resample_of_a_point_is_that_point():
    assert resample([(2.0, 2.0), (2.0, 2.0)], 0.1) == [(2.0, 2.0)]


# --- markings on the back ----------------------------------------------------------------


def test_marks_are_spaced_evenly_along_the_snake():
    marks = mark_distances(travelled=5.3, spacing=1.0, length=4.0)
    assert marks == pytest.approx([0.3, 1.3, 2.3, 3.3])


def test_marks_slide_back_from_the_head_as_the_snake_travels():
    before = mark_distances(5.3, 1.0, 4.0)
    after = mark_distances(5.5, 1.0, 4.0)
    assert after[:4] == pytest.approx([d + 0.2 for d in before[:4]])


def test_a_mark_that_leaves_the_tail_is_replaced_by_one_leaving_the_head():
    marks = mark_distances(5.95, 1.0, 4.0)
    assert marks[0] == pytest.approx(0.95)
    marks = mark_distances(6.0, 1.0, 4.0)
    assert marks[0] == pytest.approx(0.0)  # a new mark has just come out of the head


def test_points_at_follow_the_path_round_a_corner():
    path = [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)]
    points = points_at(path, [0.0, 1.0, 2.0, 3.5, 4.0])
    assert points == [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (2.0, 1.5), (2.0, 2.0)]


def test_points_at_ignores_distances_beyond_the_end():
    assert points_at([(0.0, 0.0), (1.0, 0.0)], [0.5, 3.0]) == [(0.5, 0.0)]
