"""Game rules only: no graphics or sound. Visuals react to self.events."""

WALK_TIME = 4.0     # seconds to walk to the next monster
DEATH_TIME = 3.0    # seconds to enjoy a monster falling
CHARGE_TIME = 2.2   # monster draws its spell circle
FLIGHT_TIME = 0.9   # its spell flies at you
SHIELD_TIME = 4.0
DAMAGE = 20

# name, model file, health, seconds between attacks, colour (r, g, b), star points, size
MONSTERS = [
    ("Bone Servant", "Skeleton_Minion", 40, 4.0, (0.3, 1.0, 0.4), 5, 1.0),
    ("Grave Stalker", "Skeleton_Rogue", 60, 3.5, (0.8, 0.3, 1.0), 6, 1.1),
    ("Crypt Warlord", "Skeleton_Warrior", 80, 3.0, (1.0, 0.45, 0.1), 8, 1.3),
    ("The Lich", "Skeleton_Mage", 120, 2.5, (1.0, 0.1, 0.2), 9, 1.65),
]


class Game:
    def __init__(self, now):
        self.player = 100
        self.index = 0
        self.events = []
        self.shield_until = 0
        self.message = "Follow the path..."
        self.start_walk(now)

    @property
    def monster(self):
        return MONSTERS[self.index]

    def go(self, state, now, seconds=0):
        self.state, self.since, self.until = state, now, now + seconds

    def start_walk(self, now):
        self.enemy = self.monster[2]
        self.go("walk", now, WALK_TIME)
        self.events.append("walk")

    def cast(self, spell, now):
        if self.state != "fight":
            return
        if spell == "circle":
            self.shield_until = now + SHIELD_TIME
            self.message = "SHIELD"
            self.events.append("shield")
        elif spell == "zigzag":
            self.enemy = max(self.enemy - DAMAGE, 0)
            self.message = "LIGHTNING"
            self.events.append("lightning")
            if self.enemy == 0:
                self.message = f"{self.monster[0]} defeated"
                self.go("dying", now, DEATH_TIME)
                self.events.append("enemy_dead")
        else:
            self.message = "The spell fizzled"
            self.events.append("fizzle")

    def update(self, now):
        if self.state == "walk" and now >= self.until:
            self.go("fight", now)
            self.next_attack = now + 3.0
            self.phase = "wait"
            self.message = "Draw W or M to strike, a circle to shield"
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
            self.attack(now)

    def attack(self, now):
        if self.phase == "wait" and now >= self.next_attack:
            self.phase, self.next_attack = "charge", now + CHARGE_TIME
            self.events.append("charge")
        elif self.phase == "charge" and now >= self.next_attack:
            self.phase, self.next_attack = "flight", now + FLIGHT_TIME
            self.events.append("launch")
        elif self.phase == "flight" and now >= self.next_attack:
            self.phase, self.next_attack = "wait", now + self.monster[3]
            if now < self.shield_until:
                self.shield_until = 0
                self.message = "Blocked!"
                self.events.append("blocked")
            else:
                self.player = max(self.player - DAMAGE, 0)
                self.message = "You were hit!"
                self.events.append("hurt")
            if self.player == 0:
                self.go("lost", now)
                self.message = "You have fallen. Press R"
                self.events.append("lost")
