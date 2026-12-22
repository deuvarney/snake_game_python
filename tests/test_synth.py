import math
import random
from array import array

import pytest

from snake import synth


def crossings(samples):
    return sum(1 for a, b in zip(samples, samples[1:], strict=False) if a < 0 <= b)


def test_a_tone_is_the_right_length_and_never_clips():
    s = synth.tone(440, 100)
    assert len(s) == round(synth.RATE * 0.1)
    assert max(abs(v) for v in s) <= 32767


def test_a_tone_has_the_right_pitch():
    s = synth.tone(440, 1000, decay=0)
    assert crossings(s) == pytest.approx(440, abs=3)


def test_a_tone_fades_out():
    s = synth.tone(440, 200, decay=5)
    first, last = s[: len(s) // 4], s[-len(s) // 4 :]
    assert max(map(abs, last)) < max(map(abs, first)) * 0.25


def test_a_tone_starts_without_a_click():
    s = synth.tone(440, 100)
    assert abs(s[0]) < 100


def test_a_tone_ends_at_silence_so_it_does_not_tick():
    for shape in ("sine", "square", "saw"):
        for decay in (0, 2.5, 3):  # a gentle decay leaves the note loud when it stops
            s = synth.tone(523, 60, decay=decay, shape=shape)
            assert abs(s[-1]) < 50, (shape, decay)


def test_noise_starts_and_ends_at_silence():
    s = synth.noise(35, random.Random(1), decay=7)
    assert abs(s[0]) < 50 and abs(s[-1]) < 50


def test_a_glide_changes_the_pitch():
    s = synth.tone(800, 1000, decay=0, glide_to=200)
    half = len(s) // 2
    assert crossings(s[:half]) > crossings(s[half:]) * 1.6


def test_every_wave_shape_works():
    for shape in ("sine", "square", "saw"):
        s = synth.tone(300, 50, shape=shape)
        assert max(abs(v) for v in s) > 1000


def test_noise_is_reproducible_and_dies_away():
    a = synth.noise(100, random.Random(1))
    assert a == synth.noise(100, random.Random(1))
    assert a != synth.noise(100, random.Random(2))
    assert max(map(abs, a[-200:])) < max(map(abs, a[:200])) * 0.2


def test_mix_adds_and_is_as_long_as_the_longest_and_clamps():
    out = synth.mix([1, 2, 3], [10, 20])
    assert out == [11, 22, 3]
    assert synth.mix([30000], [30000]) == [32767]


def test_join_runs_one_after_another():
    assert synth.join([1, 2], [3]) == [1, 2, 3]


def test_silence_is_quiet_and_the_right_length():
    s = synth.silence(10)
    assert len(s) == round(synth.RATE * 0.01) and set(s) == {0}


def test_to_bytes_is_two_bytes_a_sample():
    assert len(synth.to_bytes([0, 1, -1])) == 6


def test_every_game_sound_exists_is_audible_and_not_too_long():
    sounds = synth.make_sounds(random.Random(0))
    assert set(sounds) == {"eat", "turn", "die", "win", "pause"}
    for name, (samples, volume) in sounds.items():
        assert 0 < volume <= 1, name
        assert max(abs(v) for v in samples) > 1000, name
        assert max(abs(v) for v in samples) <= 32767, name
        assert len(samples) / synth.RATE < 1.5, name


def test_every_game_sound_starts_and_ends_at_silence():
    """A sound that begins or stops while it is loud is heard as a click or pop."""
    for name, (samples, _) in synth.make_sounds(random.Random(0)).items():
        assert abs(samples[0]) < 100, name
        assert abs(samples[-1]) < 100, name


def test_notes_joined_end_to_start_do_not_jump():
    """Where one note gives way to the next, the wave must not step (a tick between notes)."""
    for first, second in ((523, 784), (660, 495), (523, 659), (784, 1047)):
        a, b = synth.tone(first, 60, decay=3), synth.tone(second, 60, decay=3)
        joined = synth.join(a, b)
        assert abs(joined[len(a)] - joined[len(a) - 1]) < 100


def test_sounds_are_the_same_every_time():
    assert synth.make_sounds(random.Random(0)) == synth.make_sounds(random.Random(0))


# --- converting to the mixer's format -------------------------------------------------------


def test_the_same_rate_and_mono_changes_nothing():
    samples = [0, 100, -100, 32767]
    assert synth.to_format(samples, synth.RATE, 1) == synth.to_bytes(samples)


def test_stereo_repeats_each_sample_for_each_channel():
    out = array("h")
    out.frombytes(synth.to_format([1, 2, 3], synth.RATE, 2))
    assert list(out) == [1, 1, 2, 2, 3, 3]


@pytest.mark.parametrize("rate", [11025, 44100, 48000])
def test_resampling_keeps_the_duration_and_the_ends(rate):
    samples = [round(1000 * math.sin(i / 7)) for i in range(2205)]  # 0.1 s
    out = array("h")
    out.frombytes(synth.to_format(samples, rate, 1))
    assert len(out) == pytest.approx(0.1 * rate, abs=1)
    assert out[0] == samples[0] and out[-1] == samples[-1]


def test_resampling_interpolates_between_samples():
    out = array("h")
    out.frombytes(synth.to_format([0, 1000], synth.RATE * 2, 1))
    assert out[0] == 0 and out[-1] == 1000
    assert 0 < out[1] < 1000 and out[1] <= out[2]


def test_a_single_sample_does_not_break_resampling():
    out = array("h")
    out.frombytes(synth.to_format([500], 44100, 1))
    assert list(out) == [500, 500] or list(out) == [500]
