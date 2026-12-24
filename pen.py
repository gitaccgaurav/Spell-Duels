"""Turns noisy hand positions into a clean stroke, with erase-by-retracing."""
import math

# Settings you can tune
PINCH_START = 0.35    # pinch gap / palm size that starts drawing
PINCH_STOP = 0.60     # gap that counts as released
START_FRAMES = 2      # pinched camera frames needed to start
RELEASE_FRAMES = 5    # released camera frames needed to cast
STEADINESS = 1.5      # lower = steadier when moving slowly
RESPONSE = 0.02       # higher = less lag when moving fast
ERASE_RADIUS = 12     # how close to the old line counts as retracing it


class OneEuro:
    """Smooths a lot when the hand is slow and very little when it is fast."""

    def __init__(self):
        self.value, self.speed, self.time = None, (0, 0), 0

    @staticmethod
    def alpha(cutoff, dt):
        return 1 / (1 + 1 / (2 * math.pi * cutoff * dt))

    def __call__(self, position, now):
        if self.value is None:
            self.value, self.time, self.speed = position, now, (0, 0)
            return position
        dt = max(now - self.time, 1e-3)
        self.time = now
        a = self.alpha(1.0, dt)
        self.speed = tuple(a * (n - o) / dt + (1 - a) * s
                           for n, o, s in zip(position, self.value, self.speed))
        a = self.alpha(STEADINESS + RESPONSE * math.hypot(*self.speed), dt)
        self.value = tuple(a * n + (1 - a) * o for n, o in zip(position, self.value))
        return self.value


class Pen:
    def __init__(self):
        self.filter = OneEuro()
        self.stroke, self.tail = [], []
        self.drawing, self.erasing, self.point = False, False, None
        self.pinched = self.released = self.retraced = self.missing = 0

    def update(self, gap, position, now):
        """gap is None if no hand. Returns a stroke when a spell is finished."""
        if position is not None:
            self.point, self.missing = self.filter(position, now), 0
        else:
            self.missing += 1
        if not self.drawing:
            self.pinched = self.pinched + 1 if gap is not None and gap < PINCH_START else 0
            if self.missing >= RELEASE_FRAMES:
                self.point, self.filter = None, OneEuro()
            if self.pinched >= START_FRAMES:
                self.drawing, self.released, self.retraced = True, 0, 0
                self.erasing = False
                self.stroke, self.tail = [self.point], []
            return None
        if gap is None or gap > PINCH_STOP:
            self.released += 1
            if gap is not None:
                self.tail.append(self.point)  # kept only if the pinch returns
        else:
            for p in self.tail + [self.point]:
                self.add(p)
            self.tail, self.released = [], 0
        if self.released >= RELEASE_FRAMES:
            self.drawing, self.pinched = False, 0
            return self.stroke
        return None

    def add(self, p):
        last = self.stroke[-1]
        step = math.dist(p, last)
        if step < 4:  # ignore tiny wobbles
            return
        old = self.retraced_index(p, ((p[0] - last[0]) / step, (p[1] - last[1]) / step))
        if old is None:
            self.retraced, self.erasing = 0, False
        else:
            self.retraced += 1
            if self.erasing or self.retraced >= 5:
                # Cut back to here; everything before this point stays
                del self.stroke[old + 1:]
                self.erasing = True
                return
        self.stroke.append(p)

    def retraced_index(self, p, heading):
        """Index of an older part of the line that p is travelling back along.

        Closing a circle moves the same way as the line, so it is not erased.
        """
        travelled, best, best_gap = 0, None, ERASE_RADIUS
        for i in range(len(self.stroke) - 2, -1, -1):
            a, b = self.stroke[i], self.stroke[i + 1]
            length = math.dist(a, b)
            travelled += length
            if travelled < 50 or length == 0:  # skip the newest bit of line
                continue
            gap = math.dist(p, a)
            dot = (heading[0] * (b[0] - a[0]) + heading[1] * (b[1] - a[1])) / length
            if gap < best_gap and dot < -0.9:
                best, best_gap = i, gap
        return best


def smooth_line(points, rounds=2):
    """Round off corners for display (Chaikin's method)."""
    for _ in range(rounds):
        if len(points) < 3:
            break
        out = [points[0]]
        for a, b in zip(points, points[1:]):
            out.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
            out.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
        out.append(points[-1])
        points = out
    return points
