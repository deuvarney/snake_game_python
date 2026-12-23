import pytest

from snake.stats import FrameStats


def test_nothing_has_been_measured_at_first():
    stats = FrameStats()
    assert stats.fps == 0 and stats.draw_avg_ms == 0


def test_it_reports_the_frame_rate_and_drawing_time():
    stats = FrameStats()
    for _ in range(10):
        stats.add(16.0, 4.0)
    assert stats.fps == pytest.approx(62.5)
    assert stats.draw_avg_ms == pytest.approx(4.0)
    assert stats.draw_worst_ms == pytest.approx(4.0)


def test_the_numbers_hold_still_between_refreshes():
    stats = FrameStats(refresh=30)
    stats.add(16.0, 4.0)
    first = stats.fps
    for _ in range(10):
        stats.add(50.0, 30.0)  # a lot slower, but not yet reported
    assert stats.fps == first
    for _ in range(25):
        stats.add(50.0, 30.0)
    assert stats.fps < first and stats.draw_worst_ms == 30.0


def test_only_the_recent_frames_count():
    stats = FrameStats(window=10, refresh=1)
    for _ in range(10):
        stats.add(100.0, 50.0)
    for _ in range(10):
        stats.add(10.0, 2.0)
    assert stats.fps == pytest.approx(100.0)
    assert stats.draw_worst_ms == pytest.approx(2.0)


def test_the_text_says_fps_draw_time_length_and_late_frames():
    stats = FrameStats()
    stats.add(20.0, 5.5)
    assert stats.text(21) == "50 fps   draw 5.5 ms (worst 5.5)   snake 21   late 0"


# --- late frames: a frame that took much longer than the ones around it ------------------------


def steady(stats, frames=40, period=16.0):
    for _ in range(frames):
        stats.add(period, 4.0)
    return stats


def test_a_steady_run_has_no_late_frames():
    stats = steady(FrameStats(refresh=10))
    assert stats.late == 0


def test_a_frame_much_longer_than_usual_is_late():
    stats = steady(FrameStats(refresh=10))
    stats.add(48.0, 4.0)
    assert stats.late == 1
    stats.add(16.0, 4.0)
    stats.add(60.0, 4.0)
    assert stats.late == 2


def test_a_slightly_long_frame_is_not_late():
    stats = steady(FrameStats(refresh=10))
    stats.add(16.0 * 1.2, 4.0)
    assert stats.late == 0


def test_lateness_is_relative_to_the_usual_frame_so_a_slow_steady_rate_is_fine():
    """On a 144 Hz screen drawing every 3rd refresh, every frame takes 21 ms and none is late."""
    stats = steady(FrameStats(refresh=10), period=20.8)
    assert stats.late == 0
    stats.add(60.0, 4.0)
    assert stats.late == 1


def test_the_start_is_not_judged_before_there_is_a_usual_frame():
    stats = FrameStats(refresh=10)
    stats.add(400.0, 4.0)  # the page is still loading
    for _ in range(5):
        stats.add(16.0, 4.0)
    assert stats.late == 0


def test_late_frames_are_counted_for_the_whole_run_not_just_the_recent_ones():
    stats = steady(FrameStats(window=20, refresh=5))
    stats.add(50.0, 4.0)
    steady(stats, frames=100)  # the late one has long left the window
    assert stats.late == 1


def test_the_text_says_how_many_frames_were_late():
    stats = steady(FrameStats(refresh=10))
    stats.add(50.0, 4.0)
    assert stats.text(21).endswith("snake 21   late 1")
