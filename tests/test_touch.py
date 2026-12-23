import pytest

from snake import constants as c
from snake import touch
from snake.game import Direction
from snake.touch import SwipeTracker, dpad_buttons, dpad_hit

SCREEN = c.SCREEN_SIZE


def swipe(*points):
    """The turns made by a finger that goes through these points."""
    tracker = SwipeTracker()
    tracker.press(points[0])
    turns = [tracker.move(p) for p in points[1:]]
    return [t for t in turns if t]


# --- swiping -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("end", "expected"),
    [
        ((100 + 40, 100), Direction.RIGHT),
        ((100 - 40, 100), Direction.LEFT),
        ((100, 100 + 40), Direction.DOWN),
        ((100, 100 - 40), Direction.UP),
    ],
)
def test_a_swipe_turns_towards_where_the_finger_went(end, expected):
    assert swipe((100, 100), end) == [expected]


def test_a_small_movement_is_not_a_swipe():
    assert swipe((100, 100), (110, 104), (112, 100)) == []


def test_the_turn_is_made_as_soon_as_the_finger_has_gone_far_enough():
    tracker = SwipeTracker(distance=24)
    tracker.press((100, 100))
    assert tracker.move((115, 100)) is None
    assert tracker.move((125, 100)) is Direction.RIGHT  # not waiting for the finger to lift


def test_one_drag_can_make_several_turns():
    assert swipe((100, 100), (130, 100), (130, 70), (100, 70)) == [
        Direction.RIGHT,
        Direction.UP,
        Direction.LEFT,
    ]


def test_a_long_drag_in_one_direction_turns_once_then_again_after_another_stretch():
    assert swipe((0, 0), (30, 0), (45, 0), (60, 0)) == [Direction.RIGHT, Direction.RIGHT]


def test_a_diagonal_waits_until_one_way_wins():
    tracker = SwipeTracker()
    tracker.press((100, 100))
    assert tracker.move((130, 128)) is None  # nearly a perfect diagonal
    assert tracker.move((150, 130)) is Direction.RIGHT  # now it is clearly along


def test_nothing_happens_without_a_press_or_after_the_release():
    tracker = SwipeTracker()
    assert tracker.move((500, 500)) is None
    tracker.press((0, 0))
    assert tracker.active
    tracker.release()
    assert not tracker.active and tracker.move((100, 0)) is None


# --- the d-pad -----------------------------------------------------------------------------


def centre_of(rect):
    x, y, w, h = rect
    return (x + w / 2, y + h / 2)


def test_the_d_pad_is_in_the_bottom_right_corner_inside_the_window():
    buttons = dpad_buttons(SCREEN)
    assert set(buttons) == set(Direction)
    for x, y, w, h in buttons.values():
        assert x >= 0 and y >= 0 and x + w <= SCREEN[0] and y + h <= SCREEN[1]
    assert min(x for x, *_ in buttons.values()) > SCREEN[0] / 2
    assert min(y for _, y, *_ in buttons.values()) > SCREEN[1] / 2


def test_the_buttons_make_a_plus_and_do_not_overlap_or_touch_the_menu_button():
    buttons = dpad_buttons(SCREEN)
    rects = list(buttons.values())
    for i, a in enumerate(rects):
        for b in rects[i + 1 :]:
            overlap_x = a[0] < b[0] + b[2] and b[0] < a[0] + a[2]
            overlap_y = a[1] < b[1] + b[3] and b[1] < a[1] + a[3]
            assert not (overlap_x and overlap_y)
    up, down = buttons[Direction.UP], buttons[Direction.DOWN]
    left, right = buttons[Direction.LEFT], buttons[Direction.RIGHT]
    assert centre_of(up)[0] == centre_of(down)[0] and centre_of(left)[1] == centre_of(right)[1]
    assert up[1] < left[1] < down[1]
    menu = c.MENU_BUTTON
    assert up[1] > menu[1] + menu[3]


def test_pressing_the_middle_of_each_drawn_button_hits_it():
    for direction, rect in dpad_buttons(SCREEN).items():
        assert dpad_hit(centre_of(rect), SCREEN) is direction


def test_the_gaps_and_corners_still_pick_the_nearest_way():
    cx, cy = touch.dpad_centre(SCREEN)
    near = c.DPAD_BUTTON * 0.9
    assert dpad_hit((cx + near, cy - near * 0.4), SCREEN) is Direction.RIGHT
    assert dpad_hit((cx + near * 0.4, cy - near), SCREEN) is Direction.UP
    assert dpad_hit((cx - near, cy + near * 0.2), SCREEN) is Direction.LEFT


def test_the_empty_middle_and_the_rest_of_the_window_are_not_buttons():
    assert dpad_hit(touch.dpad_centre(SCREEN), SCREEN) is None
    assert dpad_hit((100, 100), SCREEN) is None
    assert dpad_hit((SCREEN[0] / 2, SCREEN[1] - 10), SCREEN) is None


# --- the setting and detection -----------------------------------------------------------------


def test_auto_swipes_once_a_touch_has_been_seen_and_the_others_are_themselves():
    assert touch.resolve("auto", False) == "off"
    assert touch.resolve("auto", True) == "swipe"
    for mode in ("swipe", "buttons", "off"):
        assert touch.resolve(mode, False) == touch.resolve(mode, True) == mode


def test_every_mode_has_a_label():
    assert set(touch.LABELS) == set(touch.MODES)


class FakeWindow:
    def __init__(self, points, coarse):
        self.navigator = type("Navigator", (), {"maxTouchPoints": points})()
        self._coarse = coarse
        self.asked = []

    def matchMedia(self, query):  # noqa: N802 (the browser's name)
        self.asked.append(query)
        return type("Result", (), {"matches": self._coarse})()


def test_a_phone_has_a_coarse_pointer_and_a_mouse_only_desktop_does_not():
    assert touch.coarse_pointer(FakeWindow(5, True))
    assert not touch.coarse_pointer(FakeWindow(0, False))


def test_a_touch_screen_laptop_driven_by_a_mouse_is_not_taken_for_touch():
    assert not touch.coarse_pointer(FakeWindow(10, False))
    assert not touch.coarse_pointer(FakeWindow(0, True))


def test_a_window_that_cannot_be_asked_means_no():
    assert not touch.coarse_pointer(object())
    assert not touch.coarse_pointer(None)


# --- side, size and sensitivity ---------------------------------------------------------------------


@pytest.mark.parametrize("size", c.DPAD_SIZES.values())
def test_the_arrows_fit_in_either_corner_at_every_size(size):
    for side in touch.PAD_SIDES:
        buttons = dpad_buttons(SCREEN, side, size)
        for x, y, w, h in buttons.values():
            assert w == h == size
            assert x >= 0 and y >= 0 and x + w <= SCREEN[0] and y + h <= SCREEN[1]
        mid = SCREEN[0] / 2
        xs = [x for x, *_ in buttons.values()]
        assert (max(xs) + size < mid) if side == "left" else (min(xs) > mid)
        up, left = buttons[Direction.UP], buttons[Direction.LEFT]
        assert up[1] > c.MENU_BUTTON[1] + c.MENU_BUTTON[3]  # clear of the corner button
        assert left[0] >= c.DPAD_MARGIN - 1


@pytest.mark.parametrize("side", touch.PAD_SIDES)
@pytest.mark.parametrize("size", c.DPAD_SIZES.values())
def test_a_press_on_each_arrow_hits_it_on_either_side_at_every_size(side, size):
    for direction, rect in dpad_buttons(SCREEN, side, size).items():
        assert dpad_hit(centre_of(rect), SCREEN, side, size) is direction
    assert dpad_hit(touch.dpad_centre(SCREEN, side, size), SCREEN, side, size) is None


def test_the_arrows_on_one_side_are_not_hit_from_the_other():
    right = dpad_buttons(SCREEN, "right")[Direction.UP]
    assert dpad_hit(centre_of(right), SCREEN, "left") is None


def test_the_sizes_run_small_to_large_and_the_sensitivities_low_to_high():
    sizes = [c.DPAD_SIZES[name] for name in touch.PAD_SIZES]
    assert touch.PAD_SIZES == ("small", "medium", "large") and sizes == sorted(sizes)
    assert c.DPAD_SIZES["medium"] == c.DPAD_BUTTON  # what it has always been
    distances = [c.SWIPE_DISTANCES[name] for name in touch.SWIPE_FEELS]
    assert distances == sorted(distances, reverse=True)  # higher sensitivity, shorter drag
    assert c.SWIPE_DISTANCES["medium"] == c.SWIPE_DISTANCE


def test_a_more_sensitive_swipe_turns_after_a_shorter_drag():
    drag = (100, 100), (100 + 18, 100)
    results = {}
    for feel in touch.SWIPE_FEELS:
        tracker = SwipeTracker(distance=c.SWIPE_DISTANCES[feel])
        tracker.press(drag[0])
        results[feel] = tracker.move(drag[1])
    assert results == {"low": None, "medium": None, "high": Direction.RIGHT}


# --- the joystick --------------------------------------------------------------------------


def stick(size=c.DPAD_BUTTON, side="right"):
    centre = touch.joystick_centre(SCREEN, side, size)
    return touch.Joystick(), centre, touch.joystick_radius(size)


def held(size=c.DPAD_BUTTON):
    joystick, centre, radius = stick(size)
    assert joystick.press(centre, centre, radius)
    return joystick, centre, radius


@pytest.mark.parametrize(
    ("offset", "expected"),
    [
        ((60, 0), Direction.RIGHT),
        ((-60, 0), Direction.LEFT),
        ((0, 60), Direction.DOWN),
        ((0, -60), Direction.UP),
        ((60, 20), Direction.RIGHT),
        ((-15, -55), Direction.UP),
    ],
)
def test_the_stick_points_the_way_it_is_pulled(offset, expected):
    joystick, (cx, cy), _ = held()
    assert joystick.move((cx + offset[0], cy + offset[1])) is expected
    assert joystick.direction is expected


def test_a_stick_near_the_middle_points_nowhere_and_coming_back_clears_it():
    joystick, (cx, cy), radius = held()
    assert joystick.move((cx + radius * c.JOYSTICK_DEADZONE * 0.5, cy)) is None
    assert joystick.direction is None
    joystick.move((cx + 60, cy))
    assert joystick.direction is Direction.RIGHT
    assert joystick.move((cx, cy)) is None  # back in the middle: no new turn to make
    assert joystick.direction is None


def test_move_only_reports_a_change_of_way():
    joystick, (cx, cy), _ = held()
    assert joystick.move((cx + 60, cy)) is Direction.RIGHT
    assert joystick.move((cx + 70, cy + 5)) is None  # still right
    assert joystick.move((cx, cy - 60)) is Direction.UP


def test_a_diagonal_keeps_its_way_until_one_axis_wins():
    joystick, (cx, cy), _ = held()
    joystick.move((cx + 60, cy))
    assert joystick.move((cx + 50, cy - 50)) is None  # too diagonal to say
    assert joystick.direction is Direction.RIGHT
    assert joystick.move((cx + 20, cy - 60)) is Direction.UP


def test_the_knob_is_pulled_no_further_than_its_travel_and_the_same_way():
    joystick, (cx, cy), radius = held()
    joystick.move((cx + 300, cy + 300))
    dx, dy = joystick.offset
    assert (dx * dx + dy * dy) ** 0.5 == pytest.approx(radius * c.JOYSTICK_TRAVEL)
    assert dx == pytest.approx(dy)
    joystick.move((cx + 10, cy))
    assert joystick.offset == (10, 0)  # inside its travel: just where the finger is


def test_a_press_has_to_be_on_the_stick_and_a_release_lets_go():
    joystick, (cx, cy), radius = stick()
    assert not joystick.press((cx - 3 * radius, cy), (cx, cy), radius)
    assert not joystick.active and joystick.move((cx + 60, cy)) is None
    assert joystick.press((cx + radius * 1.1, cy), (cx, cy), radius)  # generous at the rim
    joystick.move((cx + 60, cy))
    joystick.release()
    assert not joystick.active and joystick.direction is None and joystick.offset == (0, 0)


@pytest.mark.parametrize("side", touch.PAD_SIDES)
@pytest.mark.parametrize("size", c.DPAD_SIZES.values())
def test_the_whole_base_is_inside_the_window_and_clear_of_the_menu_button(side, size):
    cx, cy = touch.joystick_centre(SCREEN, side, size)
    r = touch.joystick_radius(size)
    assert cx - r >= 0 and cx + r <= SCREEN[0] and cy - r >= 0 and cy + r <= SCREEN[1]
    left, top, width, height = c.MENU_BUTTON
    assert cy - r > top + height


def test_the_joystick_is_a_choice_before_off_and_has_a_label():
    assert touch.MODES.index("joystick") < touch.MODES.index("off")
    assert touch.LABELS["joystick"] == "Joystick"
    assert touch.resolve("joystick", touch_seen=False) == "joystick"


def test_the_page_is_told_and_a_page_that_cannot_be_told_is_ignored():
    told = []

    class Page:
        def swipe_anywhere(self, on):
            told.append(on)

    touch.swipe_anywhere(Page(), True)
    assert told == [True]
    touch.swipe_anywhere(object(), True)  # no such method: no error
