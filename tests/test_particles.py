import math
import random

import pytest

from snake.particles import MAX_PARTICLES, Particles

RED = (200, 30, 30)


def make(seed=1, **kw):
    return Particles(random.Random(seed), **kw)


def test_a_burst_makes_the_requested_number_of_particles_at_the_point():
    p = make()
    p.burst(100, 200, [RED], 12)
    assert len(p.items) == 12
    assert all((q.x, q.y) == (100, 200) and q.colour == RED for q in p.items)


def test_particles_fly_outward_in_all_directions():
    p = make()
    p.burst(0, 0, [RED], 60, speed=(100, 100))
    assert any(q.vx > 50 for q in p.items) and any(q.vx < -50 for q in p.items)
    assert any(q.vy > 50 for q in p.items) and any(q.vy < -50 for q in p.items)
    assert all(math.hypot(q.vx, q.vy) == pytest.approx(100) for q in p.items)


def test_they_move_slow_down_and_fall():
    p = make(gravity=300, drag=0)
    p.burst(0, 0, [RED], 1, speed=(0, 0), life_ms=(5000, 5000))
    p.update(1000)
    assert p.items[0].y == pytest.approx(300, rel=0.01)
    assert p.items[0].vy == pytest.approx(300, rel=0.01)

    q = make(gravity=0, drag=3)
    q.burst(0, 0, [RED], 1, speed=(100, 100), life_ms=(5000, 5000))
    before = math.hypot(q.items[0].vx, q.items[0].vy)
    q.update(500)
    assert math.hypot(q.items[0].vx, q.items[0].vy) == pytest.approx(before * math.exp(-1.5))


def test_particles_die_and_are_removed_after_their_life():
    p = make()
    p.burst(0, 0, [RED], 20, life_ms=(300, 600))
    p.update(299)
    assert p.items
    p.update(400)
    assert p.items == []


def test_a_particle_shrinks_to_nothing_over_its_life():
    p = make()
    p.burst(0, 0, [RED], 1, size=(6, 6), life_ms=(1000, 1000))
    particle = p.items[0]
    assert particle.radius == pytest.approx(6)
    p.update(500)
    assert 0 < particle.radius < 6
    p.update(499)
    assert particle.radius < 0.5


def test_lift_throws_them_upward():
    p = make()
    p.burst(0, 0, [RED], 50, speed=(10, 10), lift=200)
    assert sum(q.vy < 0 for q in p.items) > 45


def test_there_is_a_cap_on_how_many_exist():
    p = make()
    for _ in range(50):
        p.burst(0, 0, [RED], 40)
    assert len(p.items) == MAX_PARTICLES


def test_the_same_seed_gives_the_same_burst():
    a, b = make(5), make(5)
    a.burst(1, 2, [RED, (1, 2, 3)], 10)
    b.burst(1, 2, [RED, (1, 2, 3)], 10)
    assert a.items == b.items


def test_clear_removes_everything():
    p = make()
    p.burst(0, 0, [RED], 10)
    p.clear()
    assert p.items == []
