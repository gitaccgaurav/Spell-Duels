"""Spell circles, glowing particles and lightning."""
import math
import random

import cv2
import numpy as np
from panda3d.core import (CardMaker, ColorBlendAttrib, Geom, GeomNode, GeomTriangles,
                          GeomVertexArrayFormat, GeomVertexData, GeomVertexFormat,
                          InternalName, OmniBoundingVolume, Texture)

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


def vertex_format():
    """Position, colour and texture coordinate as plain floats (9 per vertex)."""
    array = GeomVertexArrayFormat()
    array.addColumn(InternalName.getVertex(), 3, Geom.NTFloat32, Geom.CPoint)
    array.addColumn(InternalName.getColor(), 4, Geom.NTFloat32, Geom.CColor)
    array.addColumn(InternalName.getTexcoord(), 2, Geom.NTFloat32, Geom.CTexcoord)
    return GeomVertexFormat.registerFormat(GeomVertexFormat(array))


FORMAT = vertex_format()


class Mesh:
    """Triangles filled straight from numpy arrays, which is fast."""

    def __init__(self, parent, name="mesh"):
        self.data = GeomVertexData(name, FORMAT, Geom.UHDynamic)
        self.triangles = GeomTriangles(Geom.UHDynamic)
        self.triangles.setIndexType(Geom.NTUint32)
        self.geom = Geom(self.data)
        self.geom.addPrimitive(self.triangles)
        node = GeomNode(name)
        node.addGeom(self.geom)
        node.setBounds(OmniBoundingVolume())  # never skip drawing it
        node.setFinal(True)
        self.node = parent.attachNewNode(node)
        self.index_count = -1

    def set(self, vertices, indices):
        """vertices: (N, 9) float array. indices: flat integer array."""
        data = self.geom.modifyVertexData()
        data.setNumRows(len(vertices))
        if len(vertices):
            memoryview(data.modifyArray(0)).cast("B")[:] = np.ascontiguousarray(vertices, np.float32).tobytes()
        if len(indices) != self.index_count or len(indices) == 0:
            array = self.geom.modifyPrimitive(0).modifyVertices()
            array.setNumRows(len(indices))
            if len(indices):
                memoryview(array).cast("B")[:] = np.ascontiguousarray(indices, np.uint32).tobytes()
            self.index_count = len(indices)


def grid_indices(rows, cols):
    """Triangle indices joining a rows x cols sheet of vertices."""
    i = (np.arange(rows - 1)[:, None] * cols + np.arange(cols - 1)).ravel()
    return np.column_stack([i, i + 1, i + cols, i + 1, i + cols + 1, i + cols]).ravel()


class Particles:
    """All sparks live in one mesh, so hundreds cost about the same as one."""
    LIMIT = 700

    def __init__(self, parent, flat=False):
        self.flat = flat  # True for the 2D screen layer
        self.mesh = Mesh(parent, "particles")
        self.mesh.node.setTexture(glow_texture())
        glowing(self.mesh.node)
        self.live = []  # [position, velocity, age, life, size, gravity, colour]
        quad = np.arange(self.LIMIT)[:, None] * 4
        self.indices = (quad + [0, 1, 2, 0, 2, 3]).ravel()

    def emit(self, pos, colour, count=1, speed=3.0, life=0.8, size=0.3, gravity=4.0):
        for _ in range(min(count, self.LIMIT - len(self.live))):
            v = [random.gauss(0, 1) for _ in range(3)]
            if self.flat:
                v[1] = 0
            k = speed * random.uniform(0.3, 1) / max(math.hypot(*v), 1e-6)
            self.live.append([list(pos), [c * k for c in v], 0.0,
                              life * random.uniform(0.5, 1), size, gravity, colour[:3]])

    def aim(self, start, target, colour, life, size):
        """One spark that flies from start to target."""
        if len(self.live) < self.LIMIT:
            velocity = [(b - a) / life for a, b in zip(start, target)]
            self.live.append([list(start), velocity, 0.0, life, size, 0, colour])

    def update(self, dt, camera=None):
        alive = []
        for p in self.live:
            p[2] += dt
            if p[2] < p[3]:
                p[1][2] -= p[5] * dt
                for i in range(3):
                    p[0][i] += p[1][i] * dt
                alive.append(p)
        self.live = alive
        n = len(alive)
        if not n:
            self.mesh.set(np.zeros((0, 9)), self.indices[:0])
            return
        if camera is None:
            right, up = np.array([1, 0, 0]), np.array([0, 0, 1])
        else:
            parent = self.mesh.node.getParent()
            right = np.array(parent.getRelativeVector(camera, (1, 0, 0)))
            up = np.array(parent.getRelativeVector(camera, (0, 0, 1)))
        pos = np.array([p[0] for p in alive])
        size = np.array([p[4] * (1 - p[2] / p[3]) + 0.02 for p in alive]) / 2
        corners = np.array([-right - up, right - up, right + up, -right + up])
        out = np.ones((n, 4, 9), np.float32)
        out[:, :, :3] = pos[:, None, :] + corners[None] * size[:, None, None]
        out[:, :, 3:6] = np.array([p[6] for p in alive])[:, None, :]
        out[:, :, 7:9] = [(0, 0), (1, 0), (1, 1), (0, 1)]
        self.mesh.set(out.reshape(-1, 9), self.indices[:n * 6])


def ribbon(parent, points, width, colour):
    """A thick glowing line with soft edges, built from triangles.

    Used instead of line thickness, which many Macs ignore.
    Points are (x, y, z); the ribbon faces the camera along the y axis.
    """
    pts = np.asarray(points, dtype=float)
    heading = np.gradient(pts, axis=0)
    side = np.column_stack([-heading[:, 2], np.zeros(len(pts)), heading[:, 0]])
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    offsets = np.array([-0.5, 0, 0.5])
    out = np.zeros((len(pts), 3, 9), np.float32)
    out[:, :, :3] = pts[:, None, :] + side[:, None, :] * offsets[None, :, None] * width
    out[:, :, 3:6] = colour[:3]
    out[:, 1, 6] = colour[3] if len(colour) > 3 else 1.0  # soft edges
    mesh = Mesh(parent, "ribbon")
    mesh.set(out.reshape(-1, 9), grid_indices(len(pts), 3))
    return glowing(mesh.node)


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