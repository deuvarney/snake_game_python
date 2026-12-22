"""Sound effects made from nothing but maths, so there are no audio files to ship or license.

Samples are 16-bit integers at RATE per second. No pygame here; audio.py plays them.
"""

import math
import random
from array import array

RATE = 22050
_PEAK = 32767 * 0.6  # leave headroom so mixed sounds don't clip
ATTACK_MS = 3  # every sound fades in and out over a few milliseconds: starting or stopping while
RELEASE_MS = 8  # the wave is away from zero is heard as a click, and notes are joined end to start


def _fade(i: int, n: int) -> float:
    """How loud sample i of n is, 0 to 1, for the fade-in and the fade-out."""
    attack = max(1, round(RATE * ATTACK_MS / 1000))
    release = max(1, min(n // 2, round(RATE * RELEASE_MS / 1000)))
    return min(1.0, i / attack, (n - 1 - i) / release)


def silence(ms: float) -> list[int]:
    return [0] * round(RATE * ms / 1000)


def tone(
    freq: float,
    ms: float,
    volume: float = 1.0,
    decay: float = 4.0,
    glide_to: float | None = None,
    shape: str = "sine",
) -> list[int]:
    """A note that fades out. decay is how steeply (higher is shorter); glide_to bends the pitch."""
    n = round(RATE * ms / 1000)
    end = freq if glide_to is None else glide_to
    out = []
    phase = 0.0
    for i in range(n):
        t = i / n
        phase += 2 * math.pi * (freq + (end - freq) * t) / RATE
        if shape == "square":
            wave = 1.0 if math.sin(phase) >= 0 else -1.0
            wave *= 0.5
        elif shape == "saw":
            wave = ((phase / math.pi) % 2) - 1
            wave *= 0.6
        else:
            wave = math.sin(phase)
        envelope = math.exp(-decay * t) * _fade(i, n)
        out.append(round(wave * envelope * volume * _PEAK))
    return out


def noise(ms: float, rng: random.Random, volume: float = 1.0, decay: float = 8.0) -> list[int]:
    """A burst of hiss that dies away quickly: a crunch or a thud."""
    n = round(RATE * ms / 1000)
    return [
        round(rng.uniform(-1, 1) * math.exp(-decay * i / n) * _fade(i, n) * volume * _PEAK)
        for i in range(n)
    ]


def mix(*sounds: list[int]) -> list[int]:
    """Play sounds together. The result is as long as the longest."""
    n = max(len(s) for s in sounds)
    out = [0] * n
    for s in sounds:
        for i, v in enumerate(s):
            out[i] += v
    return [max(-32767, min(32767, v)) for v in out]


def join(*sounds: list[int]) -> list[int]:
    """Play sounds one after another."""
    return [v for s in sounds for v in s]


def to_bytes(samples: list[int]) -> bytes:
    return array("h", samples).tobytes()


def to_format(samples: list[int], rate: int, channels: int) -> bytes:
    """The samples (made at RATE, mono) as 16-bit bytes for a mixer already running at `rate`
    with `channels` channels. Resamples by linear interpolation and repeats each sample for
    every channel. Used because re-opening the mixer to match our format hangs in the browser."""
    if rate == RATE:
        resampled = samples
    else:
        count = max(1, round(len(samples) * rate / RATE))
        step = (len(samples) - 1) / max(1, count - 1)
        resampled = []
        for i in range(count):
            position = i * step
            low = int(position)
            high = min(low + 1, len(samples) - 1)
            fraction = position - low
            resampled.append(round(samples[low] + (samples[high] - samples[low]) * fraction))
    if channels > 1:
        resampled = [v for v in resampled for _ in range(channels)]
    return to_bytes(resampled)


def make_sounds(rng: random.Random | None = None) -> dict[str, tuple[list[int], float]]:
    """Every sound the game uses, as (samples, volume)."""
    rng = rng or random.Random(0)
    return {
        "eat": (
            mix(
                noise(35, rng, 0.8, decay=7),
                join(tone(523, 60, 0.9, 3), tone(784, 110, 0.9, 5)),
            ),
            0.8,
        ),
        "turn": (tone(1100, 22, 0.8, 3, shape="square"), 0.12),
        "die": (
            mix(
                tone(330, 520, 0.9, 3.5, glide_to=70, shape="saw"),
                noise(160, rng, 0.9, decay=6),
            ),
            0.9,
        ),
        "win": (
            join(*(tone(f, 120, 0.9, 2.5) for f in (523, 659, 784, 1047)), tone(1047, 260, 0.9, 3)),
            0.8,
        ),
        "pause": (join(tone(660, 55, 0.8, 3), tone(495, 80, 0.8, 4)), 0.5),
    }
