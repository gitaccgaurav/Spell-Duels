"""Creates every sound with maths on first run, so no downloads are needed."""
import wave
from pathlib import Path

import numpy as np

RATE = 22050
FOLDER = Path(__file__).with_name("sounds")
rng = np.random.default_rng(7)


def t(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def tone(freq, seconds):
    """freq may be a number or an array that changes over time."""
    f = np.broadcast_to(freq, t(seconds).shape)
    return np.sin(2 * np.pi * np.cumsum(f) / RATE)


def noise(seconds, smooth=1):
    n = rng.uniform(-1, 1, len(t(seconds)))
    return np.convolve(n, np.ones(smooth) / smooth, "same") * np.sqrt(smooth)


def fade(x, attack=0.005, decay=4.0):
    time = np.arange(len(x)) / RATE
    return x * np.minimum(time / attack, 1) * np.exp(-decay * time / max(time[-1], 1e-6))


def drum(freq=55, seconds=0.6):
    return fade(tone(np.linspace(freq * 2.2, freq, len(t(seconds))), seconds)
                + 0.35 * noise(seconds, 40), decay=6)


def music():
    beat, chords = 0.5, [(73.4, 87.3, 110), (58.3, 73.4, 87.3), (65.4, 82.4, 98), (55, 69.3, 82.4)]
    out = np.zeros(len(t(16)))

    def add(sound, at, volume):
        i = int(at * RATE)
        idx = (np.arange(len(sound)) + i) % len(out)  # wraps, so the loop is seamless
        np.add.at(out, idx, sound * volume)

    for bar, chord in enumerate(chords):
        start = bar * 4.0
        pad = sum(tone(f * m * d, 5.0) / m for f in chord for m in (2, 4, 6) for d in (0.997, 1.003))
        env = np.minimum(t(5.0) / 1.0, 1) * np.minimum((5.0 - t(5.0)) / 1.0, 1)
        add(pad * env, start, 0.035)
        add(tone(chord[0], 4.0) * np.minimum((4.0 - t(4.0)) * 4, 1) * np.minimum(t(4.0) * 4, 1), start, 0.22)
        for step in (0, 1.5, 2, 3, 4, 5.5, 6, 6.5, 7, 7.5):
            add(drum(), start + step * beat, 0.5 if step in (0, 4) else 0.28)
        for i in range(16):  # driving strings
            note = chord[[0, 2, 1, 2][i % 4]] * 4
            add(fade(tone(note, 0.22) + 0.4 * tone(note * 2, 0.22), decay=4), start + i * 0.25, 0.07)
    return out


def recipes():
    sweep = lambda a, b, s: tone(np.linspace(a, b, len(t(s))), s)
    return {
        "music": music(),
        "shield": fade(sweep(200, 900, 0.8) + 0.5 * sweep(300, 1350, 0.8), 0.05, 3),
        "lightning": fade(noise(0.9, 2) + 0.7 * drum(45, 0.9) + 0.3 * sweep(1800, 90, 0.9), 0.002, 5),
        "enemy_hit": fade(sweep(420, 90, 0.35) + 0.6 * noise(0.35, 8), decay=5),
        "charge": fade(sweep(80, 420, 2.2) * (1 + tone(14, 2.2)) + 0.3 * sweep(160, 840, 2.2), 1.6, 1),
        "launch": fade(noise(0.9, 12) * np.linspace(0.3, 1, len(t(0.9))) + sweep(500, 150, 0.9), 0.1, 1),
        "block": fade(sum(tone(f, 0.9) for f in (620, 933, 1480, 2210)) + 2 * noise(0.9) * np.exp(-t(0.9) * 40), decay=6),
        "hurt": fade(drum(40, 0.7) + 0.5 * sweep(220, 70, 0.7) + 0.4 * noise(0.7, 20), decay=4),
        "enemy_dead": fade(sweep(600, 40, 2.0) * (1 + 0.6 * tone(9, 2.0)) + noise(2.0, 30), 0.02, 3),
        "fizzle": fade(noise(0.4, 3) * 0.6 + sweep(300, 100, 0.4), decay=5),
        "fire": fade(noise(1.6, 6) * (1 + 0.7 * tone(23, 1.6)) + 0.6 * sweep(220, 60, 1.6), 0.08, 3),
        "water": fade(noise(1.4, 25) * (1 + tone(6, 1.4)) + 0.5 * sweep(300, 900, 1.4) * tone(11, 1.4), 0.2, 3),
        "blackhole": fade(sweep(160, 28, 2.6) * (1 + 0.8 * sweep(4, 26, 2.6)) + 0.6 * noise(2.6, 60), 0.6, 1.5),
        "victory": np.concatenate([fade(tone(f, s) + 0.5 * tone(f * 2, s) + 0.3 * tone(f * 3, s), decay=2)
                                   for f, s in ((294, .25), (370, .25), (440, .25), (587, 1.4))]),
        "defeat": np.concatenate([fade(tone(f, s) + 0.4 * tone(f / 2, s), 0.03, 2)
                                  for f, s in ((220, .5), (208, .5), (147, 1.6))]),
    }


def make_all():
    FOLDER.mkdir(exist_ok=True)
    for name, data in recipes().items():
        data = data / max(np.abs(data).max(), 1e-6) * 0.9
        with wave.open(str(FOLDER / f"{name}.wav"), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(RATE)
            f.writeframes((data * 32767).astype("<i2").tobytes())