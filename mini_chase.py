"""
MINI CHASE v4 — climb the tower, dodge the catcher AND the spikes
---------------------------------------------------------------------------
You are the small blue square. Climb UP to the golden door at the top.
The red catcher now properly climbs platform-by-platform after you.

NEW in v4:
  * Smarter catcher: he picks a platform above him, walks under it,
    jumps, and steers onto it in mid-air — a real climber now.
  * SPIKES: red triangles on some platforms. Touch them and you restart
    the level (and lose the coins you picked up during it).
    The catcher is immune to spikes. Of course he is.

CONTROLS (in game)
  A / D  or  Left / Right ... move
  SPACE / W / Up ............ jump (you pass through platforms going up)
  S / Down .................. drop THROUGH the platform you're standing on
  Q ......................... throw poison (freezes the catcher, uses 1 charge)
  ESC ....................... quit

CONTROLS (in shop, between levels)
  1 / 2 / 3 / 4 ............. buy upgrades
  ENTER ..................... start next level
  R ......................... restart after game over

Requires:  pip install pygame
"""

import random
import sys

import pygame

# ----------------------------- settings ------------------------------------
WIDTH, HEIGHT = 960, 600
FPS = 60

GRAVITY = 0.55
BASE_SPEED = 4.2
BASE_JUMP = -11.5
# Max jump height with these numbers is ~120 px. Generation stays well below.
MAX_STEP_UP = 88
MAX_STEP_SIDE = 120

CHASER_BASE_SPEED = 2.7
CHASER_SPEED_PER_LEVEL = 0.15
CHASER_SPAWN_DELAY = 2.5
CHASER_JUMP = BASE_JUMP * 1.06        # slightly stronger jumper than you

POISON_TIME = 4.5
SHIELD_STUN = 2.5      # how long the catcher is stunned when it hits your shield

# Colors
SKY_TOP = (18, 20, 34)
SKY_BOTTOM = (40, 30, 60)
PLATFORM_COLOR = (90, 96, 120)
PLATFORM_TOP = (140, 148, 180)
PLAYER_COLOR = (80, 160, 255)
SHIELD_COLOR = (120, 230, 255)
CHASER_COLOR = (230, 70, 70)
CHASER_FROZEN = (110, 220, 130)
DOOR_COLOR = (250, 200, 70)
COIN_COLOR = (255, 210, 60)
SPIKE_COLOR = (225, 85, 85)
TEXT_COLOR = (235, 235, 245)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Mini Chase — Tower Climb")
clock = pygame.time.Clock()
FONT = pygame.font.SysFont("consolas", 22)
SMALL = pygame.font.SysFont("consolas", 18)
BIG_FONT = pygame.font.SysFont("consolas", 52, bold=True)


# ----------------------------- upgrades ------------------------------------
def new_stats():
    """Everything you can upgrade lives here. Carried between levels."""
    return {
        "coins": 0,
        "jump_level": 0,       # each level: +6% jump power
        "speed_level": 0,      # each level: +7% run speed
        "shield": False,       # survives one catch (NOT spikes!)
        "poison": 0,           # charges, press Q to use
    }


SHOP_ITEMS = [
    # key, label, base price, price growth per purchase
    ("jump_level", "Jump height +6%", 5, 5),
    ("speed_level", "Run speed +7%", 5, 5),
    ("shield", "Shield (survive 1 catch)", 8, 0),
    ("poison", "Poison charge (Q to use)", 6, 2),
]


def item_price(key, stats):
    for k, _label, base, growth in SHOP_ITEMS:
        if k == key:
            if k == "shield":
                return base
            bought = stats[k] if k != "poison" else stats["poison"]
            return base + growth * bought
    return 999


def jump_power(stats):
    return BASE_JUMP * (1 + 0.06 * stats["jump_level"])


def run_speed(stats):
    return BASE_SPEED * (1 + 0.07 * stats["speed_level"])


# ----------------------------- level generation ----------------------------
def generate_level(level_num):
    """
    Build a vertical tower bottom-to-top as a chain of platforms.
    Every step stays within reach of the BASE jump. Spikes cover at most
    HALF of a platform, so there is always a safe spot to land.
    """
    difficulty = min(level_num, 20)
    platforms = []
    coins = []
    spikes = []

    ground = pygame.Rect(0, HEIGHT - 50, WIDTH, 50)
    platforms.append(ground)

    tower_height = min(1100 + level_num * 140, 3400)

    step_up_min = 45 + difficulty                          # up to 65
    step_up_max = min(MAX_STEP_UP, 58 + difficulty * 2)    # capped at 88
    side_max = min(MAX_STEP_SIDE, 70 + difficulty * 3)     # capped at 120
    plat_w_min = max(85, 130 - difficulty * 2)
    plat_w_max = max(110, 170 - difficulty * 2)

    chain = []                     # the guaranteed path to the top
    x = WIDTH // 2
    y = ground.top
    while y > -tower_height:
        y -= random.randint(step_up_min, step_up_max)
        dx = random.randint(40, side_max) * random.choice((-1, 1))
        x = max(70, min(WIDTH - 70, x + dx))
        w = random.randint(plat_w_min, plat_w_max)
        plat = pygame.Rect(x - w // 2, y, w, 14)
        platforms.append(plat)
        chain.append(plat)

        if random.random() < 0.45:
            coins.append(pygame.Rect(plat.centerx - 7, plat.top - 24, 14, 14))

    top_platform = chain[-1] if chain else ground

    # spikes on some middle platforms of the chain — never the first two,
    # never the door platform, and only on ONE HALF so you can still land
    spike_chance = min(0.08 + difficulty * 0.025, 0.5)
    for plat in chain[2:-1]:
        if random.random() < spike_chance:
            half = plat.width // 2 - 6
            if random.random() < 0.5:
                spike = pygame.Rect(plat.left + 2, plat.top - 10, half, 10)
            else:
                spike = pygame.Rect(plat.right - half - 2, plat.top - 10, half, 10)
            spikes.append(spike)

    # bonus side platforms with extra coins (spike-free rest stops)
    for _ in range(4 + difficulty // 3):
        plat = pygame.Rect(
            random.randint(40, WIDTH - 160),
            random.randint(-tower_height + 100, HEIGHT - 200),
            random.randint(80, 120),
            14,
        )
        platforms.append(plat)
        if random.random() < 0.6:
            coins.append(pygame.Rect(plat.centerx - 7, plat.top - 24, 14, 14))

    door = pygame.Rect(top_platform.centerx - 17, top_platform.top - 60, 34, 60)
    return platforms, door, coins, spikes, -tower_height


# ----------------------------- entities ------------------------------------
class Body:
    """
    Shared physics with ONE-WAY platforms:
      * no horizontal blocking at all
      * moving up passes freely through platforms
      * you only land on a platform if you were above it and are falling
    """

    def __init__(self, x, y, w, h):
        self.rect = pygame.Rect(x, y, w, h)
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.drop_timer = 0     # frames of falling THROUGH platforms on purpose

    def physics(self, platforms):
        # horizontal — nothing blocks you sideways, just stay on screen
        self.rect.x += round(self.vx)
        self.rect.left = max(self.rect.left, 0)
        self.rect.right = min(self.rect.right, WIDTH)

        # vertical — one-way landing
        prev_bottom = self.rect.bottom
        self.vy += GRAVITY
        self.vy = min(self.vy, 14)          # capped so we can't tunnel through
        self.rect.y += round(self.vy)

        if self.drop_timer > 0:
            self.drop_timer -= 1

        self.on_ground = False
        if self.vy > 0:                      # only collide while falling
            for p in platforms:
                # while drop_timer runs we fall through everything
                # EXCEPT the ground floor (p.width >= WIDTH), so nobody
                # can drop out of the tower by accident
                if self.drop_timer > 0 and p.width < WIDTH:
                    continue
                if self.rect.colliderect(p) and prev_bottom <= p.top + 4:
                    self.rect.bottom = p.top
                    self.vy = 0
                    self.on_ground = True
                    break


class Player(Body):
    def __init__(self, stats):
        super().__init__(WIDTH // 2 - 10, HEIGHT - 90, 20, 30)
        self.stats = stats

    def update(self, keys, platforms):
        speed = run_speed(self.stats)
        self.vx = 0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            self.vx = -speed
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            self.vx = speed
        # hold S / Down to drop through the platform you're standing on
        if (keys[pygame.K_s] or keys[pygame.K_DOWN]) and self.on_ground:
            self.drop_timer = 10
        self.physics(platforms)

    def try_jump(self):
        if self.on_ground:
            self.vy = jump_power(self.stats)


class Chaser(Body):
    """
    Climbing AI, step by step:
      1. If the player is above, PICK a platform within jump reach
         (25–115 px up, not too far sideways), preferring one near the player.
      2. WALK until we are underneath it.
      3. JUMP, and keep steering toward its center in mid-air so we land ON it.
      4. Landed (or took too long)? Forget it and pick the next one.
    If the player is level with us or below, just run at them and hop gaps.
    """

    def __init__(self, level_num):
        super().__init__(20, HEIGHT - 90, 22, 34)
        self.speed = CHASER_BASE_SPEED + CHASER_SPEED_PER_LEVEL * (level_num - 1)
        self.frozen_timer = 0.0
        self.active = False
        self.spawn_timer = CHASER_SPAWN_DELAY
        self.target_plat = None      # the platform we're currently climbing to
        self.target_timer = 0.0      # give up if it takes too long

    def update(self, player, platforms, dt):
        if not self.active:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                self.active = True
            return

        if self.frozen_timer > 0:
            self.frozen_timer -= dt
            self.physics(platforms)   # still falls, just can't chase
            return

        player_above = player.rect.bottom < self.rect.top - 20

        # ---- step 4: drop the target if reached, stale, or unnecessary ----
        if self.target_plat is not None:
            p = self.target_plat
            reached = (self.on_ground
                       and abs(self.rect.bottom - p.top) < 6
                       and p.left - 4 < self.rect.centerx < p.right + 4)
            self.target_timer -= dt
            if reached or not player_above or self.target_timer <= 0:
                self.target_plat = None

        # ---- step 1: pick a platform to climb onto ----
        if player_above and self.target_plat is None and self.on_ground:
            best, best_score = None, 10 ** 9
            for p in platforms:
                dy = self.rect.top - p.top          # how far above us it is
                if 25 < dy < 115:                   # within jump reach
                    dx = abs(p.centerx - self.rect.centerx)
                    if dx < 260:
                        # prefer platforms near the player, then near us
                        score = abs(p.centerx - player.rect.centerx) + dx * 0.4
                        if score < best_score:
                            best_score, best = score, p
            if best is not None:
                self.target_plat = best
                self.target_timer = 3.0

        # ---- steps 2 + 3: walk under it, jump, steer onto it ----
        if self.target_plat is not None:
            p = self.target_plat
            if p.centerx > self.rect.centerx + 3:
                self.vx = self.speed
            elif p.centerx < self.rect.centerx - 3:
                self.vx = -self.speed
            else:
                self.vx = 0
            lined_up = p.left + 6 < self.rect.centerx < p.right - 6
            if self.on_ground and lined_up:
                self.vy = CHASER_JUMP

        else:
            # plain horizontal chase (player is level with us or below)
            player_below = player.rect.top > self.rect.bottom + 30

            if player.rect.centerx > self.rect.centerx + 4:
                self.vx = self.speed
            elif player.rect.centerx < self.rect.centerx - 4:
                self.vx = -self.speed
            else:
                self.vx = 0

            if player_below and self.on_ground:
                # fall THROUGH the platform we're standing on to descend
                self.drop_timer = 10
            elif self.on_ground and self.vx != 0:
                ahead = self.rect.centerx + (26 if self.vx > 0 else -26)
                probe = pygame.Rect(ahead, self.rect.bottom + 4, 4, 30)
                if not any(probe.colliderect(p) for p in platforms):
                    self.vy = CHASER_JUMP            # hop the gap

        self.physics(platforms)

        # If he falls far behind, respawn on a platform just below your screen
        # so the pressure never disappears.
        if self.rect.top > player.rect.top + 700:
            landing = [p for p in platforms
                       if player.rect.top + 250 < p.top < player.rect.top + 550]
            if landing:
                spot = random.choice(landing)
                self.rect.midbottom = (spot.centerx, spot.top)
                self.vy = 0
                self.target_plat = None


# ----------------------------- drawing helpers -----------------------------
def draw_background():
    for i in range(0, HEIGHT, 4):
        t = i / HEIGHT
        color = tuple(int(SKY_TOP[c] * (1 - t) + SKY_BOTTOM[c] * t) for c in range(3))
        pygame.draw.rect(screen, color, (0, i, WIDTH, 4))


def draw_world(platforms, door, coins, spikes, cam_y):
    for p in platforms:
        r = p.move(0, -cam_y)
        if -40 < r.top < HEIGHT + 40:
            pygame.draw.rect(screen, PLATFORM_COLOR, r, border_radius=4)
            pygame.draw.rect(screen, PLATFORM_TOP, (r.left, r.top, r.width, 4), border_radius=4)

    for s in spikes:
        r = s.move(0, -cam_y)
        if -20 < r.top < HEIGHT + 20:
            teeth = max(1, r.width // 10)
            for i in range(teeth):
                x0 = r.left + i * 10
                pygame.draw.polygon(
                    screen, SPIKE_COLOR,
                    [(x0, r.bottom), (min(x0 + 10, r.right), r.bottom), (x0 + 5, r.top)],
                )

    d = door.move(0, -cam_y)
    pygame.draw.rect(screen, DOOR_COLOR, d, border_radius=6)
    pygame.draw.rect(screen, (150, 110, 20), d, 3, border_radius=6)
    pygame.draw.circle(screen, (90, 60, 10), (d.left + 8, d.centery), 3)

    for c in coins:
        r = c.move(0, -cam_y)
        if -20 < r.top < HEIGHT + 20:
            pygame.draw.ellipse(screen, COIN_COLOR, r)
            pygame.draw.ellipse(screen, (170, 130, 20), r, 2)


def draw_hud(level, stats, chaser, player, door, cam_y):
    screen.blit(FONT.render(f"Level {level}", True, TEXT_COLOR), (14, 10))
    screen.blit(FONT.render(f"Coins: {stats['coins']}", True, COIN_COLOR), (14, 36))
    screen.blit(FONT.render(f"Poison [Q]: {stats['poison']}", True, (120, 240, 150)), (14, 62))
    if stats["shield"]:
        screen.blit(FONT.render("Shield: ON", True, SHIELD_COLOR), (14, 88))

    y = 118
    if not chaser.active:
        t = max(0.0, chaser.spawn_timer)
        screen.blit(FONT.render(f"Catcher arrives in {t:.1f}s — CLIMB!", True, (255, 150, 150)), (14, y))
        y += 26
    if chaser.frozen_timer > 0:
        screen.blit(FONT.render(f"Catcher frozen: {chaser.frozen_timer:.1f}s", True, (120, 240, 150)), (14, y))

    if door.bottom - cam_y < 0:      # door is off-screen above
        dist = (player.rect.top - door.bottom) // 10
        txt = SMALL.render(f"^ door {dist}m up ^", True, DOOR_COLOR)
        screen.blit(txt, txt.get_rect(midtop=(door.centerx, 8)))


def center_text(text, font, color, dy=0):
    surf = font.render(text, True, color)
    screen.blit(surf, surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 + dy)))


def draw_shop(level, stats):
    draw_background()
    center_text(f"LEVEL {level - 1} CLEARED!", BIG_FONT, DOOR_COLOR, -220)
    center_text(f"Coins: {stats['coins']}", FONT, COIN_COLOR, -160)

    for i, (key, label, _b, _g) in enumerate(SHOP_ITEMS):
        price = item_price(key, stats)
        owned = ""
        if key in ("jump_level", "speed_level"):
            owned = f"  (owned: {stats[key]})"
        elif key == "poison":
            owned = f"  (charges: {stats['poison']})"
        elif key == "shield":
            owned = "  (ACTIVE)" if stats["shield"] else ""

        affordable = stats["coins"] >= price and not (key == "shield" and stats["shield"])
        color = TEXT_COLOR if affordable else (110, 110, 125)
        line = f"[{i + 1}]  {label}  —  {price} coins{owned}"
        surf = FONT.render(line, True, color)
        screen.blit(surf, surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 80 + i * 44)))

    center_text("Press 1–4 to buy   •   ENTER to start next level", FONT, (180, 180, 200), 130)


def try_buy(index, stats):
    key, _label, _b, _g = SHOP_ITEMS[index]
    if key == "shield" and stats["shield"]:
        return
    price = item_price(key, stats)
    if stats["coins"] >= price:
        stats["coins"] -= price
        if key == "shield":
            stats["shield"] = True
        else:
            stats[key] += 1


# ----------------------------- main game -----------------------------------
def main():
    level = 1
    stats = new_stats()
    platforms, door, coins, spikes, tower_top = generate_level(level)
    player = Player(stats)
    chaser = Chaser(level)
    coins_banked = stats["coins"]     # coins you had when the level started
    state = "play"                    # "play", "shop", "gameover"
    best = 1

    def reset_level():
        nonlocal player, chaser
        stats["coins"] = coins_banked        # lose coins picked up this level
        player = Player(stats)
        chaser = Chaser(level)

    while True:
        dt = clock.tick(FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()

                if state == "play":
                    if event.key in (pygame.K_SPACE, pygame.K_w, pygame.K_UP):
                        player.try_jump()
                    if event.key == pygame.K_q and stats["poison"] > 0 and chaser.active:
                        stats["poison"] -= 1
                        chaser.frozen_timer = POISON_TIME

                elif state == "shop":
                    if event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                        try_buy(event.key - pygame.K_1, stats)
                    if event.key == pygame.K_RETURN:
                        platforms, door, coins, spikes, tower_top = generate_level(level)
                        coins_banked = stats["coins"]
                        player = Player(stats)
                        chaser = Chaser(level)
                        state = "play"

                elif state == "gameover":
                    if event.key == pygame.K_r:
                        level = 1
                        stats = new_stats()
                        platforms, door, coins, spikes, tower_top = generate_level(level)
                        coins_banked = 0
                        player = Player(stats)
                        chaser = Chaser(level)
                        state = "play"

        # --------------------------- update --------------------------------
        if state == "play":
            keys = pygame.key.get_pressed()
            player.update(keys, platforms)
            chaser.update(player, platforms, dt)

            for c in coins[:]:
                if player.rect.colliderect(c):
                    coins.remove(c)
                    stats["coins"] += 1

            if player.rect.colliderect(door):
                level += 1
                best = max(best, level)
                state = "shop"

            # spikes hurt only you — touching one restarts the level
            if any(player.rect.colliderect(s) for s in spikes):
                reset_level()

            if player.rect.top > HEIGHT + 200:      # fell off the tower
                reset_level()

            if (chaser.active and chaser.frozen_timer <= 0
                    and player.rect.colliderect(chaser.rect)):
                if stats["shield"]:
                    stats["shield"] = False
                    chaser.frozen_timer = SHIELD_STUN
                    chaser.vy = -6                   # knocked back
                else:
                    state = "gameover"

        # --------------------------- draw ----------------------------------
        if state == "shop":
            draw_shop(level, stats)

        else:
            cam_y = player.rect.centery - int(HEIGHT * 0.6)
            cam_y = max(tower_top - 100, min(cam_y, 0))

            draw_background()
            draw_world(platforms, door, coins, spikes, cam_y)

            pr = player.rect.move(0, -cam_y)
            pygame.draw.rect(screen, PLAYER_COLOR, pr, border_radius=4)
            if stats["shield"]:
                pygame.draw.rect(screen, SHIELD_COLOR, pr.inflate(10, 10), 2, border_radius=8)

            if chaser.active:
                cr = chaser.rect.move(0, -cam_y)
                color = CHASER_FROZEN if chaser.frozen_timer > 0 else CHASER_COLOR
                pygame.draw.rect(screen, color, cr, border_radius=4)
                pygame.draw.circle(screen, (255, 255, 255), (cr.centerx - 5, cr.top + 10), 2)
                pygame.draw.circle(screen, (255, 255, 255), (cr.centerx + 5, cr.top + 10), 2)

            draw_hud(level, stats, chaser, player, door, cam_y)

            if state == "gameover":
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 170))
                screen.blit(overlay, (0, 0))
                center_text("CAUGHT!", BIG_FONT, (255, 90, 90), -40)
                center_text(f"You reached level {level}  (best: {best})", FONT, TEXT_COLOR, 12)
                center_text("Press R to try again, ESC to quit", FONT, (180, 180, 200), 44)

        pygame.display.flip()


if __name__ == "__main__":
    main()
