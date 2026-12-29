"""Game rules only: no graphics or sound. Visuals react to self.events."""

WALK_TIME = 4.0
DEATH_TIME = 3.0
CHARGE_TIME = 2.2
FLIGHT_TIME = 0.9
SHIELD_TIME = 4.0

# shape: (name, shape hint, cooldown seconds, colour)
SPELLS = {
    "circle": ("Shield", "circle", 5, (0.25, 0.65, 1.0)),
    "zigzag": ("Lightning", "W or M", 2, (1.0, 0.95, 0.35)),
    "triangle": ("Fire", "triangle", 6, (1.0, 0.42, 0.08)),
    "infinity": ("Water", "infinity", 10, (0.1, 0.9, 0.95)),
    "spiral": ("Black Hole", "spiral", 20, (0.7, 0.25, 1.0)),
}
# (seconds after casting, damage) for each attacking spell
HITS = {
    "zigzag": [(0.0, 20)],
    "triangle": [(0.6, 20), (1.6, 6), (2.6, 6), (3.6, 6)],   # hit, then burn
    "infinity": [(0.8, 12)],
    "spiral": [(0.8, 15), (1.5, 15), (2.3, 30)],
}
WATER_HEAL = 30
STUN_TIME = 4.0  # a black hole also stops the monster attacking

# name: (enemy damage, seconds added between attacks)
DIFFICULTY = {"Easy": (12, 2.0), "Normal": (20, 0.0), "Hard": (28, -0.8)}

# name, model file, health, seconds between attacks, colour, star points, size
MONSTERS = [
    ("Bone Servant", "Skeleton_Minion", 60, 4.0, (0.3, 1.0, 0.4), 5, 1.0),
    ("Grave Stalker", "Skeleton_Rogue", 100, 3.5, (0.8, 0.3, 1.0), 6, 1.1),
    ("Crypt Warlord", "Skeleton_Warrior", 150, 3.0, (1.0, 0.45, 0.1), 8, 1.3),
    ("The Lich", "Skeleton_Mage", 220, 2.5, (1.0, 0.1, 0.2), 9, 1.65),
]


class Game:
    def __init__(self, now, difficulty="Normal"):
        self.difficulty = difficulty
        self.damage, self.delay = DIFFICULTY[difficulty]
        self.player = 100
        self.index = 0
        self.events = []
        self.message = "Follow the path..."
        self.start_walk(now)

    @property
    def monster(self):
        return MONSTERS[self.index]

    def go(self, state, now, seconds=0):
        self.state, self.since, self.until = state, now, now + seconds

    def start_walk(self, now):
        self.enemy = self.monster[2]
        self.shield_until = 0
        self.ready_at = {shape: 0 for shape in SPELLS}
        self.hits = []  # (time, damage) still on the way
        self.phase = "wait"
        self.go("walk", now, WALK_TIME)
        self.events.append("walk")

    def cooldown(self, shape, now):
        return max(self.ready_at[shape] - now, 0)

    def cast(self, shape, now):
        """Returns True if the spell actually went off."""
        if self.state != "fight":
            return False
        if shape not in SPELLS:
            self.message = "The spell fizzled"
            self.events.append("fizzle")
            return False
        name, _, wait, _ = SPELLS[shape]
        if self.cooldown(shape, now):
            self.message = f"{name} ready in {self.cooldown(shape, now):.0f}s"
            self.events.append("fizzle")
            return False
        self.ready_at[shape] = now + wait
        self.message = name.upper()
        self.events.append(shape)
        if shape == "circle":
            self.shield_until = now + SHIELD_TIME
        if shape == "infinity":
            self.player = min(self.player + WATER_HEAL, 100)
        if shape == "spiral":
            self.phase, self.next_attack = "wait", now + STUN_TIME
        self.hits += [(now + delay, damage) for delay, damage in HITS.get(shape, [])]
        return True

    def land_hits(self, now):
        due = sum(damage for when, damage in self.hits if when <= now)
        if not due:
            return
        self.hits = [h for h in self.hits if h[0] > now]
        self.enemy = max(self.enemy - due, 0)
        self.events.append("enemy_hit")
        if self.enemy == 0:
            self.hits = []
            self.message = f"{self.monster[0]} defeated"
            self.go("dying", now, DEATH_TIME)
            self.events.append("enemy_dead")

    def update(self, now):
        if self.state == "walk" and now >= self.until:
            self.go("fight", now)
            self.next_attack = now + 3.0
            self.message = "Draw a spell!"
            self.events.append("fight")
        elif self.state == "dying" and now >= self.until:
            if self.index == len(MONSTERS) - 1:
                self.go("won", now)
                self.message = "The temple is free! Press R"
                self.events.append("won")
            else:
                self.index += 1
                self.player = min(self.player + 30, 100)
                self.message = "You recover. Onward..."
                self.start_walk(now)
        elif self.state == "fight":
            self.land_hits(now)
            if self.state == "fight":
                self.attack(now)

    def attack(self, now):
        if now < self.next_attack:
            return
        if self.phase == "wait":
            self.phase, self.next_attack = "charge", now + CHARGE_TIME
            self.events.append("charge")
        elif self.phase == "charge":
            self.phase, self.next_attack = "flight", now + FLIGHT_TIME
            self.events.append("launch")
        else:
            self.phase, self.next_attack = "wait", now + self.monster[3] + self.delay
            if now < self.shield_until:
                self.shield_until = 0
                self.message = "Blocked!"
                self.events.append("blocked")
            else:
                self.player = max(self.player - self.damage, 0)
                self.message = "You were hit!"
                self.events.append("hurt")
            if self.player == 0:
                self.go("lost", now)
                self.message = "You have fallen. Press R"
                self.events.append("lost")