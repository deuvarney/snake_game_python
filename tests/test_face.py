"""The snake's face: eyes, blinking, mouth and tongue. Pure timing and state."""

import math
import random

import pytest

from snake import face as face_module
from snake.face import Face

RIGHT = (1.0, 0.0)


def run(face, ms, heading=RIGHT, to_food=None, step=16):
    seen = []
    for _ in range(ms // step):
        face.update(step, heading, to_food)
        seen.append((face.blink, face.tongue, face.mouth))
    return seen


def test_a_new_face_has_open_eyes_closed_mouth_and_tongue_in():
    face = Face(random.Random(1))
    assert (face.blink, face.tongue, face.mouth) == (0.0, 0.0, 0.0)


def test_eyes_blink_every_few_seconds_and_open_again():
    face = Face(random.Random(1))
    seen = run(face, 20_000)
    blinks = sum(1 for a, b in zip(seen, seen[1:], strict=False) if a[0] == 0 and b[0] > 0)
    assert 3 <= blinks <= 12
    assert max(b for b, _, _ in seen) > 0.9
    assert all(0 <= b <= 1 for b, _, _ in seen)


def test_a_blink_is_brief():
    face = Face(random.Random(1))
    seen = run(face, 20_000)
    longest = streak = 0
    for blink, _, _ in seen:
        streak = streak + 1 if blink > 0 else 0
        longest = max(longest, streak)
    assert longest * 16 <= face_module.BLINK_MS + 32


def test_tongue_flicks_out_and_back():
    face = Face(random.Random(1))
    seen = run(face, 20_000)
    tongue = [t for _, t, _ in seen]
    assert max(tongue) > 0.9
    assert all(0 <= t <= 1 for t in tongue)


def test_flick_puts_the_tongue_out_now():
    face = Face(random.Random(1))
    face.flick()
    face.update(face_module.FLICK_MS * 0.32, RIGHT, None)  # it comes out fast, so it peaks early
    assert face.tongue > 0.95
    face.update(face_module.FLICK_MS, RIGHT, None)
    assert face.tongue == 0.0


def test_tongue_flicks_more_often_when_food_is_near():
    def flicks(to_food):
        face = Face(random.Random(7))
        seen = run(face, 60_000, to_food=to_food)
        return sum(1 for a, b in zip(seen, seen[1:], strict=False) if a[1] == 0 and b[1] > 0)

    assert flicks((3.0, 0.0)) > flicks((9.0, 0.0)) + 5


def test_eyes_turn_to_look_at_the_food():
    face = Face(random.Random(1))
    run(face, 1000, heading=RIGHT, to_food=(0.0, 3.0))
    assert face.look[0] == pytest.approx(0.0, abs=0.01)
    assert face.look[1] == pytest.approx(1.0, abs=0.01)


def test_eyes_do_not_snap_to_the_food():
    face = Face(random.Random(1))
    face.update(16, RIGHT, (0.0, 3.0))
    assert 0 < face.look[1] < 0.5


def test_eyes_look_ahead_when_there_is_no_food():
    face = Face(random.Random(1))
    face.look = (0.0, 1.0)
    run(face, 1000, heading=(-1.0, 0.0), to_food=None)
    assert face.look[0] == pytest.approx(-1.0, abs=0.01)


def test_look_is_always_a_unit_vector():
    face = Face(random.Random(1))
    for to_food in [(1, 1), (-2, 0.5), (0.001, 0), None]:
        run(face, 300, to_food=to_food)
        assert math.hypot(*face.look) == pytest.approx(1.0)


def test_mouth_opens_for_food_right_ahead():
    face = Face(random.Random(1))
    run(face, 600, heading=RIGHT, to_food=(1.0, 0.0))
    assert face.mouth > 0.8


def test_mouth_stays_shut_for_food_far_off_or_behind():
    for to_food in [(5.0, 0.0), (-1.0, 0.0), (0.0, 1.5), None]:
        face = Face(random.Random(1))
        run(face, 600, heading=RIGHT, to_food=to_food)
        assert face.mouth < 0.05, to_food


def test_mouth_closes_again():
    face = Face(random.Random(1))
    run(face, 600, to_food=(1.0, 0.0))
    run(face, 600, to_food=None)
    assert face.mouth < 0.05


def test_the_same_seed_gives_the_same_face():
    a, b = Face(random.Random(3)), Face(random.Random(3))
    assert run(a, 5000) == run(b, 5000)
