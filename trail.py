"""The glowing line you draw with: ribbons, sparks, travelling lights and a rune tip."""
import math
import random

from magic import SpellCircle, card, circle_textures, glow_texture, ribbon
from pen import smooth_line

IDLE = (0.75, 0.35, 1.0)


class Trail:
    def __init__(self, parent):
        self.root = parent.attachNewNode("trail")
        self.glow = glow_texture()
        self.rune = SpellCircle(self.root, circle_textures(6, 5), IDLE)
        self.rune.root.setBin("fixed", 60)
        self.lines = self.root.attachNewNode("lines")
        self.sparks, self.ghost = [], None

    def sprite(self, x, z, size, colour):
        node = card(self.lines, self.glow)
        node.setPos(x, 0, z)
        node.setScale(size)
        node.setColor(*colour, 1)
        return node

    def cast(self, points, colour, now):
        """Keep the finished drawing for a moment, flashing in the spell's colour."""
        if len(points) > 2:
            self.ghost = (points, colour, now)

    def spawn(self, x, z, colour, count, speed):
        for _ in range(count):
            if len(self.sparks) >= 110:
                return
            node = card(self.root, self.glow)
            node.setColor(*colour, 1)
            angle, v = random.uniform(0, math.tau), random.uniform(0.2, 1) * speed
            self.sparks.append([node, x, z, math.cos(angle) * v, math.sin(angle) * v,
                                0.0, random.uniform(0.3, 0.8), random.uniform(0.02, 0.06)])

    def draw_line(self, points, colour, now, strength=1.0, swell=1.0):
        path = [(x, 0, z) for x, z in points]
        r, g, b = colour
        ribbon(self.lines, path, 0.15 * swell, (r, g, b, 0.45 * strength))
        ribbon(self.lines, path, 0.065 * swell, (r, g, b, 0.95 * strength))
        ribbon(self.lines, path, 0.022 * swell, (1, 1, 1, strength))
        # Two strands twisting around the line
        for phase in (0, math.pi):
            strand = [(x + 0.035 * math.sin(i * 0.9 - now * 14 + phase), 0,
                       z + 0.035 * math.cos(i * 0.9 - now * 14 + phase))
                      for i, (x, z) in enumerate(points)]
            ribbon(self.lines, strand, 0.014, (r, g, b, 0.8 * strength))
        # Lights running along the line
        for k in range(5):
            x, z = points[int((now * 0.9 + k / 5) % 1 * (len(points) - 1))]
            self.sprite(x, z, 0.1 * strength, (1, 1, 1))

    def update(self, points, tip, drawing, erasing, now, dt):
        """points and tip are screen (x, z) positions."""
        self.lines.node().removeAllChildren()
        colour = (1.0, 0.55, 0.1) if erasing else IDLE
        if drawing and len(points) > 1:
            self.ghost = None
            self.draw_line(points, colour, now)
        if tip:
            self.sprite(*tip, 0.2 if drawing else 0.09, colour)
            if drawing:
                self.spawn(*tip, colour, 3, 0.45)
                self.rune.root.show()
                self.rune.root.setPos(tip[0], 0, tip[1])
                self.rune.animate(now * 3, 0.19 + 0.02 * math.sin(now * 12))
            else:
                self.rune.root.hide()
        else:
            self.rune.root.hide()

        if self.ghost:
            shape, tint, born = self.ghost
            left = 1 - (now - born) / 0.8
            if left <= 0:
                self.ghost = None
            else:
                self.draw_line(shape, tint, now, left, 1 + 1.4 * (1 - left))
                for x, z in random.sample(shape, min(3, len(shape))):
                    self.spawn(x, z, tint, 1, 0.7)

        alive = []
        for spark in self.sparks:
            node, x, z, vx, vz, age, life, size = spark
            spark[5] = age = age + dt
            if age >= life:
                node.removeNode()
                continue
            spark[1], spark[2], spark[4] = x + vx * dt, z + vz * dt, vz - 0.6 * dt
            node.setPos(spark[1], 0, spark[2])
            node.setScale(size * (1 - age / life))
            alive.append(spark)
        self.sparks = alive