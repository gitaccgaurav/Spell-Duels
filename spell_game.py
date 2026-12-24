"""Spell Duel v1.0: walk the ancient temple and duel its monsters.

Draw a W or M for lightning, a circle for a shield.
Keys: R restart, M mute, B glow on/off, 1 shield, 2 lightning (testing), Esc quit.
"""
import math
import time
from pathlib import Path

import numpy as np
from direct.filter.CommonFilters import CommonFilters
from direct.gui.DirectGui import DirectFrame
from direct.gui.OnscreenImage import OnscreenImage
from direct.gui.OnscreenText import OnscreenText
from direct.showbase.ShowBase import ShowBase
from panda3d.core import (AntialiasAttrib, Filename, LineSegs, Texture, TextNode,
                          TransparencyAttrib, loadPrcFileData)

import sounds
from magic import Particles, SpellCircle, circle_textures, lightning
from pen import Pen, smooth_line
from recognizer import recognise
from rules import CHARGE_TIME, FLIGHT_TIME, MONSTERS, WALK_TIME, Game
from tracker import Tracker
from world import SPACING, World

MODEL = Path(__file__).with_name("hand_landmarker.task")
loadPrcFileData("", """
window-title Spell Duel
win-size 1280 720
framebuffer-multisample 1
multisamples 4
sync-video 1
""")


class SpellDuel(ShowBase):
    def __init__(self, tracker):
        ShowBase.__init__(self)
        self.disableMouse()
        self.setBackgroundColor(0.04, 0.03, 0.09)
        self.camLens.setFov(60)
        self.render.setAntialias(AntialiasAttrib.MMultisample)
        self.tracker = tracker
        self.world = World(self)
        self.particles = Particles(self.render)
        self.circles = [SpellCircle(self.render, circle_textures(m[5], i), m[4])
                        for i, m in enumerate(MONSTERS)]
        self.ground = [SpellCircle(self.render, circle_textures(m[5], i), m[4])
                       for i, m in enumerate(MONSTERS)]
        self.shield = SpellCircle(self.render, circle_textures(6, 99), (0.25, 0.65, 1))
        self.build_hud()
        self.load_sounds()
        self.filters = CommonFilters(self.win, self.cam)
        self.bloom = False
        self.toggle_bloom()

        self.accept("escape", self.quit)
        self.accept("q", self.quit)
        self.accept("r", self.new_game)
        self.accept("m", self.mute)
        self.accept("b", self.toggle_bloom)
        self.accept("1", self.cast, ["circle"])
        self.accept("2", self.cast, ["zigzag"])
        self.exitFunc = self.tracker.close
        self.game = None
        self.seen = 0
        self.new_game()
        self.taskMgr.add(self.tick, "tick")

    # ---------- set up ----------
    def build_hud(self):
        def text(pos, scale, parent=None, align=TextNode.ACenter):
            return OnscreenText("", pos=pos, scale=scale, fg=(1, 0.95, 0.85, 1),
                                shadow=(0, 0, 0, 1), align=align, mayChange=True,
                                parent=parent or self.aspect2d)

        def bar(parent, x, z, colour):
            DirectFrame(parent=parent, frameColor=(0, 0, 0, 0.7), frameSize=(-0.01, 0.71, -0.03, 0.03), pos=(x, 0, z))
            return DirectFrame(parent=parent, frameColor=colour, frameSize=(0, 0.7, -0.02, 0.02), pos=(x, 0, z))

        self.player_text = text((0.06, -0.08), 0.06, self.a2dTopLeft, TextNode.ALeft)
        self.player_bar = bar(self.a2dTopLeft, 0.06, -0.14, (0.25, 0.85, 0.35, 1))
        self.enemy_text = text((0, 0.91), 0.065)
        self.enemy_bar = bar(self.aspect2d, -0.35, 0.85, (0.85, 0.15, 0.2, 1))
        self.message = text((0, -0.84), 0.07)
        self.banner = text((0, 0.3), 0.17)
        text((0, -0.95), 0.038).setText("Pinch to draw  |  W or M = lightning  |  Circle = shield  |  R restart  M mute  B glow  Esc quit")
        self.flash = DirectFrame(parent=self.render2d, frameColor=(1, 0, 0, 0), frameSize=(-1, 1, -1, 1))
        self.webcam = Texture()
        self.webcam.setup2dTexture(640, 480, Texture.T_unsigned_byte, Texture.F_rgb8)
        self.webcam.setRamImage(bytes(640 * 480 * 3))
        self.webcam_size = (640, 480)
        DirectFrame(parent=self.a2dTopRight, frameColor=(0.8, 0.6, 0.2, 1), frameSize=(-0.69, -0.03, -0.53, -0.03))
        OnscreenImage(image=self.webcam, parent=self.a2dTopRight, pos=(-0.36, 0, -0.28), scale=(0.32, 1, 0.24))
        self.trail = None

    def load_sounds(self):
        sounds.make_all()
        self.sfx = {p.stem: self.loader.loadSfx(Filename.fromOsSpecific(str(p)))
                    for p in sounds.FOLDER.glob("*.wav")}
        self.sfx["music"].setLoop(True)
        self.sfx["music"].setVolume(0.35)
        self.muted = False

    def play_sound(self, name):
        self.sfx[name].play()

    def mute(self):
        self.muted = not self.muted
        for manager in self.sfxManagerList:
            manager.setVolume(0 if self.muted else 1)

    def toggle_bloom(self):
        self.bloom = not self.bloom
        if self.bloom:
            self.filters.setBloom(blend=(0.3, 0.4, 0.3, 0.0), mintrigger=0.6, intensity=0.6, size="small")
        else:
            self.filters.delBloom()

    def new_game(self):
        now = time.monotonic()
        self.game, self.pen = Game(now), Pen()
        self.bolt_until = self.shake_until = self.flash_until = 0
        self.bolt = None
        self.hero_y = 0
        for actor in self.world.monsters:
            actor.hide()
        self.sfx["music"].stop()
        self.sfx["music"].play()

    def cast(self, spell):
        self.game.cast(spell, time.monotonic())

    def quit(self):
        self.userExit()

    # ---------- every frame ----------
    def tick(self, task):
        now, dt = time.monotonic(), min(self.clock.getDt(), 0.05)
        self.read_hand()
        self.game.update(now)
        for event in self.game.events:
            self.react(event, now)
        self.game.events.clear()
        self.animate(now, dt)
        self.draw_hud(now)
        return task.cont

    def read_hand(self):
        latest = self.tracker.read()
        if not latest or latest[0] == self.seen:
            return
        self.seen, frame, gap, position, taken = latest
        h, w = frame.shape[:2]
        if (w, h) != self.webcam_size:
            self.webcam.setup2dTexture(w, h, Texture.T_unsigned_byte, Texture.F_rgb8)
            self.webcam_size = (w, h)
        self.webcam.setRamImage(np.flipud(frame).tobytes())
        stroke = self.pen.update(gap, position, taken)
        if stroke is not None:
            self.cast(recognise(stroke)[0])
        self.draw_trail()

    def draw_trail(self):
        """The line you are drawing, shown large over the whole screen."""
        if self.trail:
            self.trail.removeNode()
            self.trail = None
        if self.pen.point is None:
            return
        w, h = self.webcam_size

        def screen(p):
            return ((p[0] - w / 2) * 2 / h, 0, 1 - p[1] * 2 / h)

        lines = LineSegs()
        if self.pen.drawing and len(self.pen.stroke) > 1:
            points = smooth_line(self.pen.stroke + [self.pen.point])
            for width, colour in ((14, (0.6, 0, 0.8, 0.6)), (4, (1, 0.85, 1, 1))):
                lines.setThickness(width)
                lines.setColor(*colour)
                lines.moveTo(*screen(points[0]))
                for p in points[1:]:
                    lines.drawTo(*screen(p))
        lines.setThickness(3)
        lines.setColor(*((1, 0.6, 0, 1) if self.pen.erasing else (0, 1, 0.4, 1) if self.pen.drawing else (1, 0.3, 0.3, 1)))
        x, _, z = screen(self.pen.point)
        for i in range(17):
            a = i * math.tau / 16
            (lines.moveTo if i == 0 else lines.drawTo)(x + 0.025 * math.cos(a), 0, z + 0.025 * math.sin(a))
        self.trail = self.aspect2d.attachNewNode(lines.create())
        self.trail.setTransparency(TransparencyAttrib.MAlpha)

    def positions(self):
        monster = self.world.monsters[self.game.index]
        chest = (monster.getX(), monster.getY(), 2.0 * MONSTERS[self.game.index][6])
        return monster, chest, (-1.8, self.hero_y + 1.2, 1.5)

    def react(self, event, now):
        world, hero = self.world, self.world.hero
        monster, chest, shield_pos = self.positions()
        colour = self.game.monster[4]
        if event == "walk":
            world.play(hero, "Walking_A", loop=True)
            for i, actor in enumerate(world.monsters):
                actor.show() if i == self.game.index else actor.hide()
            world.play(monster, "Idle", loop=True)
        elif event == "fight":
            world.play(hero, "Idle", loop=True)
            world.play(monster, "Taunt", then="Idle")
        elif event == "charge":
            world.play(monster, "Spellcasting", loop=True)
            self.play_sound("charge")
        elif event == "launch":
            world.play(monster, "Spellcast_Shoot", then="Idle")
            self.play_sound("launch")
        elif event == "shield":
            world.play(hero, "Spellcast_Raise", then="Idle")
            self.play_sound("shield")
        elif event == "lightning":
            world.play(hero, "Spellcast_Shoot", then="Idle")
            self.bolt_until = self.shake_until = now + 0.45
            self.particles.emit(chest, (0.6, 0.8, 1), 50, 7, 0.9, 0.45)
            self.play_sound("lightning")
            self.play_sound("enemy_hit")
            if self.game.phase != "charge":
                world.play(monster, "Hit_A", then="Idle")
        elif event == "fizzle":
            self.particles.emit(shield_pos, (0.5, 0.5, 0.5), 20, 2, 0.6, 0.25)
            self.play_sound("fizzle")
        elif event == "blocked":
            world.play(hero, "Block_Hit", then="Idle")
            self.particles.emit(shield_pos, (0.4, 0.8, 1), 70, 8, 0.8, 0.4)
            self.shake_until = now + 0.2
            self.play_sound("block")
        elif event == "hurt":
            world.play(hero, "Hit_A", then="Idle")
            self.particles.emit((-1.8, self.hero_y, 1.5), colour, 60, 6, 0.8, 0.45)
            self.shake_until = now + 0.45
            self.flash_until = now + 0.4
            self.play_sound("hurt")
        elif event == "enemy_dead":
            world.play(monster, "Death_A")
            self.particles.emit(chest, colour, 120, 6, 2.0, 0.55, -1)
            self.play_sound("enemy_dead")
        elif event == "won":
            world.play(hero, "Cheer", loop=True)
            self.play_sound("victory")
        elif event == "lost":
            world.play(hero, "Death_A")
            world.play(monster, "Taunt", then="Idle")
            self.sfx["music"].stop()
            self.play_sound("defeat")

    def animate(self, now, dt):
        game, world = self.game, self.world
        station = game.index * SPACING
        if game.state == "walk":
            f = min((now - game.since) / WALK_TIME, 1)
            start = station - SPACING if game.index else -8
            self.hero_y = start + (station - start) * f
        else:
            self.hero_y = station
        world.hero.setPos(-1.8, self.hero_y, 0)
        world.update(now, self.hero_y)

        shake = 0.25 if now < self.shake_until else 0
        bob = 0.08 * abs(math.sin(now * 7)) if game.state == "walk" else 0
        self.camera.setPos(0.4 + shake * math.sin(now * 80), self.hero_y - 8.5, 4.6 + bob + shake * math.sin(now * 97))
        self.camera.lookAt(-0.1, self.hero_y + 6, 1.7)

        monster, chest, shield_pos = self.positions()
        colour = game.monster[4]
        size = game.monster[6]
        for i, (circle, ground) in enumerate(zip(self.circles, self.ground)):
            circle.root.hide()
            ground.root.hide()
        circle, ground = self.circles[game.index], self.ground[game.index]
        phase = getattr(game, "phase", "wait") if game.state == "fight" else None
        world.magic.setColor((0, 0, 0, 1))
        if phase in ("charge", "flight"):
            left = game.next_attack - now
            grow = min(max(1 - left / CHARGE_TIME, 0), 1) if phase == "charge" else 1
            ground.root.show()
            ground.root.setPos(monster.getX(), monster.getY(), 0.12)
            ground.root.setP(-90)
            ground.animate(now, 7.5 * size * min(grow * 2, 1))
            circle.root.show()
            circle.root.setPos(monster.getX(), monster.getY() + 0.9, chest[2] + 0.4)
            circle.animate(-now * 1.5, 4.8 * size * grow, 0.95 if phase == "charge" else max(left, 0))
            world.magic_np.setPos(monster.getX(), monster.getY() - 2, 3)
            world.magic.setColor((*[c * 2 * grow for c in colour], 1))
        if phase == "flight":
            t = min(max(1 - (game.next_attack - now) / FLIGHT_TIME, 0), 1)
            start = (monster.getX(), monster.getY() - 1.4, chest[2] + 0.4)
            ball = tuple(a + (b - a) * t for a, b in zip(start, shield_pos))
            self.particles.emit(ball, colour, 6, 1.2, 0.45, 1.0, 0)
            self.particles.emit(ball, (1, 1, 1), 1, 0.2, 0.15, 0.9, 0)
            world.magic_np.setPos(*ball)

        if now < game.shield_until and game.state == "fight":
            self.shield.root.show()
            self.shield.root.setPos(*shield_pos)
            self.shield.animate(now, 3.4 + 0.12 * math.sin(now * 8), 0.8)
        else:
            self.shield.root.hide()

        if self.bolt:
            self.bolt.removeNode()
            self.bolt = None
        if now < self.bolt_until:
            self.bolt = lightning(self.render, (chest[0], chest[1], 11), chest)
            world.magic_np.setPos(chest[0], chest[1] - 1, 4)
            world.magic.setColor((1.5, 2, 3.5, 1))
        if game.state == "dying":
            self.particles.emit((chest[0], chest[1], 0.3), colour, 2, 1.5, 1.6, 0.35, -2)
        self.particles.update(dt)

    def draw_hud(self, now):
        game = self.game
        name, _, health = game.monster[:3]
        self.player_text.setText(f"Wizard  {game.player}")
        self.player_bar.setSx(max(game.player / 100, 0.001))
        self.enemy_text.setText(f"{name}   ({game.index + 1} of {len(MONSTERS)})")
        self.enemy_bar.setSx(max(game.enemy / health, 0.001))
        self.message.setText(game.message)
        banner = {"won": "VICTORY", "lost": "DEFEATED"}.get(game.state, "")
        if game.state == "walk" and now - game.since > 2:
            banner = name
        self.banner.setText(banner)
        self.flash["frameColor"] = (0.8, 0, 0, max(self.flash_until - now, 0))


def main():
    if not MODEL.exists():
        raise SystemExit(f"Model file missing: {MODEL}")
    tracker = Tracker(MODEL)
    try:
        SpellDuel(tracker).run()
    finally:
        tracker.close()


if __name__ == "__main__":
    main()
