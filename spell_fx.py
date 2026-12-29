"""3D animations for the fire, water and black hole spells."""
import math
import random

from magic import SpellCircle, circle_textures
from rules import SPELLS

DURATION = {"triangle": 3.8, "infinity": 1.8, "spiral": 2.8}


class SpellEffects:
    def __init__(self, base, particles):
        self.particles = particles
        self.active = []  # (spell, start time)
        self.hole = base.render.attachNewNode("hole")
        ball = base.loader.loadModel("models/misc/sphere")
        ball.reparentTo(self.hole)
        ball.setColor(0.01, 0, 0.03, 1)
        ball.setLightOff(1)
        ball.setShaderOff(1)
        self.disc = SpellCircle(self.hole, circle_textures(7, 3), SPELLS["spiral"][3])
        self.disc.root.setP(-72)
        self.halo = SpellCircle(self.hole, circle_textures(9, 4), (1.0, 0.5, 0.9))
        self.hole.hide()

    def start(self, spell, now):
        if spell in DURATION:
            self.active.append((spell, now))

    def clear(self):
        self.active = []
        self.hole.hide()

    def update(self, now, hero, chest):
        self.active = [(s, t) for s, t in self.active if now - t < DURATION[s]]
        self.hole.hide()
        for spell, start in self.active:
            age = now - start
            getattr(self, spell)(age, hero, chest)

    def along(self, a, b, f):
        return tuple(x + (y - x) * f for x, y in zip(a, b))

    def triangle(self, age, hero, chest):  # fireball, then burning
        emit = self.particles.emit
        if age < 0.6:
            f = age / 0.6
            pos = self.along(hero, chest, f)
            pos = (pos[0], pos[1], pos[2] + math.sin(f * math.pi) * 1.5)
            emit(pos, (1, 0.35, 0.02), 8, 1.2, 0.45, 1.0, -1)
            emit(pos, (1, 0.9, 0.4), 2, 0.3, 0.2, 0.8, 0)
        else:
            if age < 0.75:
                emit(chest, (1, 0.45, 0.05), 20, 7, 0.8, 0.8)
            spot = (chest[0] + random.uniform(-0.7, 0.7), chest[1] - 0.4, random.uniform(0.1, chest[2]))
            emit(spot, random.choice([(1, 0.3, 0), (1, 0.65, 0.1)]), 3, 0.5, 0.7, 0.6, -5)

    def infinity(self, age, hero, chest):  # twin water streams, healing rain
        emit = self.particles.emit
        for k in range(14):
            f = age / 0.8 - k * 0.035
            if 0 <= f <= 1:
                x, y, z = self.along(hero, chest, f)
                for side in (0, math.pi):
                    a = f * 12 + side
                    emit((x + 0.8 * math.cos(a), y, z + 0.8 * math.sin(a)), (0.1, 0.7, 1), 1, 0.3, 0.25, 0.5, 0)
        if 0.8 <= age < 1.0:
            emit(chest, (0.4, 0.9, 1), 14, 6, 0.9, 0.5, 8)
        a = age * 9
        emit((hero[0] + math.cos(a), hero[1] + math.sin(a) * 0.5, 0.2 + age * 1.5), (0.3, 1, 0.8), 3, 0.3, 0.7, 0.35, -1)

    def spiral(self, age, hero, chest):  # black hole that drags everything in
        grow = min(age / 0.7, 1) * min((DURATION["spiral"] - age) / 0.4, 1)
        centre = (chest[0], chest[1] - 0.6, chest[2] + 0.5)
        self.hole.show()
        self.hole.setPos(*centre)
        self.hole.setScale(max(grow, 0.01))
        self.hole.getChild(0).setScale(0.75)
        self.disc.animate(age * 5, 6.0)
        self.halo.animate(-age * 4, 2.6, 0.8)
        for _ in range(7):
            a, r = random.uniform(0, math.tau), random.uniform(2, 4)
            start = (centre[0] + r * math.cos(a), centre[1] + random.uniform(-1, 1), centre[2] + r * math.sin(a))
            life = 0.45
            node_count = len(self.particles.live)
            self.particles.emit(start, random.choice([(0.7, 0.2, 1), (1, 0.4, 0.8)]), 1, 0, life, 0.3, 0)
            if len(self.particles.live) > node_count:  # aim it at the hole
                self.particles.live[-1][1] = [(c - s) / life for c, s in zip(centre, start)]
        if age > 2.3 and age < 2.45:
            self.particles.emit(centre, (0.9, 0.6, 1), 25, 10, 0.8, 0.6, 0)