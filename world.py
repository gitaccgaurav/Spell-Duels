"""The temple, the hero and the monsters."""
import math
import random
from pathlib import Path

from direct.actor.Actor import Actor
from panda3d.core import AmbientLight, DirectionalLight, Filename, Fog, PointLight

from magic import card, glow_texture
from rules import MONSTERS

ASSETS = Path(__file__).with_name("assets")
SPACING = 24  # distance between one fight and the next


def path(folder, name):
    return Filename.fromOsSpecific(str(ASSETS / folder / f"{name}.glb"))


class World:
    def __init__(self, base):
        self.base = base
        self.flames = []
        self.build_temple()
        self.build_lights()
        self.hero = self.actor("Mage")
        for extra in ("**/Spellbook", "**/Spellbook_open", "**/1H_Wand"):
            self.hero.findAllMatches(extra).hide()
        self.hero.setH(180)
        self.monsters = []
        for i, monster in enumerate(MONSTERS):
            actor = self.actor(monster[1])
            actor.setScale(monster[6] * 1.25)
            actor.setPos(0.9, i * SPACING + 7, 0)
            actor.hide()
            self.monsters.append(actor)
        self.playing = {}

    def actor(self, name):
        actor = Actor(path("characters", name))
        actor.reparentTo(self.base.render)
        return actor

    def play(self, actor, animation, loop=False, then=None):
        """Start an animation; `then` is what to loop after a one-off."""
        key = actor.this
        if loop:
            if self.playing.get(key) != animation:
                actor.loop(animation)
                self.playing[key] = animation
            return
        actor.play(animation)
        self.playing[key] = animation
        self.base.taskMgr.remove(f"after-{key}")
        if then:
            self.base.taskMgr.doMethodLater(actor.getDuration(animation),
                                            lambda task: self.play(actor, then, loop=True),
                                            f"after-{key}")

    def piece(self, parent, name, x, y, z=0, h=0, scale=1):
        model = self.base.loader.loadModel(path("dungeon", name))
        model.reparentTo(parent)
        model.setPos(x, y, z)
        model.setH(h)
        model.setScale(scale)
        return model

    def build_temple(self):
        temple = self.base.render.attachNewNode("temple")
        flame = glow_texture()
        end = SPACING * len(MONSTERS) + 8
        for y in range(-16, end, 4):
            for x in (-6, -2, 2, 6):
                self.piece(temple, "floor_tile_large", x, y)
            for side in (-1, 1):
                wall = ("wall", "wall_arched", "wall", "wall_cracked")[(y // 4) % 4]
                self.piece(temple, wall, side * 8, y, 0, 90)
                self.piece(temple, "wall", side * 8, y, 4, 90)
        for y in range(-12, end, 8):
            for side in (-1, 1):
                self.piece(temple, "column" if (y // 8) % 2 else "pillar", side * 6.4, y, scale=1.3 if (y // 8) % 2 else 1.1)
                self.piece(temple, "pillar", side * 6.4, y, 4, scale=1.1)
                self.piece(temple, "torch_mounted", side * 5.6, y, 2.4, -side * 90)
                self.piece(temple, "banner_red" if (y // 8) % 2 else "banner_blue", side * 7.4, y + 4, 2, -side * 90)
                self.piece(temple, "candle_triple", side * 5.2, y + 3)
                for z, size in ((3.35, 1.1), (3.6, 0.6)):
                    node = card(self.base.render, flame)
                    node.setBillboardPointEye()
                    node.setPos(side * 5.3, y, z)
                    self.flames.append((node, size, random.random() * 6))
        for y in range(4, end, 24):
            self.piece(temple, "rubble_large", -7, y, scale=0.8)
            self.piece(temple, "barrel_large", 6.8, y + 6)
        for x in (-6, -2, 2, 6):  # far wall
            self.piece(temple, "wall_gated" if abs(x) == 2 else "wall", x, end - 2)
            self.piece(temple, "wall", x, end - 2, 4)
        temple.flattenStrong()  # merge the scenery so it draws quickly

    def build_lights(self):
        render = self.base.render
        ambient = AmbientLight("ambient")
        ambient.setColor((0.34, 0.33, 0.48, 1))
        sun = DirectionalLight("moon")
        sun.setColor((0.55, 0.55, 0.7, 1))
        self.torch = PointLight("torch")
        self.torch.setAttenuation((1, 0.02, 0.012))
        self.magic = PointLight("magic")
        self.magic.setAttenuation((1, 0.05, 0.02))
        self.magic.setColor((0, 0, 0, 1))
        sun_np = render.attachNewNode(sun)
        sun_np.setHpr(30, -50, 0)
        self.torch_np = render.attachNewNode(self.torch)
        self.magic_np = render.attachNewNode(self.magic)
        for light in (render.attachNewNode(ambient), sun_np, self.torch_np, self.magic_np):
            render.setLight(light)
        fog = Fog("fog")
        fog.setColor(0.04, 0.03, 0.09)
        fog.setExpDensity(0.022)
        render.setFog(fog)
        render.setShaderAuto()

    def update(self, now, hero_y):
        flicker = 1 + 0.12 * math.sin(now * 13) + 0.08 * math.sin(now * 29)
        self.torch_np.setPos(-2, hero_y + 3, 5)
        self.torch.setColor((1.1 * flicker, 0.62 * flicker, 0.28 * flicker, 1))
        for node, size, phase in self.flames:
            wobble = 1 + 0.2 * math.sin(now * 11 + phase)
            node.setScale(size * wobble, 1, size * wobble * 1.4)
            node.setColor(1, 0.55 if size > 1 else 0.85, 0.15, 0.9)
