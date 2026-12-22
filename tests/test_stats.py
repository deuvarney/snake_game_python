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


def test_the_text_says_fps_draw_time_and_length():
    stats = FrameStats()
    stats.add(20.0, 5.5)
    assert stats.text(21) == "50 fps   draw 5.5 ms (worst 5.5)   snake 21"
