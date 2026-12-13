"""Mecânicas das fases, iguais nos cinco mundos.

Cada mecânica recebe o desafio já sorteado (data/worlds.py) e só cuida de
jogo e desenho. O Leo anda com a física do mundo (HeroMotion).
"""

from __future__ import annotations

import math

import pygame

from data import speech as S
from data.pedagogical_db import WORD_BY_ID
from data.worlds import WORLDS
from graphics.art import load
from graphics.icons import blit_icon
from graphics.look import (
    GOLD,
    INK,
    WHITE,
    HeroMotion,
    dashed_line,
    draw_bubble,
    draw_golden_arrow,
    draw_hero,
    draw_mouth_widget,
    draw_token,
    mix,
    round_box,
    text,
)
from scenes.phases.base import draw_speaker
from ui.widgets import CardPicker

FIELD = pygame.Rect(70, 170, 1140, 430)
TINT = {1: (22, 101, 52), 2: (12, 74, 110), 3: (30, 58, 138), 4: (146, 64, 14), 5: (76, 29, 149)}
_TRAIN_SPRITES: dict[str, pygame.Surface | None] = {}


def _train_sprite(name: str, size: tuple[int, int]) -> pygame.Surface | None:
    key = f"{name}:{size[0]}x{size[1]}"
    if key not in _TRAIN_SPRITES:
        source = load(name)
        if source is None:
            _TRAIN_SPRITES[key] = None
        else:
            _TRAIN_SPRITES[key] = pygame.transform.smoothscale(source, size)
    return _TRAIN_SPRITES[key]


def fit_size(fonts, label: str, width: int, start: int, minimum: int = 16) -> int:
    size = start
    while size > minimum and fonts.get(size).size(label)[0] > width:
        size -= 2
    return size


class Mechanic:
    def __init__(self, scene):
        self.scene = scene
        self.app = scene.app
        self.c = scene.challenge
        self.world = scene.world
        self.color = WORLDS[self.world]["color"]

    @property
    def tick(self) -> float:
        return self.app.tick

    def unit_speech(self, key: str) -> str:
        if self.world == 5:
            return S.tile(key)
        if key in WORD_BY_ID:
            return S.word(WORD_BY_ID[key])
        if len(key) == 1:
            return S.letter(key)
        return S.syllable(key)

    def panel(self, surface, rect, border=None, radius=22):
        round_box(surface, rect, (255, 255, 255), border or self.color, radius, 4)

    def picture_card(self, surface, icon, rect):
        if not icon:
            return
        self.panel(surface, rect)
        blit_icon(surface, icon, rect.inflate(-24, -24))

    def hero(self, surface, x, y, scale=1.1, facing=1, moving=False):
        draw_hero(surface, x, y, self.tick, scale=scale, facing=facing, moving=moving,
                  support=self.scene.show_answer_hint(), world=self.world)

    def ambient(self, dt, inp):
        pass

    def play(self, dt, inp):
        raise NotImplementedError

    def draw(self, surface):
        raise NotImplementedError

    def solve(self):
        self.scene.succeed()


# =================================================================== 1 — cestas
class CarryMechanic(Mechanic):
    def __init__(self, scene):
        super().__init__(scene)
        self.motion = HeroMotion(self.world, 640, 470, pygame.Rect(60, 170, 1160, 420))
        self.carry = None
        self.baskets = self._baskets()
        orbs = self.c["orbs"]
        span = 900 / max(1, len(orbs) - 1)
        self.orbs = []
        for index, orb in enumerate(orbs):
            self.orbs.append({
                "key": orb["key"], "label": orb["label"],
                "home": (190 + index * span if len(orbs) > 1 else 640, 300 + (index % 2) * 40),
                "shift": index * 1.3,
            })
        for orb in self.orbs:
            orb["x"], orb["base"] = orb["home"]

    def _baskets(self):
        items = self.c["baskets"]
        if len(items) == 1:
            return [(items[0], pygame.Rect(200, 578, 880, 120))]
        width = min(220, (1160 - 20 * (len(items) - 1)) // len(items))
        total = len(items) * width + (len(items) - 1) * 20
        x = (1280 - total) // 2
        return [(item, pygame.Rect(x + index * (width + 20), 590, width, 110)) for index, item in enumerate(items)]

    def _y(self, orb):
        return orb["base"] + math.sin(self.tick * 2 + orb["shift"]) * 14

    def ambient(self, dt, inp):
        self.motion.update(dt, inp)

    def play(self, dt, inp):
        self.motion.update(dt, inp)
        if self.carry is None:
            if inp.confirm and self.scene.may_demonstrate():
                orb = next(orb for orb in self.orbs if orb["key"] == self.c["answer"])
                self._pick(orb)
                return
            self._try_pickup(reach=46 if not inp.confirm else 70)
        else:
            self._try_drop()

    def _try_pickup(self, reach):
        for orb in self.orbs:
            if math.hypot(orb["x"] - self.motion.x, self._y(orb) - self.motion.y) < reach:
                self._pick(orb)
                return

    def _pick(self, orb):
        self.carry = orb
        self.orbs.remove(orb)
        self.app.audio.play_sfx("collect")
        self.app.speak(self.unit_speech(orb["key"]))

    def _try_drop(self):
        body = pygame.Rect(0, 0, 70, 70)
        body.center = (int(self.motion.x), int(self.motion.y + 40))
        for item, rect in self.baskets:
            if body.colliderect(rect.inflate(-10, -6)):
                orb, self.carry = self.carry, None
                if item["key"] == self.c["target"] and orb["key"] == self.c["answer"]:
                    self.scene.succeed()
                else:
                    orb["x"], orb["base"] = orb["home"]
                    self.orbs.append(orb)
                    self.motion.place(self.motion.x, 470)
                    self.scene.miss()
                return

    def draw(self, surface):
        fonts = self.app.fonts
        sentence = self.c.get("sentence")
        if self.c.get("picture"):
            self.picture_card(surface, self.c["picture"], pygame.Rect(30, 96, 170, 150))
        hint = self.c["answer"] if self.scene.show_answer_hint() else None
        for item, rect in self.baskets:
            target = item["key"] == self.c["target"]
            glow = hint and target
            fill = mix(self.color, INK, 0.25)
            pulse = rect.inflate(8, 8) if (glow or (self.carry and target and self.scene.show_hint_arrow())) else rect
            round_box(surface, pulse, fill, GOLD if glow else WHITE, 22, 5 if glow else 3)
            if item.get("icon"):
                blit_icon(surface, item["icon"], rect.inflate(-rect.w * 0.35, -20))
            elif sentence:
                lines = fonts.wrap(item["label"], 30, rect.w - 40)
                for number, line in enumerate(lines[:2]):
                    text(surface, fonts, line, 30, (rect.centerx, rect.y + 18 + number * 40), WHITE, INK, "midtop")
            else:
                size = fit_size(fonts, item["label"], rect.w - 20, 44)
                text(surface, fonts, item["label"], size, rect.center, WHITE, INK, "center")
        for orb in self.orbs:
            y = self._y(orb)
            lit = orb["key"] == hint
            draw_token(surface, fonts, orb["x"], y, orb["label"], lit, self.tick, 40, self.world)
            if lit and self.scene.show_hint_arrow():
                draw_golden_arrow(surface, orb["x"], y - 10, self.tick)
        if self.carry and self.scene.show_hint_arrow():
            rect = next(rect for item, rect in self.baskets if item["key"] == self.c["target"])
            dashed_line(surface, (254, 240, 138), (self.motion.x, self.motion.y + 20), (rect.centerx, rect.y + 6), 6, 14, 10)
        self.hero(surface, self.motion.x, self.motion.y + 30, 1.1, self.motion.facing, self.motion.moving)
        if self.carry:
            draw_token(surface, fonts, self.motion.x, self.motion.y - 70, self.carry["label"], False, self.tick, 32, self.world)


# =================================================================== 2 — bolhas
class BubblesMechanic(Mechanic):
    def __init__(self, scene):
        super().__init__(scene)
        self.motion = HeroMotion(self.world, 760, 560, pygame.Rect(340, 170, 870, 450))
        cards = self.c["cards"]
        self.bubbles = []
        for index, card in enumerate(cards):
            self.bubbles.append({
                "card": card,
                "x": 450 + index * (700 / max(1, len(cards) - 1)),
                "y": 260 + (index % 3) * 110,
                "speed": 32 + (index % 3) * 9,
                "wobble": index * 1.7,
            })
        self.cooldown = 0.0
        self.busy: set[int] = set()

    def _float(self, dt):
        for bubble in self.bubbles:
            bubble["wobble"] += dt * 3
            bubble["x"] += math.sin(bubble["wobble"]) * 20 * dt
            bubble["y"] -= bubble["speed"] * dt
            if bubble["y"] < 170:
                bubble["y"] = 640
                bubble["x"] = min(1160, max(400, bubble["x"]))

    def ambient(self, dt, inp):
        self.motion.update(dt, inp)
        self._float(dt)

    def play(self, dt, inp):
        self.motion.update(dt, inp)
        self._float(dt)
        self.cooldown = max(0.0, self.cooldown - dt)
        if inp.confirm and self.scene.may_demonstrate():
            self.scene.succeed()
            return
        for bubble in self.bubbles:
            key = id(bubble)
            dist = math.hypot(self.motion.x - bubble["x"], self.motion.y - bubble["y"])
            if dist > 110:
                self.busy.discard(key)
            elif dist < 72 and key not in self.busy and self.cooldown <= 0:
                self.busy.add(key)
                self._pop(bubble)
                return

    def _pop(self, bubble):
        self.app.audio.play_sfx("pop")
        if bubble["card"]["id"] == self.c["answer"]:
            self.scene.succeed()
            return
        bubble["y"] = 640
        self.cooldown = 0.6
        self.scene.miss()

    def draw(self, surface):
        fonts = self.app.fonts
        card = pygame.Rect(28, 150, 280, 450)
        self.panel(surface, card)
        cue = self.c.get("cue") or {}
        if self.c.get("sentence"):
            draw_speaker_badge(surface, fonts, card, self.tick)
        else:
            mouth = self.c.get("mouth")
            if mouth:
                draw_mouth_widget(surface, fonts, card.centerx, 250, mouth, self.c.get("caption", ""), self.tick,
                                  talking=self.scene.mouth_time > 0)
            else:
                text(surface, fonts, "ESCUTE", 24, (card.centerx, 180), INK, None, "midtop")
                pygame.draw.circle(surface, (245, 158, 11), (card.centerx, 280), 54)
                draw_speaker(surface, (card.centerx, 280), 26)
            if cue.get("icon"):
                blit_icon(surface, cue["icon"], pygame.Rect(card.x + 60, 380, 160, 140))
            if cue.get("label") and self.c.get("show_text"):
                text(surface, fonts, cue["label"], 26, (card.centerx, 540), INK, None, "midtop")
        hint = self.c["answer"] if self.scene.show_answer_hint() else None
        for bubble in self.bubbles:
            item = bubble["card"]
            lit = item["id"] == hint
            label = item["label"] if (self.c.get("show_text") or self.scene.labels_help()) else ""
            draw_bubble(surface, fonts, (bubble["x"], bubble["y"]), 72,
                        lambda dest, rect, name=item["icon"]: blit_icon(dest, name, rect), label, lit)
            if lit and self.scene.show_hint_arrow():
                draw_golden_arrow(surface, bubble["x"], bubble["y"] - 40, self.tick)
        self.hero(surface, self.motion.x, self.motion.y, 1.15, self.motion.facing, self.motion.moving)


def draw_speaker_badge(surface, fonts, card, tick):
    text(surface, fonts, "ESCUTE", 26, (card.centerx, card.y + 40), INK, None, "midtop")
    center = (card.centerx, card.centery)
    pygame.draw.circle(surface, (245, 158, 11), center, 70)
    draw_speaker(surface, center, 30)
    for ring in range(3):
        radius = 80 + ring * 18 + int((tick * 30) % 18)
        pygame.draw.circle(surface, (253, 186, 116), center, radius, 2)


# =================================================================== 3 — placas e figuras
class PickMechanic(Mechanic):
    def __init__(self, scene):
        super().__init__(scene)
        self.picker = CardPicker()
        self.cards = self.c["cards"]
        self.picker.set_count(len(self.cards))
        self.walk = 0.0
        self.walk_from = 640.0
        self.walk_to = 640.0
        self.hy = 560.0
        self.facing = 1
        self.pending = None
        self.success_walk = False
        self.revealed = False
        rects = self._rects()
        if rects:
            # começa já perto das cartas
            self.walk_from = self.walk_to = float(rects[0].centerx)
            self.hy = float(rects[0].bottom + 36)

    def _rects(self):
        count = len(self.cards)
        if self.c.get("wide"):
            return [pygame.Rect(240, 250 + index * 104, 1000, 88) for index in range(count)]
        width = 240 if count <= 3 else (210 if count == 4 else 180)
        gap = 22
        total = count * width + (count - 1) * gap
        x = (1280 - total) // 2
        return [pygame.Rect(x + index * (width + gap), 270, width, 230) for index in range(count)]

    def play(self, dt, inp):
        if self.walk:
            self.walk += dt
            duration = 0.9 if self.success_walk else 0.42
            if self.walk >= duration:
                self.walk = 0.0
                self.walk_from = self.walk_to
                if self.success_walk:
                    self.scene.succeed()
                    return
                if self.pending is not None:
                    choice = self.pending
                    self.pending = None
                    self.revealed = True
                    if self.cards[choice]["id"] == self.c["answer"]:
                        self.app.audio.play_sfx("collect")
                        self.success_walk = True
                        self.walk = 0.01
                    else:
                        self.scene.miss()
            return
        choice = self.picker.update(inp, len(self.cards))
        if choice == "__nav__":
            self.app.audio.play_sfx("navigate")
        elif isinstance(choice, int):
            if self.scene.may_demonstrate():
                choice = next(index for index, card in enumerate(self.cards) if card["id"] == self.c["answer"])
            rect = self._rects()[choice]
            self.pending = choice
            self.success_walk = False
            self.walk_from = self.walk_to
            self.walk_to = float(rect.centerx)
            self.facing = 1 if self.walk_to >= self.walk_from else -1
            self.hy = float(rect.bottom + 36)
            self.walk = 0.01

    def solve(self):
        self.scene.succeed()

    def draw(self, surface):
        fonts = self.app.fonts
        sign = self.c.get("sign") or {}
        banner = pygame.Rect(40, 92, 1200, 140)
        self.panel(surface, banner)
        x = banner.x + 24
        if sign.get("icon"):
            blit_icon(surface, sign["icon"], pygame.Rect(x, banner.y + 10, 130, 120))
            x += 150
        if sign.get("listen"):
            pygame.draw.circle(surface, (245, 158, 11), (x + 60, banner.centery), 52)
            draw_speaker(surface, (x + 60, banner.centery), 24)
            x += 140
        if sign.get("text"):
            width = banner.right - x - 30
            size = fit_size(fonts, sign["text"], width, 80 if len(sign["text"]) <= 3 else 56, 26)
            lines = [sign["text"]] if fonts.get(size).size(sign["text"])[0] <= width else fonts.wrap(sign["text"], size, width)
            for number, line in enumerate(lines[:2]):
                y = banner.centery - (len(lines[:2]) - 1) * (size // 2 + 4) + number * (size + 8)
                text(surface, fonts, line, size, (x + width // 2, y), INK, None, "center")
        rects = self._rects()
        hint = None
        if self.scene.show_answer_hint():
            hint = next((index for index, card in enumerate(self.cards) if card["id"] == self.c["answer"]), None)
        self.picker.draw_frame(surface, rects, self.app.palette, self.tick, hint, self.scene.show_hint_arrow())
        for rect, card in zip(rects, self.cards):
            show_label = card.get("label") and (not card.get("icon") or self.revealed or self.scene.labels_help())
            if card.get("icon"):
                area = rect.inflate(-40, -70 if show_label else -40)
                area.y = rect.y + 16
                blit_icon(surface, card["icon"], area)
            if show_label:
                size = fit_size(fonts, card["label"], rect.w - 24, 30 if card.get("icon") or self.c.get("wide") else 64, 18)
                pos = (rect.centerx, rect.bottom - 26) if card.get("icon") else rect.center
                text(surface, fonts, card["label"], size, pos, INK, None, "center")
        duration = 0.9 if self.success_walk else 0.42
        progress = min(1.0, self.walk / duration) if self.walk else 0.0
        eased = progress * progress * (3 - 2 * progress)
        hx = self.walk_from + (self.walk_to - self.walk_from) * eased if self.walk else self.walk_from
        self.hero(surface, hx, self.hy, 0.95, self.facing, bool(self.walk))


# =================================================================== 4 — traçado
class TraceMechanic(Mechanic):
    def __init__(self, scene):
        super().__init__(scene)
        self.board = pygame.Rect(300, 190 if self.c.get("display") else 150, 760, 440 if self.c.get("display") else 480)
        glyphs = self.c["glyphs"]
        weights = [0.4 if glyph.get("narrow") else 1.0 for glyph in glyphs]
        inner = self.board.inflate(-70, -50)
        unit = min(inner.w / sum(weights), inner.h * 0.8)
        x = inner.centerx - unit * sum(weights) / 2
        self.boxes = []
        self.strokes = []
        for glyph, weight in zip(glyphs, weights):
            box = pygame.Rect(int(x), inner.y, int(unit * weight), inner.h)
            self.boxes.append((glyph["char"], box))
            cell = self._cell(glyph["char"], box)
            for stroke in glyph["strokes"]:
                if len(stroke) >= 2:
                    self.strokes.append([self._map(point, cell) for point in stroke])
                elif len(stroke) == 1:
                    point = self._map(stroke[0], cell)
                    self.strokes.append([point, point])
            x += unit * weight
        self.stroke = 0
        self.step = 0
        self.cursor = list(self.strokes[0][0])
        self.done_strokes: list[list] = []

    def _glyph_size(self, char, box) -> int:
        return fit_size(self.app.fonts, char, int(box.w * 0.92), int(box.h * 0.95), 40)

    def _cell(self, char, box):
        """Área 0–100 dos traços, ajustada à tinta da letra desenhada (traços vão de ~16 a 84 e 14 a 90)."""
        surf = self.app.fonts.get(self._glyph_size(char, box)).render(char, True, (0, 0, 0))
        ink = surf.get_bounding_rect()
        if ink.w < 4 or ink.h < 4:
            return box
        ink.move_ip(box.centerx - surf.get_width() // 2, box.centery - surf.get_height() // 2)
        height = ink.h / 0.76
        width = max(ink.w / 0.68, height * 0.5)
        return pygame.Rect(int(ink.centerx - width / 2), int(ink.y - 0.14 * height), int(width), int(height))

    @staticmethod
    def _map(point, box):
        return (box.x + point[0] / 100 * box.w, box.y + point[1] / 100 * box.h)

    def _advance(self):
        points = self.strokes[self.stroke]
        if self.step < len(points) - 1:
            self.step += 1
            self.app.audio.play_sfx("collect")
        if self.step < len(points) - 1:
            return
        self.done_strokes.append(points)
        if self.stroke < len(self.strokes) - 1:
            self.stroke += 1
            self.step = 0
            self.cursor = list(self.strokes[self.stroke][0])
            return
        self.scene.succeed()

    def play(self, dt, inp):
        if self.scene.celebrate > 0:
            return
        points = self.strokes[self.stroke]
        if self.scene.may_demonstrate():
            if self.step < len(points) - 1:
                target = points[self.step + 1]
                self.cursor[0] += (target[0] - self.cursor[0]) * min(1, dt * 4)
                self.cursor[1] += (target[1] - self.cursor[1]) * min(1, dt * 4)
                if math.hypot(target[0] - self.cursor[0], target[1] - self.cursor[1]) < 12:
                    self._advance()
            else:
                self._advance()
            return
        self.cursor[0] = min(1240, max(40, self.cursor[0] + inp.held_x * 380 * dt))
        self.cursor[1] = min(690, max(110, self.cursor[1] + inp.held_y * 380 * dt))
        if self.app.input.device == "mouse" and inp.device == "mouse":
            self.cursor = [float(inp.pointer[0]), float(inp.pointer[1])]
        if self.step >= len(points) - 1:
            self._advance()
            return
        radius = self.scene.tolerance(64 if self.app.adaptive.support >= 3 else 52, 44, 38)
        target = points[self.step + 1]
        if math.hypot(target[0] - self.cursor[0], target[1] - self.cursor[1]) <= radius:
            self._advance()

    def draw(self, surface):
        fonts = self.app.fonts
        if self.c.get("display"):
            banner = pygame.Rect(300, 92, 760, 84)
            self.panel(surface, banner)
            size = fit_size(fonts, self.c["display"], banner.w - 40, 44, 22)
            text(surface, fonts, self.c["display"], size, banner.center, INK, None, "center")
        if self.c.get("picture"):
            self.picture_card(surface, self.c["picture"], pygame.Rect(40, 200, 220, 200))
        round_box(surface, self.board, (255, 251, 235), self.color, 26, 6)
        guide = (203, 213, 225)
        for char, box in self.boxes:
            size = self._glyph_size(char, box)
            text(surface, fonts, char, size, box.center, mix(guide, WHITE, 0.4), None, "center")
        for stroke in self.done_strokes:
            closed = len(stroke) > 2 and math.hypot(stroke[0][0] - stroke[-1][0], stroke[0][1] - stroke[-1][1]) < 2
            pygame.draw.lines(surface, (22, 163, 74), closed, stroke, 12)
        points = self.strokes[self.stroke]
        done = points[: self.step + 1]
        if len(done) > 1:
            closed = (
                self.step >= len(points) - 1
                and math.hypot(points[0][0] - points[-1][0], points[0][1] - points[-1][1]) < 2
            )
            pygame.draw.lines(surface, (22, 163, 74), closed, done if not closed else points, 12)
        show_numbers = self.scene.difficulty != "dificil" or self.step == 0
        last = len(points) - 1
        loop = last > 1 and math.hypot(points[0][0] - points[-1][0], points[0][1] - points[-1][1]) < 2
        for index, point in enumerate(points):
            if loop and index == last:
                continue  # ponto final = inicial; só conta a conexão de volta
            reached = index <= self.step
            nxt = index == self.step + 1 or (loop and index == 0 and self.step == last - 1)
            color = GOLD if reached else ((56, 189, 248) if nxt else (148, 163, 184))
            pygame.draw.circle(surface, color, (int(point[0]), int(point[1])), 15 if nxt else 12)
            if show_numbers and not reached:
                text(surface, fonts, str(index + 1), 16, point, INK, None, "center")
        pygame.draw.circle(surface, (225, 29, 72), (int(self.cursor[0]), int(self.cursor[1])), 13)
        pygame.draw.circle(surface, WHITE, (int(self.cursor[0]), int(self.cursor[1])), 13, 3)
        for index in range(len(self.strokes)):
            dot = (self.board.x + 30 + index * 24, self.board.bottom - 24)
            pygame.draw.circle(surface, GOLD if index < self.stroke else ((56, 189, 248) if index == self.stroke else (148, 163, 184)), dot, 8)
        self.hero(surface, 1160, 600, 1.0, -1, False)


# =================================================================== 5 — campo (pegar na ordem)
class PlatformMechanic(Mechanic):
    def __init__(self, scene):
        super().__init__(scene)
        self.motion = HeroMotion(self.world, 160, 520, pygame.Rect(90, 230, 1110, 400))
        units = list(self.c["units"])
        pieces = [{"label": unit, "index": index, "decoy": False} for index, unit in enumerate(units)]
        pieces += [{"label": unit, "index": -1, "decoy": True} for unit in self.c.get("decoys", [])]
        slots = self._slots(len(pieces))
        order = list(range(len(pieces)))
        if self.c.get("level", 0):
            scene.rng.shuffle(order)
        for piece, slot in zip(pieces, (slots[index] for index in order)):
            piece["x"], piece["y"] = slot
            piece["got"] = False
        self.pieces = pieces
        self.units = units
        self.next = 0
        self.busy: set[int] = set()
        self.cooldown = 0.0

    def _slots(self, count):
        cols = 4 if count > 4 else max(2, count)
        rows = math.ceil(count / cols)
        slots = []
        for index in range(count):
            col, row = index % cols, index // cols
            x = 330 + col * (760 / max(1, cols - 1))
            y = 300 + row * (220 / max(1, rows - 1)) if rows > 1 else 400
            if self.c.get("level", 0):
                x += ((index * 37) % 60) - 30
                y += ((index * 19) % 40) - 20
            slots.append((x, y))
        return slots

    def ambient(self, dt, inp):
        self.motion.update(dt, inp)

    def play(self, dt, inp):
        self.motion.update(dt, inp)
        self.cooldown = max(0.0, self.cooldown - dt)
        if inp.confirm and self.scene.may_demonstrate():
            piece = next(piece for piece in self.pieces if piece["index"] == self.next)
            self._touch(piece)
            return
        for piece in self.pieces:
            if piece["got"]:
                continue
            key = id(piece)
            dist = math.hypot(piece["x"] - self.motion.x, piece["y"] - self.motion.y)
            if dist > 92:
                self.busy.discard(key)
            elif dist < 58 and key not in self.busy and self.cooldown <= 0:
                self._touch(piece)
                return

    def _touch(self, piece):
        if piece["decoy"] or piece["label"] != self.units[self.next]:
            self.busy.add(id(piece))
            self.cooldown = 0.6
            self.scene.miss()
            return
        piece["got"] = True
        self.next += 1
        self.app.audio.play_sfx("collect")
        self.app.speak(self.unit_speech(piece["label"]))
        if self.next >= len(self.units):
            self.scene.succeed()

    def draw(self, surface):
        fonts = self.app.fonts
        if self.c.get("picture"):
            self.picture_card(surface, self.c["picture"], pygame.Rect(30, 96, 180, 160))
        template = self.c["template"]
        widths = []
        for item in template:
            label = item if isinstance(item, str) else self.units[item]
            widths.append(max(52, fonts.get(26).size(label)[0] + 24))
        total = sum(widths) + 8 * (len(widths) - 1)
        x = max(230, 640 - total // 2)
        bar = pygame.Rect(x - 16, 96, total + 32, 72)
        round_box(surface, bar, (255, 255, 255), self.color, 18, 4)
        for item, width in zip(template, widths):
            slot = pygame.Rect(x, 106, width, 52)
            if isinstance(item, str):
                text(surface, fonts, item, 30, slot.center, (100, 116, 139), None, "center")
            else:
                got = item < self.next
                waiting = item == self.next
                round_box(surface, slot, (22, 163, 74) if got else (241, 245, 249), WHITE if got else (self.color if waiting else (203, 213, 225)), 10, 3 if waiting else 2)
                if got or (waiting and self.scene.show_answer_hint()):
                    text(surface, fonts, self.units[item], 26, slot.center, WHITE if got else (148, 163, 184), None, "center")
            x += width + 8
        hint = self.scene.show_hint_arrow()
        for piece in self.pieces:
            if piece["got"]:
                continue
            lit = hint and piece["index"] == self.next
            draw_token(surface, fonts, piece["x"], piece["y"], piece["label"], lit, self.tick, 36, self.world)
            if lit:
                draw_golden_arrow(surface, piece["x"], piece["y"] - 6, self.tick)
        self.hero(surface, self.motion.x, self.motion.y + 30, 1.05, self.motion.facing, self.motion.moving)


# =================================================================== 6 — oficina
class ForgeMechanic(Mechanic):
    def __init__(self, scene):
        super().__init__(scene)
        self.rows = self.c["rows"]
        self.row = 0
        self.cols = [0, 0]
        self.picked = [None, None]
        self.fusing = 0.0

    def _layout(self, row):
        items = self.rows[row]
        fonts = self.app.fonts
        widths = [max(110, fonts.get(30).size(item)[0] + 40) for item in items]
        total = sum(widths) + 16 * (len(items) - 1)
        scale = min(1.0, 980 / total)
        widths = [int(width * scale) for width in widths]
        total = sum(widths) + 16 * (len(items) - 1)
        x = 290 + (980 - total) // 2
        y = 360 if row == 0 else 510
        rects = []
        for width in widths:
            rects.append(pygame.Rect(x, y, width, 96))
            x += width + 16
        return rects

    def play(self, dt, inp):
        if self.fusing:
            self.fusing += dt
            if self.fusing > 0.8:
                self.scene.succeed()
            return
        if inp.up or inp.down:
            self.row = 1 - self.row
            self.app.audio.play_sfx("navigate")
        if inp.left or inp.right:
            step = -1 if inp.left else 1
            self.cols[self.row] = (self.cols[self.row] + step) % len(self.rows[self.row])
            self.app.audio.play_sfx("navigate")
        chosen = None
        if inp.click:
            for row in range(2):
                for index, rect in enumerate(self._layout(row)):
                    if rect.collidepoint(inp.mouse):
                        self.row, self.cols[row] = row, index
                        chosen = row
        elif inp.confirm:
            chosen = self.row
        if chosen is None:
            return
        if self.scene.may_demonstrate():
            self.picked = list(self.c["answer"])
        else:
            value = self.rows[chosen][self.cols[chosen]]
            self.picked[chosen] = value
            if self.world != 5:
                self.app.speak(self.unit_speech(value))
            self.app.audio.play_sfx("collect")
            if self.picked[1 - chosen] is None:
                self.row = 1 - chosen
                return
        if self.picked == list(self.c["answer"]):
            self.fusing = 0.01
            self.app.audio.play_sfx("fuse")
        else:
            self.picked = [None, None]
            self.row = 0
            self.scene.miss()

    def draw(self, surface):
        fonts = self.app.fonts
        if self.c.get("picture"):
            self.picture_card(surface, self.c["picture"], pygame.Rect(40, 150, 210, 190))
        machine = pygame.Rect(290, 110, 980, 200)
        round_box(surface, machine, mix(self.color, INK, 0.55), GOLD, 24, 5)
        joiner = self.c.get("joiner", "")
        left = self.picked[0] or ("____" if self.world == 5 else "?")
        right = self.picked[1] or ("____" if self.world == 5 else "?")
        formed = left + joiner + right
        display = self.c.get("display")
        if display and self.fusing == 0:
            text(surface, fonts, display, 34, (machine.centerx, machine.y + 36), (254, 240, 138), None, "center")
        elif self.fusing:
            text(surface, fonts, self.c["result"], 34, (machine.centerx, machine.y + 36), (254, 240, 138), None, "center")
        size = fit_size(fonts, formed, machine.w - 60, 72, 26)
        glow = WHITE if not self.fusing else GOLD
        text(surface, fonts, formed, size, (machine.centerx, machine.centery + 24), glow, INK, "center")
        hint = self.c["answer"] if self.scene.show_answer_hint() else None
        for row in range(2):
            rects = self._layout(row)
            title = self.c.get("titles", ("", ""))[row]
            text(surface, fonts, title, 20, (rects[0].x, rects[0].y - 26), WHITE, INK, "topleft")
            for index, (rect, item) in enumerate(zip(rects, self.rows[row])):
                selected = self.row == row and self.cols[row] == index
                picked = self.picked[row] == item
                fill = GOLD if picked else ((255, 255, 255) if not selected else (254, 249, 195))
                round_box(surface, rect, fill, self.color if selected else (148, 163, 184), 16, 5 if selected else 2)
                if hint and item == hint[row]:
                    pygame.draw.rect(surface, GOLD, rect.inflate(10, 10), 4, border_radius=18)
                size = fit_size(fonts, item, rect.w - 16, 44, 18)
                text(surface, fonts, item, size, rect.center, INK, None, "center")
        self.hero(surface, 120, 640, 0.9, 1, bool(self.fusing))


# =================================================================== 7 — tambor
class RhythmMechanic(Mechanic):
    """Leo pula na cama elástica; cada pulo revela um pedaço da resposta."""

    WAIT = 1.5

    def __init__(self, scene):
        super().__init__(scene)
        self.taps = 0
        self.idle = 0.0
        self.waves: list[float] = []
        self.reveal = False
        self.hold = 0.0
        self.demo = 0
        self.demo_time = 0.0
        self.bounce = 0.0

    def play(self, dt, inp):
        self.waves = [age + dt for age in self.waves if age < 0.8]
        self.bounce = max(0.0, self.bounce - dt)
        if self.hold:
            self.hold -= dt
            if self.hold <= 0:
                self.scene.succeed()
            return
        if self.scene.may_demonstrate() and self.taps == 0 and not self.demo and inp.confirm:
            self.demo = self.c["answer"]
        if self.demo:
            self.demo_time += dt
            if self.demo_time > 0.55:
                self.demo_time = 0.0
                self._tap()
                self.demo -= 1
            return
        if inp.confirm or inp.click:
            self._tap()
            return
        if self.taps:
            self.idle += dt
            if self.idle >= self.WAIT:
                self._check()

    def _tap(self):
        self.taps += 1
        self.idle = 0.0
        self.waves.append(0.0)
        self.bounce = 0.45
        self.app.audio.play_sfx("jump")
        pieces = self.c["spoken_pieces"]
        if self.taps <= len(pieces):
            self.app.speak(pieces[self.taps - 1])

    def _check(self):
        if self.taps == self.c["answer"]:
            self.reveal = True
            self.hold = 1.0
        else:
            self.taps = 0
            self.idle = 0.0
            self.scene.miss()

    def draw(self, surface):
        fonts = self.app.fonts
        if self.c.get("picture"):
            self.picture_card(surface, self.c["picture"], pygame.Rect(60, 140, 260, 240))
        display = self.c.get("display")
        if display and (self.reveal or self.scene.show_answer_hint() or self.world == 5):
            size = fit_size(fonts, display, 860, 40, 20)
            text(surface, fonts, display, size, (800, 130), WHITE, INK, "center")
        # Só mostra os pedaços já pulados — sem caixas vazias que entregam a resposta.
        shown = self.c["pieces"][: self.taps] if not self.reveal else self.c["pieces"]
        if shown:
            widths = [max(90, fonts.get(30).size(piece)[0] + 36) for piece in shown]
            total = sum(widths) + 14 * (len(shown) - 1)
            x = 800 - total // 2
            for piece, width in zip(shown, widths):
                rect = pygame.Rect(x, 200, width, 84)
                round_box(surface, rect, GOLD, WHITE, 16, 3)
                text(surface, fonts, piece, fit_size(fonts, piece, width - 12, 34, 16), rect.center, INK, None, "center")
                x += width + 14
        bed = pygame.Rect(0, 0, 320, 90)
        bed.center = (800, 520)
        # estrutura da cama elástica
        pygame.draw.rect(surface, (71, 85, 105), (bed.x + 20, bed.bottom - 8, 18, 70), border_radius=4)
        pygame.draw.rect(surface, (71, 85, 105), (bed.right - 38, bed.bottom - 8, 18, 70), border_radius=4)
        pygame.draw.ellipse(surface, (30, 41, 59), bed.move(0, 10))
        pygame.draw.ellipse(surface, (56, 189, 248), bed)
        pygame.draw.ellipse(surface, (14, 165, 233), bed.inflate(-36, -28))
        pygame.draw.ellipse(surface, WHITE, bed, 4)
        for bolt in range(8):
            angle = bolt * math.tau / 8
            bx = bed.centerx + math.cos(angle) * (bed.w * 0.42)
            by = bed.centery + math.sin(angle) * (bed.h * 0.38)
            pygame.draw.circle(surface, (250, 204, 21), (int(bx), int(by)), 5)
        for age in self.waves:
            pygame.draw.ellipse(surface, GOLD, bed.inflate(int(age * 80), int(age * 40)), 3)
        text(surface, fonts, f"Pulos: {self.taps}", 26, (800, 620), WHITE, INK, "midtop")
        jump = abs(math.sin((0.45 - self.bounce) / 0.45 * math.pi)) * 70 if self.bounce else 0
        self.hero(surface, bed.centerx, bed.y - 10 - jump, 1.15, 1, bool(self.bounce))


# =================================================================== 8 — trem (ordenar)
class SequenceMechanic(Mechanic):
    WALK = 0.4

    def __init__(self, scene):
        super().__init__(scene)
        self.pool = list(self.c["tiles"])
        self.used = [False] * len(self.pool)
        self.placed: list[str] = []
        self.focus = 0
        self.ride = 0.0
        self.checked = False
        self.pending = None
        self.walk = 0.0
        self.facing = 1
        rects = self._pool_rects()
        # Leo começa já perto das letras/sílabas
        start = rects[0] if rects else pygame.Rect(200, 430, 100, 86)
        self.hx = float(start.centerx)
        self.hy = float(start.bottom + 48)
        self.walk_from = (self.hx, self.hy)
        self.walk_to = (self.hx, self.hy)

    def _wagon_rects(self):
        count = len(self.c["answer"])
        width = min(170, (960 - 14 * (count - 1)) // count)
        total = count * width + 14 * (count - 1)
        x = 290 + (960 - total) // 2
        return [pygame.Rect(x + index * (width + 14), 170, width, 104) for index in range(count)]

    def _pool_rects(self):
        count = len(self.pool)
        width = min(160, (1160 - 14 * (count - 1)) // count)
        total = count * width + 14 * (count - 1)
        x = (1280 - total) // 2
        return [pygame.Rect(x + index * (width + 14), 430, width, 86) for index in range(count)]

    def _hero_pose(self):
        if not self.walk:
            return self.hx, self.hy, False
        progress = min(1.0, self.walk / self.WALK)
        eased = progress * progress * (3 - 2 * progress)
        x = self.walk_from[0] + (self.walk_to[0] - self.walk_from[0]) * eased
        y = self.walk_from[1] + (self.walk_to[1] - self.walk_from[1]) * eased
        return x, y, True

    def _go_to(self, x: float, y: float, pick: int | None = None):
        self.walk_from = self._hero_pose()[:2]
        self.walk_to = (x, y)
        self.facing = 1 if x >= self.walk_from[0] else -1
        self.walk = 0.01
        self.pending = pick

    def _apply_pick(self, pick: int):
        self.used[pick] = True
        self.placed.append(self.pool[pick])
        self.app.audio.play_sfx("collect")
        self.app.speak(self.unit_speech(self.pool[pick]))
        self.hx, self.hy = self.walk_to
        if len(self.placed) == len(self.c["answer"]):
            if self.placed == list(self.c["answer"]):
                self.ride = 0.01
                self.app.audio.play_sfx("unlock")
            elif not self.checked:
                self.checked = True
                self.scene.miss()
                self._clear()

    def play(self, dt, inp):
        if self.ride:
            self.ride += dt
            if self.ride > 1.2:
                self.scene.succeed()
            return
        if self.walk:
            self.walk += dt
            if self.walk >= self.WALK:
                self.walk = 0.0
                self.hx, self.hy = self.walk_to
                if self.pending is not None:
                    pick = self.pending
                    self.pending = None
                    self._apply_pick(pick)
            return
        free = [index for index, used in enumerate(self.used) if not used]
        if free and self.focus not in free:
            self.focus = free[0]
        if free and (inp.left or inp.right):
            position = free.index(self.focus)
            self.focus = free[(position + (1 if inp.right else -1)) % len(free)]
            self.app.audio.play_sfx("navigate")
        if inp.down or inp.up:
            self._undo()
            return
        pick = None
        if inp.click:
            for index, rect in enumerate(self._pool_rects()):
                if rect.collidepoint(inp.mouse) and not self.used[index]:
                    pick = index
            for rect in self._wagon_rects():
                if rect.collidepoint(inp.mouse):
                    self._undo()
                    return
        elif inp.confirm and free:
            pick = self.focus
        if pick is None or len(self.placed) >= len(self.c["answer"]):
            return
        if self.scene.may_demonstrate():
            answer = list(self.c["answer"])
            if self.placed != answer[: len(self.placed)]:
                self._clear()
            expected = answer[len(self.placed)]
            pick = next((index for index, tile in enumerate(self.pool) if tile == expected and not self.used[index]), pick)
        rect = self._pool_rects()[pick]
        self._go_to(float(rect.centerx), float(rect.bottom + 48), pick)

    def _undo(self):
        if self.walk or not self.placed:
            return
        last = self.placed.pop()
        for index in range(len(self.pool) - 1, -1, -1):
            if self.pool[index] == last and self.used[index]:
                self.used[index] = False
                self.focus = index
                rect = self._pool_rects()[index]
                self._go_to(float(rect.centerx), float(rect.bottom + 48), None)
                break
        self.checked = False

    def _clear(self):
        self.placed = []
        self.used = [False] * len(self.pool)
        self.checked = False
        self.pending = None
        self.walk = 0.0
        rects = self._pool_rects()
        if rects:
            self.hx = float(rects[0].centerx)
            self.hy = float(rects[0].bottom + 48)
            self.walk_from = self.walk_to = (self.hx, self.hy)

    def draw(self, surface):
        fonts = self.app.fonts
        if self.c.get("picture"):
            self.picture_card(surface, self.c["picture"], pygame.Rect(40, 150, 220, 200))
        shift = int(self.ride * 900)
        wagons = self._wagon_rects()
        hint = self.c["answer"] if self.scene.show_answer_hint() else None
        # trilho
        pygame.draw.rect(surface, (120, 53, 15), (0, 302, 1280, 14))
        pygame.draw.rect(surface, (161, 98, 7), (0, 304, 1280, 6))
        for tie in range(0, 1280, 36):
            pygame.draw.rect(surface, (92, 64, 40), (tie, 298, 22, 8), border_radius=2)
        for index, rect in enumerate(wagons):
            rect = rect.move(shift, 0)
            _draw_wagon(surface, fonts, rect, self.color,
                        self.placed[index] if index < len(self.placed) else None,
                        hint[index] if hint and index == len(self.placed) else None)
            if index < len(wagons) - 1:
                nxt = wagons[index + 1].move(shift, 0)
                pygame.draw.rect(surface, (71, 85, 105), (rect.right - 2, rect.centery - 4, nxt.x - rect.right + 4, 8), border_radius=3)
        engine = pygame.Rect(wagons[-1].right + 18 + shift, 150, 150, 130)
        _draw_engine(surface, engine, self.tick)
        expected = hint[len(self.placed)] if hint and len(self.placed) < len(hint) else None
        for index, (rect, tile) in enumerate(zip(self._pool_rects(), self.pool)):
            if self.used[index]:
                continue
            focused = index == self.focus
            lit = tile == expected and self.scene.show_hint_arrow()
            round_box(surface, rect, (254, 249, 195) if focused else WHITE, GOLD if lit else (self.color if focused else (148, 163, 184)), 14, 5 if focused or lit else 2)
            text(surface, fonts, tile, fit_size(fonts, tile, rect.w - 14, 36, 16), rect.center, INK, None, "center")
        if self.ride:
            self.hero(surface, engine.centerx - 10, engine.y + 20, 0.75, 1, True)
        else:
            hx, hy, moving = self._hero_pose()
            self.hero(surface, hx, hy, 0.9, self.facing, moving)


def _draw_wagon(surface, fonts, rect, color, label, ghost=None):
    sprite = _train_sprite("train_wagon", (rect.w + 18, rect.h + 46))
    if sprite is not None:
        surface.blit(sprite, sprite.get_rect(midbottom=(rect.centerx, rect.bottom + 22)))
        slot = pygame.Rect(0, 0, rect.w - 28, 44)
        slot.midbottom = (rect.centerx, rect.bottom - 8)
        pygame.draw.rect(surface, (254, 249, 195), slot, border_radius=10)
        pygame.draw.rect(surface, WHITE, slot, 2, border_radius=10)
        if label:
            text(surface, fonts, label, fit_size(fonts, label, slot.w - 10, 32, 14), slot.center, INK, None, "center")
        elif ghost:
            text(surface, fonts, ghost, fit_size(fonts, ghost, slot.w - 10, 32, 14), slot.center, (148, 163, 184), None, "center")
        return
    body = rect.inflate(-4, -8)
    round_box(surface, body.move(0, 4), mix(color, INK, 0.45), None, 16, 0)
    round_box(surface, body, mix(color, WHITE, 0.18), WHITE, 16, 3)
    window = pygame.Rect(body.x + 12, body.y + 12, body.w - 24, 28)
    pygame.draw.rect(surface, (186, 230, 253), window, border_radius=8)
    pygame.draw.rect(surface, WHITE, window, 2, border_radius=8)
    if label:
        text(surface, fonts, label, fit_size(fonts, label, body.w - 16, 36, 16), (body.centerx, body.y + 72), WHITE, INK, "center")
    elif ghost:
        text(surface, fonts, ghost, fit_size(fonts, ghost, body.w - 16, 36, 16), (body.centerx, body.y + 72), (148, 163, 184), None, "center")
    for wheel in (body.x + 28, body.right - 28):
        pygame.draw.circle(surface, (15, 23, 42), (wheel, body.bottom + 12), 16)
        pygame.draw.circle(surface, (100, 116, 139), (wheel, body.bottom + 12), 16, 3)
        pygame.draw.circle(surface, (226, 232, 240), (wheel, body.bottom + 12), 5)


def _draw_engine(surface, engine, tick):
    sprite = _train_sprite("train_engine", (engine.w + 40, engine.h + 36))
    if sprite is not None:
        dest = sprite.get_rect(midbottom=(engine.centerx + 8, engine.bottom + 18))
        surface.blit(sprite, dest)
        for puff in range(3):
            age = (tick * 1.4 + puff * 0.35) % 1.0
            pygame.draw.circle(
                surface,
                (226, 232, 240),
                (dest.x + int(dest.w * 0.28) + int(math.sin(tick + puff) * 6), dest.y + 18 - int(age * 30)),
                max(4, int(9 * (1 - age * 0.5))),
            )
        return
    boiler = pygame.Rect(engine.x + 10, engine.y + 28, engine.w - 20, engine.h - 40)
    round_box(surface, boiler.move(0, 4), (127, 29, 29), None, 18, 0)
    round_box(surface, boiler, (220, 38, 38), WHITE, 18, 3)
    cab = pygame.Rect(engine.right - 58, engine.y + 8, 50, 70)
    round_box(surface, cab, (185, 28, 28), WHITE, 12, 3)
    pygame.draw.rect(surface, (186, 230, 253), cab.inflate(-14, -24).move(0, -6), border_radius=6)
    chimney = pygame.Rect(engine.x + 28, engine.y - 8, 22, 40)
    pygame.draw.rect(surface, (30, 41, 59), chimney, border_radius=4)
    pygame.draw.ellipse(surface, (71, 85, 105), (chimney.x - 4, chimney.y - 8, chimney.w + 8, 16))
    for puff in range(3):
        age = (tick * 1.4 + puff * 0.35) % 1.0
        pygame.draw.circle(surface, (226, 232, 240),
                           (chimney.centerx + int(math.sin(tick + puff) * 6), chimney.y - int(12 + age * 36)),
                           max(4, int(10 * (1 - age * 0.5))))
    nose = pygame.Rect(engine.x - 8, boiler.centery - 16, 28, 32)
    pygame.draw.ellipse(surface, (250, 204, 21), nose)
    pygame.draw.ellipse(surface, WHITE, nose, 2)
    for wheel in (engine.x + 36, engine.x + 78, engine.right - 34):
        pygame.draw.circle(surface, (15, 23, 42), (wheel, boiler.bottom + 10), 18)
        pygame.draw.circle(surface, (100, 116, 139), (wheel, boiler.bottom + 10), 18, 3)
        pygame.draw.circle(surface, GOLD, (wheel, boiler.bottom + 10), 6)


MECHANICS = {
    "carry": CarryMechanic,
    "bubbles": BubblesMechanic,
    "pick": PickMechanic,
    "trace": TraceMechanic,
    "platform": PlatformMechanic,
    "forge": ForgeMechanic,
    "rhythm": RhythmMechanic,
    "sequence": SequenceMechanic,
}
