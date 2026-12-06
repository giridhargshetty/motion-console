"""Start-up: the MOTION BOX boot animation, then a few short "how to use it" cards.

Both are skippable: a mouse click, any key / remote button, or (cards only) waiting - each card
moves on by itself. Logic (Intro) is separate from drawing (IntroRenderer) so it's testable.
Settings: [intro] in config.toml.
"""

import math

import pygame

import theme

TITLE = "MOTION BOX"
GOLD = (255, 205, 70)
SOFT = (170, 165, 190)
BLUE = (80, 150, 255)
GREEN = (120, 230, 140)

# (headline, one short line). Kept to a few words: it's read from across the room.
CARDS = [
    ("STAND BACK", "Stand where the camera can see all of you"),
    ("POINT AND HOLD", "Raise a hand, point at a game and hold still"),
    ("OR CLICK", "A mouse or a TV remote works too"),
    ("MOVE TO PLAY!", "Jump, swipe and punch. Have fun!"),
]


class Intro:
    """boot -> guide -> done. update() returns True on the frame it finishes."""

    def __init__(self, cfg):
        c = cfg.get("intro", {})
        self.boot_seconds = c.get("boot_seconds", 3.5) if c.get("boot", True) else 0.0
        self.card_seconds = c.get("card_seconds", 4.0)
        self.cards = CARDS if c.get("guide", True) else []
        self.startup = True   # False when replayed from the home screen's HOW TO PLAY
        self.t = 0.0          # time in the current part
        self.part = "boot" if self.boot_seconds else ("guide" if self.cards else "done")
        self.card = 0
        self.sounds = ["boot"] if self.part == "boot" else []

    @property
    def active(self):
        return self.part != "done"

    @property
    def card_t(self):
        return self.t - self.card * self.card_seconds

    def update(self, dt):
        if not self.active:
            return False
        self.t += dt
        if self.part == "boot" and self.t >= self.boot_seconds:
            return self._guide()
        if self.part == "guide":
            card = int(self.t // self.card_seconds)
            if card >= len(self.cards):
                return self._done()
            if card != self.card:
                self.card = card
                self.sounds.append("beep")
        return False

    def skip(self):
        """Click / key: the boot jumps to the cards; a card goes to the next one."""
        if self.part == "boot":
            return self._guide()
        if self.part == "guide":
            if self.card + 1 >= len(self.cards):
                return self._done()
            self.card += 1
            self.t = self.card * self.card_seconds
            self.sounds.append("beep")
        return False

    def show_guide(self):
        """HOW TO PLAY on the home screen: the cards again (even if switched off at start-up)."""
        self.cards, self.startup = CARDS, False
        self.part, self.t, self.card = "guide", 0.0, 0

    def skip_all(self):
        return self._done() if self.active else False

    def _guide(self):
        self.part, self.t, self.card = "guide", 0.0, 0
        return False if self.cards else self._done()

    def _done(self):
        self.part = "done"
        self.sounds.append("ok")
        return True

    def skip_button(self, size):
        """SKIP button rect (bottom right) in pixels, shown on the cards."""
        W, H = size
        return pygame.Rect(int(W * 0.82), int(H * 0.86), int(W * 0.14), int(H * 0.08))


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def back_out(x):
    """Overshoots a little then settles: a bouncy pop."""
    x = min(max(x, 0.0), 1.0)
    s = 1.7
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


class IntroRenderer:
    def __init__(self, home_renderer):
        self.home = home_renderer  # its background and glows: the same look as the home screen

    def backdrop(self, screen, t):
        W, H = screen.get_size()
        screen.blit(self.home.background((W, H)), (0, 0))
        for i in range(3):
            x = W * (0.5 + 0.35 * math.sin(t * 0.3 + i * 2.1))
            y = H * (0.5 + 0.25 * math.cos(t * 0.25 + i * 1.7))
            glow = self.home.glow(int(H * 0.5), ((40, 30, 90), (20, 50, 90), (70, 25, 60))[i])
            screen.blit(glow, glow.get_rect(center=(x, y)), special_flags=pygame.BLEND_ADD)

    def draw(self, screen, intro):
        if intro.part == "boot":
            self.boot(screen, intro.t, intro.boot_seconds)
        else:
            self.guide(screen, intro)

    # ---- boot ----

    def boot(self, screen, t, total):
        W, H = screen.get_size()
        self.backdrop(screen, t)
        cx, cy = W // 2, int(H * 0.46)

        # 1. A ring of light opens out from the middle.
        k = ease_out(t / 0.9)
        if k < 1:
            r = int(H * 0.05 + H * 0.6 * k)
            ring = pygame.Surface((W, H), pygame.SRCALPHA)
            pygame.draw.circle(ring, (*GOLD, int(200 * (1 - k))), (cx, cy), r, max(2, int(H * 0.012 * (1 - k)) + 2))
            screen.blit(ring, (0, 0))

        # 2. The letters drop in one by one with a bounce.
        f = theme.font(H * 0.16)
        widths = [f.size(ch)[0] for ch in TITLE]
        x = cx - sum(widths) / 2
        for i, ch in enumerate(TITLE):
            start = 0.35 + i * 0.07
            p = back_out((t - start) / 0.45)
            if t >= start:
                y = cy - (1 - p) * H * 0.35
                color = GOLD if i < 6 else (255, 240, 205)
                theme.text(screen, f, ch, color, outline=4, midleft=(x, y))
            x += widths[i]

        # 3. A swipe trail sweeps under the name (the console is all about moving).
        sweep = ease_out((t - 1.2) / 0.5)
        if sweep > 0:
            x0, x1 = cx - sum(widths) / 2, cx + sum(widths) / 2
            y = cy + H * 0.11
            end = x0 + (x1 - x0) * sweep
            n = 24
            for j in range(n):  # thin at the tail, thick at the head
                a = x0 + (end - x0) * j / n
                b = x0 + (end - x0) * (j + 1) / n
                pygame.draw.line(screen, (int(80 + 175 * j / n), int(150 + 55 * j / n), 255),
                                 (a, y), (b, y), max(1, int(H * 0.012 * (j + 1) / n)))
            if sweep < 1:
                pygame.draw.circle(screen, (255, 255, 255), (int(end), int(y)), int(H * 0.012))

        # 4. The line under it, then everything fades to the cards.
        if t > 1.7:
            a = min(1.0, (t - 1.7) / 0.4)
            sub = theme.font(H * 0.04, name="arial").render("Move to play", True, SOFT)
            sub.set_alpha(int(255 * a))
            screen.blit(sub, sub.get_rect(center=(cx, int(cy + H * 0.18))))
        fade = (t - (total - 0.5)) / 0.5
        if fade > 0:
            dark = pygame.Surface((W, H))
            dark.fill((10, 12, 28))
            dark.set_alpha(int(255 * min(1.0, fade)))
            screen.blit(dark, (0, 0))

    # ---- how-to cards ----

    def guide(self, screen, intro):
        W, H = screen.get_size()
        self.backdrop(screen, intro.t)
        i = min(intro.card, len(intro.cards) - 1)
        ct = intro.card_t
        head, line = intro.cards[i]

        theme.text(screen, theme.font(H * 0.05), "HOW TO USE " + TITLE, SOFT, outline=0,
                   center=(W // 2, int(H * 0.08)))
        # The picture in a rounded panel, sliding up as the card arrives.
        slide = 1 - ease_out(ct / 0.4)
        panel = pygame.Rect(0, 0, int(H * 0.86), int(H * 0.52))
        panel.center = (W // 2, int(H * 0.42 + slide * H * 0.05))
        glass = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(glass, (18, 16, 40, 225), glass.get_rect(), border_radius=24)
        screen.blit(glass, panel)
        pygame.draw.rect(screen, (90, 80, 140), panel, 3, border_radius=24)
        clip = screen.get_clip()
        screen.set_clip(panel.inflate(-6, -6))
        (self.card_stand, self.card_point, self.card_click, self.card_play)[i](screen, panel, ct)
        screen.set_clip(clip)

        theme.text(screen, theme.font(H * 0.085), head, GOLD, outline=3, center=(W // 2, int(H * 0.77)))
        theme.text(screen, theme.font(H * 0.042, name="arial"), line, theme.CREAM, outline=1,
                   center=(W // 2, int(H * 0.85)))
        # Page dots, filling as each card's time runs.
        n = len(intro.cards)
        for k in range(n):
            c = (int(W / 2 + (k - (n - 1) / 2) * H * 0.045), int(H * 0.93))
            pygame.draw.circle(screen, (70, 64, 110), c, int(H * 0.011))
            if k < i or (k == i and ct > 0):
                frac = 1.0 if k < i else min(1.0, ct / intro.card_seconds)
                pygame.draw.circle(screen, GOLD, c, max(2, int(H * 0.011 * (0.4 + 0.6 * frac))))
        box = intro.skip_button((W, H))
        hover = box.collidepoint(pygame.mouse.get_pos()) if pygame.mouse.get_focused() else False
        pygame.draw.rect(screen, (40, 36, 80) if hover else (18, 16, 40), box, border_radius=12)
        pygame.draw.rect(screen, (150, 140, 200), box, 2, border_radius=12)
        theme.text(screen, theme.font(box.h * 0.45), "SKIP  >>", theme.CREAM, outline=0, center=box.center)
        theme.text(screen, theme.font(H * 0.024, name="arial"), "click or press OK for next", SOFT, outline=0,
                   midtop=(box.centerx, box.bottom + 4))

    # Each card: a looping little scene inside `panel`, ct = seconds into the card.

    def card_stand(self, screen, panel, ct):
        """A person walks back from the camera until the whole body fits the TV frame."""
        h = panel.h
        tv = pygame.Rect(0, 0, int(h * 0.62), int(h * 0.82))
        tv.center = panel.center
        k = ease_out(((ct % 3.2) - 0.3) / 1.6)          # 0 = too close, 1 = stood back
        size = h * (1.55 - 0.85 * k)
        ok = k > 0.97
        color = GREEN if ok else (255, 200, 80)
        figure(screen, (tv.centerx, tv.bottom - h * 0.04 + (1 - k) * h * 0.55), size, color)
        pygame.draw.rect(screen, color, tv, 4, border_radius=10)
        if ok:
            tick(screen, (tv.right + h * 0.12, tv.y + h * 0.15), h * 0.08, GREEN)
        else:
            arrow_x = tv.right + h * 0.15
            for j in range(3):
                y = tv.centery + (j - 1) * h * 0.09 + (ct * 40) % (h * 0.09)
                pygame.draw.polygon(screen, SOFT, [(arrow_x - h * 0.04, y - h * 0.02), (arrow_x + h * 0.04, y - h * 0.02),
                                                   (arrow_x, y + h * 0.02)])

    def card_point(self, screen, panel, ct):
        """A person raises a hand; a pointer moves onto a game tile, which fills up, then pops."""
        h = panel.h
        loop = ct % 3.4
        raise_k = ease_out(loop / 0.6)
        tile = pygame.Rect(0, 0, int(h * 0.42), int(h * 0.3))
        tile.topleft = (panel.centerx + h * 0.05, panel.y + h * 0.14)
        fill = min(1.0, max(0.0, (loop - 1.0) / 1.2))
        picked = loop > 2.2
        self.tile(screen, tile, fill, picked, loop - 2.2)
        hand = (panel.centerx - h * 0.18 + raise_k * h * 0.08, panel.bottom - h * 0.48 - raise_k * h * 0.2)
        figure(screen, (panel.centerx - h * 0.32, panel.bottom - h * 0.04), h * 0.62, BLUE,
               right_hand=(raise_k, 0.9))
        # where the hand points: travels from the hand to the tile
        move = ease_out((loop - 0.5) / 0.5)
        px = hand[0] + (tile.centerx - hand[0]) * move
        py = hand[1] + (tile.centery - hand[1]) * move
        if loop > 0.4:
            glove(screen, (px, py), h * 0.045)
        if 1.0 < loop < 2.2:
            ring(screen, (tile.centerx, tile.y - h * 0.08), h * 0.045, fill)

    def card_click(self, screen, panel, ct):
        """A mouse pointer glides to a tile and clicks; a remote's arrows + OK beside it."""
        h = panel.h
        loop = ct % 3.0
        tile = pygame.Rect(0, 0, int(h * 0.42), int(h * 0.3))
        tile.midleft = (panel.x + h * 0.12, panel.centery - h * 0.05)
        click = 1.0 < loop < 1.25
        self.tile(screen, tile, 0.0, loop >= 1.0, loop - 1.0)
        move = ease_out(loop / 0.9)
        start = (tile.right + h * 0.2, tile.bottom + h * 0.25)
        pos = (start[0] + (tile.centerx - start[0]) * move, start[1] + (tile.centery - start[1]) * move)
        mouse_pointer(screen, pos, h * 0.08)
        if click:
            for r in (0.05, 0.08):
                pygame.draw.circle(screen, theme.CREAM, (int(pos[0]), int(pos[1])), int(h * r), 2)
        mouse(screen, (panel.right - h * 0.42, panel.centery), h * 0.22, click)
        remote(screen, (panel.right - h * 0.16, panel.centery), h * 0.3, loop)

    def card_play(self, screen, panel, ct):
        """A person swipes; a trail follows the hand and a fruit splits."""
        h = panel.h
        loop = ct % 2.2
        k = min(1.0, loop / 0.5)
        swing = ease_out(k)
        figure(screen, (panel.centerx - h * 0.1, panel.bottom - h * 0.04), h * 0.62, BLUE,
               right_hand=(1 - swing * 1.4, 1.0), left_hand=(0.4 + 0.3 * math.sin(loop * 6), -0.6))
        # the swipe trail
        pts = []
        for j in range(12):
            a = -0.9 + 1.9 * swing * j / 11
            pts.append((panel.centerx - h * 0.1 + math.cos(a) * h * 0.32 + h * 0.08, panel.bottom - h * 0.55 - math.sin(a) * h * 0.24))
        if k < 1 or loop < 0.8:
            for j in range(len(pts) - 1):
                pygame.draw.line(screen, (200, 230, 255), pts[j], pts[j + 1], max(1, int(h * 0.02 * j / 11)))
        fx, fy = panel.centerx + h * 0.3, panel.centery - h * 0.12
        r = int(h * 0.075)
        if loop < 0.35:
            pygame.draw.circle(screen, (230, 60, 50), (fx, fy), r)
            pygame.draw.line(screen, (90, 160, 60), (fx, fy - r), (fx + r * 0.4, fy - r * 1.4), 4)
        else:
            d = (loop - 0.35) * h * 0.25
            for side in (-1, 1):
                half = pygame.Rect(0, 0, r * 2, r * 2)
                half.center = (fx + side * d, fy + d * 0.8)
                pygame.draw.ellipse(screen, (230, 60, 50), half.inflate(-r * 0.2, 0))
                pygame.draw.ellipse(screen, (255, 230, 200), half.inflate(-r * 1.1, -r * 0.4))
        if loop > 0.35:
            theme.text(screen, theme.font(h * 0.08), "+1", GOLD, outline=2, center=(fx, fy - h * 0.22 - loop * h * 0.05))

    def tile(self, screen, box, fill, picked, since):
        """A small game tile like the home screen's."""
        grow = 1.0 + (0.12 * math.sin(min(1.0, since / 0.3) * math.pi) if picked and since >= 0 else 0.0)
        b = box.inflate(int(box.w * (grow - 1)), int(box.h * (grow - 1)))
        pygame.draw.rect(screen, (30, 26, 60), b, border_radius=12)
        if fill > 0:
            f = b.copy()
            f.h = int(b.h * fill)
            f.bottom = b.bottom
            pygame.draw.rect(screen, (240, 190, 70), f, border_radius=12)
        pygame.draw.rect(screen, (255, 240, 200) if picked or fill else (90, 80, 140), b, 3, border_radius=12)
        theme.text(screen, theme.font(b.h * 0.22), "GAME", GOLD if not fill else theme.INK, outline=0, center=b.center)


# ---- little drawings ----

def figure(screen, foot, height, color, right_hand=(0.0, 1.0), left_hand=(0.0, -1.0)):
    """A friendly stick person standing on `foot` (bottom centre). *_hand = (lift 0..1, side):
    lift 0 = arm down, 1 = straight up; side: +1 out to the person's right on screen."""
    x, y = foot
    s = height
    w = max(3, int(s * 0.045))
    hip = (x, y - s * 0.45)
    neck = (x, y - s * 0.78)
    head = (int(x), int(y - s * 0.88))
    pygame.draw.line(screen, color, (x - s * 0.1, y), hip, w)
    pygame.draw.line(screen, color, (x + s * 0.1, y), hip, w)
    pygame.draw.line(screen, color, hip, neck, w)
    pygame.draw.circle(screen, color, head, int(s * 0.09))
    shoulder = (neck[0], neck[1] + s * 0.03)
    for lift, side in (right_hand, left_hand):
        theta = 0.35 + lift * (math.pi - 0.5)   # from straight down (0) to nearly straight up
        reach = s * 0.34
        hand = (shoulder[0] + (1 if side > 0 else -1) * math.sin(theta) * reach * max(0.3, abs(side)),
                shoulder[1] + math.cos(theta) * reach)
        pygame.draw.line(screen, color, shoulder, hand, w)
        pygame.draw.circle(screen, color, (int(hand[0]), int(hand[1])), int(w * 1.2))


def glove(screen, pos, r):
    x, y = int(pos[0]), int(pos[1])
    r = int(r)
    pygame.draw.circle(screen, (20, 60, 140), (x, y), r + 2)
    pygame.draw.circle(screen, (70, 140, 255), (x, y), r)
    pygame.draw.ellipse(screen, (140, 190, 255), pygame.Rect(x - r * 0.45, y - r * 0.7, r * 0.55, r * 0.35))


def ring(screen, center, r, frac):
    box = pygame.Rect(0, 0, int(2 * r), int(2 * r))
    box.center = (int(center[0]), int(center[1]))
    pygame.draw.circle(screen, (60, 56, 100), box.center, int(r), 5)
    if frac > 0:
        pygame.draw.arc(screen, GREEN, box, math.pi / 2, math.pi / 2 + frac * 2 * math.pi, 5)


def tick(screen, pos, size, color):
    x, y = pos
    pygame.draw.lines(screen, color, False, [(x - size * 0.5, y), (x - size * 0.1, y + size * 0.4),
                                             (x + size * 0.6, y - size * 0.5)], max(3, int(size * 0.18)))


def mouse_pointer(screen, pos, size):
    x, y = pos
    pts = [(0, 0), (0, 1), (0.28, 0.75), (0.45, 1.1), (0.58, 1.04), (0.42, 0.7), (0.75, 0.7)]
    poly = [(x + px * size * 0.6, y + py * size * 0.6) for px, py in pts]
    pygame.draw.polygon(screen, (255, 255, 255), poly)
    pygame.draw.polygon(screen, theme.INK, poly, 2)


def mouse(screen, center, h, pressed):
    body = pygame.Rect(0, 0, int(h * 0.62), int(h))
    body.center = (int(center[0]), int(center[1]))
    pygame.draw.rect(screen, (220, 220, 235), body, border_radius=int(h * 0.31))
    left = pygame.Rect(body.x, body.y, body.w // 2, int(h * 0.42))
    pygame.draw.rect(screen, GOLD if pressed else (190, 190, 210), left,
                     border_top_left_radius=int(h * 0.31))
    pygame.draw.line(screen, (120, 120, 140), (body.centerx, body.y), (body.centerx, body.y + h * 0.42), 2)
    pygame.draw.line(screen, (120, 120, 140), (body.x, body.y + h * 0.42), (body.right, body.y + h * 0.42), 2)


def remote(screen, center, h, t):
    body = pygame.Rect(0, 0, int(h * 0.36), int(h))
    body.center = (int(center[0]), int(center[1]))
    pygame.draw.rect(screen, (45, 45, 60), body, border_radius=int(h * 0.1))
    c = (body.centerx, int(body.y + h * 0.32))
    r = h * 0.12
    lit = int(t * 2.5) % 5   # arrows light in turn, then OK
    for j, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
        p = (c[0] + dx * r * 1.05, c[1] + dy * r * 1.05)
        pygame.draw.circle(screen, GOLD if lit == j else (110, 110, 130), (int(p[0]), int(p[1])), int(r * 0.32))
    pygame.draw.circle(screen, GOLD if lit == 4 else (160, 160, 180), c, int(r * 0.55))
    for j in range(3):
        pygame.draw.circle(screen, (90, 90, 110), (body.centerx, int(body.y + h * (0.62 + j * 0.1))), int(h * 0.03))


def boot_sound(sr, channels):
    """A rising chime for the boot animation, as an int16 array (or None without audio)."""
    import numpy as np
    out = []
    for f, d in ((392, 0.12), (523, 0.12), (659, 0.12), (784, 0.5)):
        t = np.arange(int(sr * d)) / sr
        w = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)) * np.exp(-t * (4 if d > 0.2 else 9))
        out.append(w * np.minimum(1, t * 200))
    a = (np.clip(np.concatenate(out), -1, 1) * 32767 * 0.5).astype(np.int16)
    return np.ascontiguousarray(np.column_stack([a, a]) if channels == 2 else a)
