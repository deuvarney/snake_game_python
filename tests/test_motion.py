"""The smooth-motion maths. Pure functions, so no pygame is needed."""

import math

import pytest

from snake import motion
from snake.motion import (
    arc_lengths,
    bulge_scales,
    heading,
    mark_distances,
    points_at,
    resample,
    smooth,
    snake_path,
    stride_indices,
    tail_scale,
    tail_scales,
    trim_path,
)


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


# --- the swelling where a meal is ----------------------------------------------------------


def test_arc_lengths_accumulate_along_the_path():
    assert arc_lengths([(0.0, 0.0), (3.0, 0.0), (3.0, 4.0)]) == [0.0, 3.0, 7.0]


def test_no_meals_means_no_swelling():
    assert bulge_scales([0.0, 1.0, 2.0], [], 5.0) == [1.0, 1.0, 1.0]


def test_the_body_is_widest_at_the_meal_and_normal_far_from_it():
    distances = [i * 0.1 for i in range(0, 81)]
    scales = bulge_scales(distances, [4.0], 8.0)
    widest = max(range(len(scales)), key=scales.__getitem__)
    assert distances[widest] == pytest.approx(4.0, abs=0.05)
    assert scales[widest] == pytest.approx(1.38)
    assert scales[0] == pytest.approx(1.0, abs=0.001)
    assert scales[-1] == pytest.approx(1.0, abs=0.001)


def test_the_swelling_is_smooth():
    distances = [i * 0.05 for i in range(0, 161)]
    scales = bulge_scales(distances, [4.0], 8.0)
    assert max(abs(a - b) for a, b in zip(scales, scales[1:], strict=False)) < 0.05


def test_a_meal_in_the_head_or_at_the_tail_tip_is_not_visible():
    assert max(bulge_scales([0.0, 0.5, 1.0], [0.0], 5.0)) == pytest.approx(1.0)
    assert max(bulge_scales([4.5, 5.0], [5.0], 5.0)) == pytest.approx(1.0)


def test_a_meal_fades_in_leaving_the_head_and_out_arriving_at_the_tail():
    sizes = [max(bulge_scales([m], [m], 6.0)) - 1 for m in (0.0, 0.4, 0.8, 3.0, 5.0, 5.5, 6.0)]
    assert sizes == sorted(sizes[:4]) + sorted(sizes[4:], reverse=True)
    assert sizes[0] == 0 and sizes[-1] == 0


def test_overlapping_meals_do_not_add_up():
    one = bulge_scales([4.0], [4.0], 8.0)
    two = bulge_scales([4.0], [4.0, 4.2], 8.0)
    assert max(two) <= 1.38 + 1e-9
    assert two[0] >= one[0]


# --- trimming the path (the snake fading away) -------------------------------------------


def test_trim_keeps_the_start_and_cuts_at_the_given_length():
    out = trim_path([(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)], 3.0)
    assert out == [(0.0, 0.0), (2.0, 0.0), (2.0, 1.0)]
    assert length(out) == pytest.approx(3.0)


def test_trim_within_the_first_segment():
    assert trim_path([(0.0, 0.0), (4.0, 0.0)], 1.0) == [(0.0, 0.0), (1.0, 0.0)]


def test_trim_longer_than_the_path_changes_nothing():
    path = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]
    assert trim_path(path, 5.0) == path


def test_trim_to_nothing_leaves_just_the_head():
    out = trim_path([(0.0, 0.0), (1.0, 0.0)], 0.0)
    assert out[0] == (0.0, 0.0) and length(out) == 0


def slow_bulge_scales(distances, meals, length, size=0.38, width=0.5):
    """The plain way: every meal against every point."""
    out = []
    for d in distances:
        swell = 0.0
        for meal in meals:
            strength = min(max(meal / 0.8, 0.0), 1.0) * min(max((length - meal) / 1.0, 0.0), 1.0)
            swell = max(swell, strength * math.exp(-(((d - meal) / width) ** 2)))
        out.append(1 + size * swell)
    return out


def test_bulge_scales_agree_with_the_plain_calculation():
    distances = [i * 0.07 for i in range(300)]  # a 21-cell snake, drawn densely
    meals = [-0.3, 0.0, 0.4, 3.0, 3.2, 9.1, 17.0, 20.5, 20.9, 25.0]
    fast = bulge_scales(distances, meals, distances[-1])
    slow = slow_bulge_scales(distances, meals, distances[-1])
    assert fast == pytest.approx(slow, abs=1e-6)


def test_bulge_scales_leave_the_body_alone_far_from_a_meal():
    scales = bulge_scales([i * 0.1 for i in range(100)], [2.0], 10.0)
    assert scales[-1] == 1.0 and scales[0] == pytest.approx(1.0, abs=1e-6)
    assert max(scales) > 1.3


def test_stride_indices_take_every_nth_and_always_the_last():
    assert stride_indices(10, 3) == [0, 3, 6, 9]
    assert stride_indices(11, 3) == [0, 3, 6, 9, 10]
    assert stride_indices(5, 1) == [0, 1, 2, 3, 4]
    assert stride_indices(1, 4) == [0]
    assert stride_indices(0, 2) == []


# --- the tail's taper -----------------------------------------------------------------------------


def test_the_body_is_full_width_until_the_taper_begins():
    assert tail_scale(0.0, 10.0, 1.6, 0.1) == 1.0
    assert tail_scale(8.4, 10.0, 1.6, 0.1) == pytest.approx(1.0)


def test_the_width_is_smallest_at_the_last_point_and_never_grows_towards_it():
    distances = [i * 0.05 for i in range(201)]  # a path 10 cells long
    scales = tail_scales(distances, 10.0, 1.6, 0.1)
    assert scales[-1] == pytest.approx(0.1) == min(scales)
    assert all(later <= earlier for earlier, later in zip(scales, scales[1:], strict=False))


def test_the_taper_is_a_straight_line_so_the_end_is_a_triangle():
    halfway = tail_scale(10.0 - 0.8, 10.0, 1.6, 0.1)
    assert halfway == pytest.approx((1.0 + 0.1) / 2)
    quarter = tail_scale(10.0 - 1.2, 10.0, 1.6, 0.1)  # a quarter of the way into the taper
    assert (1.0 - halfway) == pytest.approx(2 * (1.0 - quarter))


def test_tail_scales_agrees_with_tail_scale_at_every_point():
    distances = [0.0, 0.7, 3.0, 4.1, 5.0, 5.2, 5.9, 6.0]
    assert tail_scales(distances, 6.0) == [tail_scale(d, 6.0) for d in distances]


def test_a_path_shorter_than_the_taper_is_not_full_width():
    """A snake of one cell, partway through a move, has almost no tail to taper."""
    scales = tail_scales([0.0, 0.3], 0.3, 1.6, 0.1)
    assert scales[-1] == pytest.approx(0.1)
    assert 0.1 < scales[0] < 1.0


def test_a_zero_length_taper_changes_nothing_until_the_very_end():
    assert tail_scale(4.0, 5.0, 0.0, 0.1) == 1.0
    assert tail_scales([0.0, 1.0, 2.0], 2.0, 0.0, 0.1) == [1.0, 1.0, 1.0]


# --- wrap-around -------------------------------------------------------------------------------


def test_a_wrapped_snake_is_laid_out_as_one_run():
    assert motion.unwrap([(0, 4), (11, 4), (10, 4)], 12, 9) == [(0, 4), (-1, 4), (-2, 4)]
    assert motion.unwrap([(5, 0), (5, 8), (5, 7)], 12, 9) == [(5, 0), (5, -1), (5, -2)]
    assert motion.unwrap([(2, 2), (3, 2)], 12, 9) == [(2, 2), (3, 2)]  # nothing to do


def test_the_move_across_a_seam_is_one_cell_long_in_the_run():
    before, after = motion.unwrap_move([(11, 4), (10, 4)], [(0, 4), (11, 4)], 12, 9)
    assert before == [(11, 4), (10, 4)] and after[0] == (12, 4)
    path = motion.snake_path(before, after, 0.5, False)
    assert path[0] == (12.0, 4.5)  # half way from (11, 4)'s centre to (12, 4)'s
    assert all(abs(a[0] - b[0]) < 1.01 for a, b in zip(path, path[1:], strict=False))


def test_points_are_folded_back_onto_the_board():
    assert motion.wrap_point((12.25, -0.5), 12, 9) == (0.25, 8.5)
    assert motion.wrap_point((3.0, 4.0), 12, 9) == (3.0, 4.0)


def test_a_point_near_an_edge_shows_again_on_the_other_side():
    assert motion.seam_copies((6.0, 4.0), 12, 9, 0.7) == []
    assert motion.seam_copies((0.5, 4.0), 12, 9, 0.7) == [(12.5, 4.0)]
    assert motion.seam_copies((11.75, 4.0), 12, 9, 0.7) == [(-0.25, 4.0)]
    corner = motion.seam_copies((0.5, 8.75), 12, 9, 0.7)
    assert sorted(corner) == sorted([(12.5, 8.75), (0.5, -0.25), (12.5, -0.25)])


def test_the_shorter_way_round():
    assert motion.shortest(11.0, 12) == -1.0
    assert motion.shortest(-7.0, 12) == 5.0
    assert motion.shortest(2.0, 12) == 2.0
