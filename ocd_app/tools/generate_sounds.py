"""Generate the sounds of the game in ocd_app/assets/sounds (original synthesized sounds).

Run from the root of the repository::

    .venv/bin/python ocd_app/tools/generate_sounds.py
"""

import math
import random
import struct
import wave
from collections.abc import Callable
from pathlib import Path

RATE = 22050
OUT = Path(__file__).resolve().parents[1] / "assets" / "sounds"
rng = random.Random(42)  # same sounds at each run


def write(name: str, samples: list[float]) -> None:
    """Write mono 16-bit samples (from -1 to 1) in a wav file."""
    peak = max(1e-9, max(abs(s) for s in samples))
    data = b"".join(struct.pack("<h", int(s / peak * 0.9 * 32767)) for s in samples)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(data)


def render(duration: float, sample: Callable[[float], float]) -> list[float]:
    """Compute a sample for each instant of the duration (in seconds)."""
    return [sample(i / RATE) for i in range(int(duration * RATE))]


def low_pass(samples: list[float], amount: float) -> list[float]:
    """Soften a sound: the closer amount is to 1, the duller it gets."""
    out: list[float] = []
    last = 0.0
    for s in samples:
        last = last * amount + s * (1 - amount)
        out.append(last)
    return out


def move() -> list[float]:
    """A soft step: a short dull noise."""
    noise = render(0.09, lambda t: rng.uniform(-1, 1) * math.exp(-t * 45))
    return low_pass(noise, 0.85)


def attack() -> list[float]:
    """A blade swing: a noise that rises then falls, with a short metallic ring."""
    swoosh = low_pass(render(0.22, lambda t: rng.uniform(-1, 1) * math.sin(math.pi * t / 0.22) ** 2), 0.6)
    ring = render(0.22, lambda t: 0.3 * math.sin(2 * math.pi * 1250 * t) * math.exp(-t * 25))
    return [a + b for a, b in zip(swoosh, ring, strict=True)]


def block() -> list[float]:
    """A shield hit: inharmonic partials that die out quickly."""
    partials = ((420, 1.0), (1130, 0.6), (1870, 0.4), (2760, 0.25))
    return render(0.35, lambda t: sum(a * math.sin(2 * math.pi * f * t) for f, a in partials) * math.exp(-t * 14))


def dice() -> list[float]:
    """Dice rolling: a few clicks closer and closer."""
    samples = [0.0] * int(0.45 * RATE)
    start = 0.0
    for gap in (0.0, 0.09, 0.07, 0.06, 0.05, 0.04, 0.035):
        start += gap
        pitch = rng.uniform(1800, 3200)
        for i in range(int(0.025 * RATE)):
            t = i / RATE
            index = int(start * RATE) + i
            if index < len(samples):
                samples[index] += (math.sin(2 * math.pi * pitch * t) + rng.uniform(-0.5, 0.5)) * math.exp(-t * 180)
    return samples


def ambiance() -> list[float]:
    """A dark looping music: a low drone and a slow minor arpeggio (12 s, loops cleanly)."""
    duration = 12.0
    drone_notes = (55.0, 82.41)  # A1 and E2
    melody = (220.0, 261.63, 329.63, 311.13, 293.66, 261.63, 246.94, 196.0)  # A minor, a bit dissonant
    note_length = duration / len(melody)

    def sample(t: float) -> float:
        drone = sum(math.sin(2 * math.pi * f * t) for f in drone_notes) * 0.25
        drone *= 0.8 + 0.2 * math.sin(2 * math.pi * t / duration)  # slow breathing, same at both ends
        index = int(t / note_length)
        local = t - index * note_length
        envelope = min(1.0, local / 0.3) * math.exp(-local * 1.2)
        frequency = melody[index % len(melody)]
        note = (math.sin(2 * math.pi * frequency * t) + 0.3 * math.sin(4 * math.pi * frequency * t)) * envelope
        return drone + 0.35 * note

    return render(duration, sample)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, make in (("move", move), ("attack", attack), ("block", block), ("dice", dice), ("ambiance", ambiance)):
        write(name, make())
        print(f"{name}.wav")
