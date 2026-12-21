"""The smooth-motion maths. Pure functions, so no pygame is needed."""

import math

import pytest

from snake.motion import heading, mark_distances, points_at, resample, smooth, snake_path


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


def test_marks_are_spaced_evenly_from_just_behind_the_head():
    assert mark_distances(spacing=0.9, length=4.0) == pytest.approx([1.0, 1.9, 2.8, 3.7])


def test_marks_do_not_depend_on_where_the_snake_is_in_its_move():
    # They are measured from the head, so they ride with the body however far it has moved.
    assert mark_distances(0.9, 6.0) == mark_distances(0.9, 6.0)
    longer = mark_distances(0.9, 9.0)
    assert longer[: len(mark_distances(0.9, 6.0))] == mark_distances(0.9, 6.0)


def test_no_mark_near_the_tail_tip_and_none_on_a_short_snake():
    assert all(d < 4.0 - 0.2 for d in mark_distances(0.9, 4.0))
    assert mark_distances(0.9, 1.0) == []


def test_points_at_follow_the_path_round_a_corner():
    path = [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)]
    points = points_at(path, [0.0, 1.0, 2.0, 3.5, 4.0])
    assert points == [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (2.0, 1.5), (2.0, 2.0)]


def test_points_at_ignores_distances_beyond_the_end():
    assert points_at([(0.0, 0.0), (1.0, 0.0)], [0.5, 3.0]) == [(0.5, 0.0)]


# --- which way the head points -------------------------------------------------------------


def test_heading_of_a_straight_snake():
    assert heading([(5.0, 2.0), (4.0, 2.0), (3.0, 2.0)], (0.0, 0.0)) == pytest.approx((1.0, 0.0))
    assert heading([(5.0, 2.0), (5.0, 3.0), (5.0, 4.0)], (0.0, 0.0)) == pytest.approx((0.0, -1.0))


def test_heading_turns_gradually_round_a_corner():
    # Head first: just up from a corner, the path before it running along to the right.
    def at(head_y):
        return heading(smooth([(2.0, head_y), (2.0, 2.0), (3.0, 2.0), (4.0, 2.0)]), (0.0, 0.0))

    just_past = at(1.9)
    assert just_past[0] < -0.2 and just_past[1] < -0.2  # still part-way round, pointing up and left
    assert math.hypot(*just_past) == pytest.approx(1.0)
    assert at(0.0) == pytest.approx((0.0, -1.0))  # well clear of the corner: straight up


def test_heading_of_a_single_point_is_the_fallback():
    assert heading([(3.5, 3.5)], (0.0, -1.0)) == (0.0, -1.0)


def test_heading_of_a_path_shorter_than_the_look_back_uses_its_end():
    assert heading([(3.6, 2.5), (3.5, 2.5)], (0.0, 0.0)) == pytest.approx((1.0, 0.0))
