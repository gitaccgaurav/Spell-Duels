"""Spell circles, glowing particles and lightning."""
import math
import random

import cv2
import numpy as np
from panda3d.core import (CardMaker, ColorBlendAttrib, Geom, GeomNode, GeomTriangles,
                          GeomVertexData, GeomVertexFormat, GeomVertexWriter, Texture)

S = 512
C = (S // 2, S // 2)


def to_texture(grey):
    """White image whose transparency is the drawing, with a soft glow."""
    glow = cv2.GaussianBlur(grey, (0, 0), 7)
    alpha = cv2.add(grey, cv2.add(glow, glow))
    rgba = np.dstack([np.full_like(grey, 255)] * 3 + [alpha])
    tex = Texture()
    tex.setup2dTexture(S, S, Texture.T_unsigned_byte, Texture.F_rgba8)
    tex.setRamImage(rgba.tobytes())
    return tex


def polar(radius, angle):
    return (int(C[0] + radius * math.cos(angle)), int(C[1] + radius * math.sin(angle)))


def circle_textures(points, seed):
    """An intricate two-layer magic circle: (outer ring, inner seal)."""
    rand = random.Random(seed)
    outer = np.zeros((S, S), np.uint8)
    for r, w in ((244, 5), (232, 2), (190, 2), (182, 4)):
        cv2.circle(outer, C, r, 255, w, cv2.LINE_AA)
    for i in range(72):
        a = i * math.tau / 72
        cv2.line(outer, polar(233, a), polar(243 if i % 6 else 252, a), 255, 2, cv2.LINE_AA)
    for i in range(30):  # runes
        a = i * math.tau / 30
        cx, cy = polar(211, a)
        dots = [(cx + rand.choice((-9, 0, 9)), cy + rand.choice((-12, 0, 12))) for _ in range(5)]
        cv2.polylines(outer, [np.array(dots, np.int32)], False, 255, 2, cv2.LINE_AA)

    inner = np.zeros((S, S), np.uint8)
    for r, w in ((178, 3), (118, 2), (74, 4), (64, 1)):
        cv2.circle(inner, C, r, 255, w, cv2.LINE_AA)
    skip = max(2, points // 2 - (points % 2 == 0))
    for turn in (0, math.pi / points):
        for i in range(points):
            a = turn + i * math.tau / points
            b = turn + (i + skip) * math.tau / points
            cv2.line(inner, polar(178, a), polar(178, b), 255, 2 if turn else 3, cv2.LINE_AA)
    for i in range(points):
        a = i * math.tau / points
        cv2.circle(inner, polar(150, a), 20, 255, 2, cv2.LINE_AA)
        cv2.circle(inner, polar(150, a), 7, 255, -1, cv2.LINE_AA)
        cv2.line(inner, polar(64, a), polar(118, a), 255, 2, cv2.LINE_AA)
    cv2.polylines(inner, [np.array([polar(60, i * 2 * math.tau / 5) for i in range(5)])], True, 255, 3, cv2.LINE_AA)
    return to_texture(outer), to_texture(inner)


def glow_texture():
    y, x = np.mgrid[-1:1:64j, -1:1:64j]
    alpha = (np.clip(1 - np.hypot(x, y), 0, 1) ** 2 * 255).astype(np.uint8)
    rgba = np.dstack([np.full_like(alpha, 255)] * 3 + [alpha])
    tex = Texture()
    tex.setup2dTexture(64, 64, Texture.T_unsigned_byte, Texture.F_rgba8)
    tex.setRamImage(rgba.tobytes())
    return tex


def glowing(node):
    """Make a node add light to the scene, ignoring lamps and fog."""
    node.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.M_add,
                                         ColorBlendAttrib.O_incoming_alpha,
                                         ColorBlendAttrib.O_one))
    node.setLightOff(1)
    node.setShaderOff(1)
    node.setFogOff(1)
    node.setDepthWrite(False)
    node.setTwoSided(True)
    node.setBin("fixed", 10)
    return node


def card(parent, texture):
    cm = CardMaker("card")
    cm.setFrame(-0.5, 0.5, -0.5, 0.5)
    node = parent.attachNewNode(cm.generate())
    node.setTexture(texture)
    return glowing(node)


class SpellCircle:
    def __init__(self, parent, textures, colour):
        self.root = parent.attachNewNode("spell-circle")
        self.layers = [card(self.root, tex) for tex in textures]
        for layer in self.layers:
            layer.setColor(*colour, 1)

    def animate(self, now, size, alpha=1.0):
        self.root.setScale(max(size, 0.01))
        self.root.setAlphaScale(alpha)
        self.layers[0].setR(now * 40)
        self.layers[1].setR(-now * 70)


class Particles:
    def __init__(self, parent):
        self.parent, self.texture, self.live = parent, glow_texture(), []

    def emit(self, pos, colour, count=1, speed=3.0, life=0.8, size=0.3, gravity=4.0):
        for _ in range(count):
            if len(self.live) > 260:
                return
            node = card(self.parent, self.texture)
            node.setBillboardPointEye()
            node.setPos(*pos)
            node.setColor(*colour, 1)
            v = [random.gauss(0, 1) for _ in range(3)]
            k = speed * random.uniform(0.3, 1) / max(math.hypot(*v), 1e-6)
            self.live.append([node, [c * k for c in v], 0.0, life * random.uniform(0.5, 1), size, gravity])

    def update(self, dt):
        alive = []
        for p in self.live:
            node, v, age, life, size, gravity = p
            p[2] = age = age + dt
            if age >= life:
                node.removeNode()
                continue
            v[2] -= gravity * dt
            node.setPos(node.getPos() + (v[0] * dt, v[1] * dt, v[2] * dt))
            node.setScale(size * (1 - age / life) + 0.02)
            alive.append(p)
        self.live = alive


def ribbon(parent, points, width, colour):
    """A thick glowing line with soft edges, built from triangles.

    Used instead of line thickness, which many Macs ignore.
    Points are (x, y, z); the ribbon faces the camera along the y axis.
    """
    data = GeomVertexData("ribbon", GeomVertexFormat.getV3c4(), Geom.UHStatic)
    vertex, tint = GeomVertexWriter(data, "vertex"), GeomVertexWriter(data, "color")
    pts = np.asarray(points, dtype=float)
    heading = np.gradient(pts, axis=0)
    side = np.column_stack([-heading[:, 2], np.zeros(len(pts)), heading[:, 0]])
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    r, g, b = colour[:3]
    alpha = colour[3] if len(colour) > 3 else 1.0
    for p, n in zip(pts, side):
        for offset, a in ((-0.5, 0), (0, alpha), (0.5, 0)):
            vertex.addData3(*(p + n * width * offset))
            tint.addData4(r, g, b, a)
    triangles = GeomTriangles(Geom.UHStatic)
    for i in range(len(pts) - 1):
        for strip in (0, 1):
            a, b2 = i * 3 + strip, (i + 1) * 3 + strip
            triangles.addVertices(a, a + 1, b2)
            triangles.addVertices(a + 1, b2 + 1, b2)
    geom = Geom(data)
    geom.addPrimitive(triangles)
    node = GeomNode("ribbon")
    node.addGeom(geom)
    return glowing(parent.attachNewNode(node))


def lightning(parent, top, bottom):
    """One random jagged bolt. Call every frame so it crackles."""
    path = [top]
    for i in range(1, 12):
        f = i / 12
        path.append(tuple(a + (b - a) * f + random.uniform(-0.5, 0.5) for a, b in zip(top, bottom)))
    path.append(bottom)
    root = parent.attachNewNode("bolt")
    ribbon(root, path, 0.9, (0.3, 0.5, 1, 0.8))
    ribbon(root, path, 0.25, (1, 1, 1, 1))
    return root