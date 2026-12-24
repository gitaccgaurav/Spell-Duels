"""Recognise a drawn shape by comparing it with templates (like the $1 recognizer)."""
import numpy as np

N = 48            # points each shape is resampled to
MIN_SCORE = 0.65  # below this, the drawing is rejected


def normalise(points):
    """Evenly spaced points, centred, scaled so the longer side is 1."""
    p = np.asarray(points, dtype=float)
    if len(p) < 8:
        return None
    steps = np.linalg.norm(np.diff(p, axis=0), axis=1)
    along = np.concatenate([[0], np.cumsum(steps)])
    if along[-1] < 80:  # too small to be a spell
        return None
    targets = np.linspace(0, along[-1], N)
    p = np.column_stack([np.interp(targets, along, p[:, i]) for i in (0, 1)])
    p -= (p.max(axis=0) + p.min(axis=0)) / 2
    return p / max(np.ptp(p, axis=0).max(), 1e-6)


def make_templates():
    templates = []
    # Zigzags shaped like W or M, drawn either way, a few different heights
    for height in (60, 100, 160, 220):
        w = [(0, 0), (50, height), (100, 0), (150, height), (200, 0)]
        for shape in (w, [(x, -y) for x, y in w]):
            for path in (shape, shape[::-1]):
                dense = []
                for a, b in zip(path, path[1:]):
                    dense += list(np.linspace(a, b, 20))
                templates.append(("zigzag", normalise(dense)))
    return templates


TEMPLATES = make_templates()


def vertical_turns(shape):
    """Count up/down direction changes, ignoring small wobbles."""
    turns, direction, extreme = 0, 0, shape[0, 1]
    swing = 0.35 * np.ptp(shape[:, 1])
    for y in shape[:, 1]:
        if direction >= 0 and y > extreme or direction <= 0 and y < extreme:
            if direction == 0 and abs(y - extreme) >= swing:
                direction = 1 if y > extreme else -1
            if direction != 0:
                extreme = y
        elif abs(y - extreme) >= swing:
            turns, direction, extreme = turns + 1, -direction or (1 if y > extreme else -1), y
    return turns


def is_circle(shape):
    """Forgiving test: roughly round and at least about three quarters drawn."""
    A = np.column_stack([2 * shape, np.ones(len(shape))])
    cx, cy, c = np.linalg.lstsq(A, (shape ** 2).sum(axis=1), rcond=None)[0]
    offsets = shape - (cx, cy)
    radii = np.linalg.norm(offsets, axis=1)
    radius = np.sqrt(max(c + cx * cx + cy * cy, 1e-9))
    wobble = np.abs(radii - radius).mean() / radius
    angle = np.unwrap(np.arctan2(offsets[:, 1], offsets[:, 0]))
    swept = np.degrees(abs(angle[-1] - angle[0]))
    round_enough = np.ptp(shape, axis=0).min() > 0.45  # not a thin sliver
    return wobble < 0.20 and 260 <= swept <= 540 and round_enough


def recognise(points):
    """Return (name, score). name is None if nothing matches well."""
    shape = normalise(points)
    if shape is None:
        return None, 0.0
    if vertical_turns(shape) >= 3 and np.ptp(shape[:, 1]) >= 0.15:
        error = min(np.linalg.norm(shape - t, axis=1).mean() for _, t in TEMPLATES)
        score = max(0.0, 1 - error / 0.5)
        if score >= MIN_SCORE:
            return "zigzag", score
    if is_circle(shape):
        return "circle", 1.0
    return None, 0.0
