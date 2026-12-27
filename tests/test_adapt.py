from snake.adapt import AutoQuality


def feed(auto, draw_ms, seconds, period_ms=16.0):
    """Frames that each take `draw_ms` to draw, for this long. Returns how many changes there were."""
    changes = 0
    for _ in range(int(seconds * 1000 / period_ms)):
        changes += auto.add(period_ms, draw_ms)
    return changes


def test_it_starts_at_the_top_and_stays_there_while_drawing_is_quick():
    auto = AutoQuality(top=2)
    assert auto.level == 2
    assert feed(auto, 4.0, 10) == 0 and auto.level == 2


def test_slow_drawing_steps_down_one_level_at_a_time():
    auto = AutoQuality(top=2)
    assert feed(auto, 14.0, 1.2) == 1 and auto.level == 1
    # the window after a change is thrown away, so the next step comes a window after that
    feed(auto, 14.0, 1.1)
    assert auto.level == 1
    feed(auto, 14.0, 1.1)
    assert auto.level == 0


def test_it_does_not_go_below_the_cheapest():
    auto = AutoQuality(top=2)
    feed(auto, 30.0, 12)
    assert auto.level == 0


def test_it_comes_back_up_slowly_and_only_when_comfortably_quick():
    auto = AutoQuality(top=2, up_after=5)
    feed(auto, 30.0, 6)
    assert auto.level == 0
    feed(auto, 4.0, 4)  # quick, but not for long enough yet
    assert auto.level == 0
    feed(auto, 4.0, 3)
    assert auto.level == 1  # one step, after five calm windows
    feed(auto, 4.0, 20)
    assert auto.level == 2
    feed(auto, 4.0, 20)
    assert auto.level == 2  # not past the top


def test_there_is_a_gap_between_the_limits_so_it_does_not_flicker():
    auto = AutoQuality(top=2)
    feed(auto, 14.0, 1.2)
    assert auto.level == 1
    feed(auto, 8.0, 30)  # not slow enough to go down, not quick enough to go up
    assert auto.level == 1


def test_one_slow_window_among_quick_ones_resets_the_climb():
    auto = AutoQuality(top=2, up_after=3)
    feed(auto, 30.0, 1.2)
    assert auto.level == 1
    feed(auto, 4.0, 1.1)  # (thrown away: settling)
    feed(auto, 4.0, 2.1)
    feed(auto, 8.0, 1.1)  # in between
    feed(auto, 4.0, 2.1)
    assert auto.level == 1


def test_restart_goes_back_to_the_top():
    auto = AutoQuality(top=2)
    feed(auto, 30.0, 3)
    assert auto.level < 2
    auto.restart()
    assert auto.level == 2
    auto.restart(top=1)
    assert auto.level == 1 and auto.top == 1
