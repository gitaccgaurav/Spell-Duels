"""Recognise spell shapes by comparing a drawing with templates.

To add a spell shape, add its template in make_shapes().
"""
import numpy as np

N = 64              # points every shape is resampled to
MAX_ERROR = 0.13    # higher = more forgiving, but more wrong matches


def resample(points):
    p = np.asarray(points, dtype=float)
    steps = np.linalg.norm(np.diff(p, axis=0), axis=1)
    along = np.concatenate([[0], np.cumsum(steps)])
    targets = np.linspace(0, along[-1], N)
    return np.column_stack([np.interp(targets, along, p[:, i]) for i in (0, 1)]), along[-1]


def normalise(points):
    """Evenly spaced, centred, with the longer side equal to 1."""
    if len(points) < 8:
        return None
    p, length = resample(points)
    if length < 80:  # too small to be a spell
        return None
    p -= (p.max(axis=0) + p.min(axis=0)) / 2
    return p / max(np.ptp(p, axis=0).max(), 1e-6)


def turning(shape):
    """Net degrees the pen turned: circle 360, figure eight 0, spiral 700+."""
    steps = np.diff(shape[::3], axis=0)
    angles = np.unwrap(np.arctan2(steps[:, 1], steps[:, 0]))
    return abs(np.degrees(angles[-1] - angles[0]))


def vertical_turns(shape):
    """Count up/down direction changes, ignoring small wobbles."""
    turns, direction, extreme = 0, 0, shape[0, 1]
    swing = 0.35 * np.ptp(shape[:, 1])
    for y in shape[:, 1]:
        if direction == 0:
            if abs(y - extreme) >= swing:
                direction, extreme = np.sign(y - extreme), y
        elif (y - extreme) * direction > 0:
            extreme = y
        elif abs(y - extreme) >= swing:
            turns, direction, extreme = turns + 1, -direction, y
    return turns


def polyline(corners, each=30):
    return np.vstack([np.linspace(a, b, each) for a, b in zip(corners, corners[1:])])


def make_shapes():
    """name -> list of point paths (screen coordinates, y points down)."""
    t = np.linspace(0, 2 * np.pi, 160)
    shapes = {"circle": [], "triangle": [], "infinity": [], "spiral": [], "zigzag": []}
    # Closed shapes may be started anywhere and drawn in either direction
    triangle = polyline([(0, -100), (87, 50), (-87, 50), (0, -100)], 54)[:-1]
    for shift in range(0, len(triangle), 6):
        loop = np.roll(triangle, shift, axis=0)
        loop = np.vstack([loop, loop[:1]])
        shapes["triangle"] += [loop, loop[::-1]]
    for start in np.linspace(0, 2 * np.pi, 24, endpoint=False):
        for way in (1, -1):
            a = start + way * t
            shapes["circle"].append(np.column_stack([np.cos(a), np.sin(a)]) * 100)
            for height in (0.7, 1.0, 1.4):
                eight = np.column_stack([np.sin(a), height * np.sin(2 * a) / 2])
                shapes["infinity"].append(eight * 100)
    for turns in (1.8, 2.2, 2.7, 3.2):
        for start in np.linspace(0, 2 * np.pi, 16, endpoint=False):
            for way in (1, -1):
                s = np.linspace(0.08, 1, 240)
                a = start + way * s * turns * 2 * np.pi
                spiral = np.column_stack([s * np.cos(a), s * np.sin(a)]) * 100
                shapes["spiral"] += [spiral, spiral[::-1]]
    for height in (60, 100, 160, 220):
        w = [(0, 0), (50, height), (100, 0), (150, height), (200, 0)]
        for shape in (w, [(x, -y) for x, y in w]):
            shapes["zigzag"] += [polyline(shape), polyline(shape[::-1])]
    return shapes


SHAPES = make_shapes()
TEMPLATES = {name: np.array([normalise(p) for p in paths]) for name, paths in SHAPES.items()}


def recognise(points):
    """Return (name, score). name is None if nothing matches well."""
    shape = normalise(points)
    if shape is None:
        return None, 0.0
    turn = turning(shape)
    # Rules that stop look-alike shapes being confused
    allowed = {
        "circle": 250 <= turn <= 520,
        "triangle": 200 <= turn <= 520,
        "infinity": turn <= 200,
        "spiral": turn >= 520,
        "zigzag": np.ptp(shape[:, 1]) >= 0.15 and vertical_turns(shape) >= 3,
    }
    errors = {name: np.linalg.norm(t - shape, axis=2).mean(axis=1).min()
              for name, t in TEMPLATES.items() if allowed[name]}
    if not errors:
        return None, 0.0
    name = min(errors, key=errors.get)
    score = max(0.0, 1 - errors[name] / 0.5)
    return (name if errors[name] <= MAX_ERROR else None), score