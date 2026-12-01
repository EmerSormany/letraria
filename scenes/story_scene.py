"""História dialogada (prólogo, chegadas, fugas e final) e o portal entre mundos."""

from __future__ import annotations

import math

import pygame

from config import HEIGHT, WIDTH, is_constrained
from data.worlds import WORLDS
from graphics.art import Backdrop, draw_papaletras, veil
from graphics.look import GOLD, INK, WHITE, draw_button, draw_hero, mix, text

BOX = pygame.Rect(50, 470, 1180, 228)
CHARS_PER_SECOND = 40
SPEAKER_STYLE = {
    "narradora": ((13, 148, 136), "NARRADORA"),
    "leo": ((37, 99, 235), "LEO"),
    "papaletras": ((147, 51, 234), "DR. PAPALETRAS"),
    "jogador": ((217, 119, 6), "VOCÊ"),
}


def out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


class StoryScene:
    def __init__(self, app, panels: list[dict], on_done, world: int = 1, card: str | None = None):
        self.app = app
        self.panels = [panel for panel in panels if panel.get("text")]
        self.on_done = on_done
        self.world = world
        self.card = card
        self.card_time = 2.1 if card else 0.0
        self.index = -1
        self.visible = 0.0
        self.lines: list[str] = []
        self.total = 0
        self.entered = 0.0
        self.choice = 0
        self.chosen = None
        self.chosen_time = 0.0
        self.finished = False
        first = self.panels[0]["image"] if self.panels else "keyart"
        self.backdrop = Backdrop(first, darken=0)

    def on_enter(self):
        self.app.audio.play_music("story")
        if not self.panels:
            self._finish()
            return
        if not self.card_time:
            self._show(0)

    # ----- painel
    def _panel(self) -> dict:
        return self.panels[self.index]

    def _text_width(self, panel: dict) -> int:
        return BOX.w - (300 if panel.get("who") in ("leo", "papaletras") else 80)

    def _show(self, index: int) -> None:
        self.index = index
        panel = self._panel()
        self.backdrop.set(panel.get("image") or self.backdrop.name)
        self.size = 30
        self.lines = self.app.fonts.wrap(panel["text"], 30, self._text_width(panel))
        if len(self.lines) > 3:
            self.size = 26
            self.lines = self.app.fonts.wrap(panel["text"], 26, self._text_width(panel))
        self.total = sum(len(line) for line in self.lines)
        self.visible = 0.0
        self.entered = 0.0
        self.choice = 0
        self.chosen = None
        who = panel.get("who", "narradora")
        self.app.speak(panel["text"], who)

    def _complete(self) -> bool:
        return self.visible >= self.total

    def _next(self) -> None:
        self.app.audio.play_sfx("navigate")
        if self.index + 1 >= len(self.panels):
            self._finish()
        else:
            self._show(self.index + 1)

    def _finish(self) -> None:
        if self.finished:
            return
        self.finished = True
        self.app.audio.stop_voice()
        self.on_done()

    # ----- laço
    def update(self, dt, inp):
        self.app.handle_global(inp)
        self.backdrop.update(dt)
        if self.finished:
            return
        if self.card_time > 0:
            self.card_time -= dt
            if self.card_time <= 0 or ((inp.confirm or inp.click) and self.card_time < 1.6):
                self.card_time = 0
                self._show(0)
            return
        if inp.back:
            self._finish()
            return
        self.entered += dt
        self.visible = min(self.total, self.visible + CHARS_PER_SECOND * dt)
        panel = self._panel()
        choices = panel.get("choices") or []
        if self.chosen is not None:
            self.chosen_time += dt
            if self.chosen_time > 0.9:
                self._next()
            return
        if choices and self._complete():
            if inp.left or inp.up:
                self.choice = (self.choice - 1) % len(choices)
                self.app.audio.play_sfx("navigate")
            elif inp.right or inp.down:
                self.choice = (self.choice + 1) % len(choices)
                self.app.audio.play_sfx("navigate")
            if inp.click:
                for index, rect in enumerate(self._choice_rects(len(choices))):
                    if rect.collidepoint(inp.mouse):
                        self.choice = index
                        self._choose()
                        return
            if inp.confirm:
                self._choose()
            return
        if inp.confirm or inp.click:
            if not self._complete():
                self.visible = self.total
            else:
                self._next()

    def _choose(self) -> None:
        self.chosen = self.choice
        self.chosen_time = 0.0
        self.app.audio.play_sfx("select")

    def _choice_rects(self, count: int) -> list[pygame.Rect]:
        width = 440
        gap = 40
        x = BOX.centerx - (count * width + (count - 1) * gap) // 2
        return [pygame.Rect(x + index * (width + gap), BOX.y + 116, width, 70) for index in range(count)]

    # ----- desenho
    def draw(self, surface):
        self.backdrop.draw(surface)
        surface.blit(_bottom_fade(), (0, HEIGHT - 300))
        if self.card_time > 0:
            _world_card(surface, self.app.fonts, self.card, 2.1 - self.card_time, self.world)
            return
        if self.index < 0 or self.finished:
            return
        panel = self._panel()
        who = panel.get("who", "narradora")
        rise = int((1 - out_back(min(1.0, self.entered / 0.35))) * 40)
        box = BOX.move(0, rise)
        if who == "papaletras":
            draw_papaletras(surface, 190, box.y + 70, 330, self.app.tick)
        pygame.draw.rect(surface, (8, 12, 24), box.move(0, 6), border_radius=26)
        pygame.draw.rect(surface, (15, 23, 42), box, border_radius=26)
        color, label = SPEAKER_STYLE.get(who, SPEAKER_STYLE["narradora"])
        pygame.draw.rect(surface, color, box, 4, border_radius=26)
        left = box.x + 40
        if who == "leo":
            draw_hero(surface, box.x + 130, box.y + 130, self.app.tick, scale=1.7, facing=1,
                      moving=False, support=True, world=self.world)
            left = box.x + 260
        elif who == "papaletras":
            left = box.x + 260
        label_width = self.app.fonts.get(22).size(label)[0]
        pill = pygame.Rect(left - 8, box.y - 22, max(170, label_width + 44), 44)
        pygame.draw.rect(surface, color, pill, border_radius=22)
        pygame.draw.rect(surface, WHITE, pill, 3, border_radius=22)
        text(surface, self.app.fonts, label, 22, (pill.x + 20, pill.centery), WHITE, None, "midleft")
        if self.app.audio.speaking and who != "jogador":
            for bar in range(4):
                height = 8 + abs(math.sin(self.app.tick * 9 + bar * 1.3)) * 18
                pygame.draw.rect(surface, WHITE, (pill.right + 14 + bar * 10, pill.centery - height / 2, 6, height), border_radius=3)
        shown = int(self.visible)
        y = box.y + 34
        for line in self.lines:
            if shown <= 0:
                break
            part = line[:shown]
            shown -= len(line)
            text(surface, self.app.fonts, part, self.size, (left, y), WHITE, None, "topleft")
            y += self.size + 8
        choices = panel.get("choices") or []
        if choices and self._complete():
            for index, (rect, option) in enumerate(zip(self._choice_rects(len(choices)), choices)):
                focused = index == (self.chosen if self.chosen is not None else self.choice)
                fill = (22, 163, 74) if focused else (37, 99, 235)
                draw_button(surface, self.app.fonts, rect, option, fill, WHITE, focused)
        elif self._complete():
            pulse = int(abs(math.sin(self.app.tick * 4)) * 6)
            tip = (box.right - 46, box.bottom - 34 + pulse)
            pygame.draw.polygon(surface, GOLD, [(tip[0] - 14, tip[1] - 10), (tip[0] + 14, tip[1] - 10), (tip[0], tip[1] + 8)])
        for index in range(len(self.panels)):
            dot = (WIDTH - 40 - (len(self.panels) - 1 - index) * 22, 34)
            pygame.draw.circle(surface, GOLD if index == self.index else (148, 163, 184), dot, 7 if index == self.index else 5)
        if not choices:
            text(surface, self.app.fonts, "OK continua   VOLTAR pula a história", 18, (left, box.bottom - 32), (148, 163, 184), None, "topleft")


_FADE = {}


def _bottom_fade() -> pygame.Surface:
    sheet = _FADE.get("bottom")
    if sheet is None:
        sheet = pygame.Surface((WIDTH, 300), pygame.SRCALPHA)
        for y in range(300):
            alpha = int(210 * (y / 299) ** 1.4)
            pygame.draw.line(sheet, (8, 12, 24, alpha), (0, y), (WIDTH, y))
        _FADE["bottom"] = sheet
    return sheet


def _world_card(surface, fonts, label, age, world):
    color = WORLDS.get(world, WORLDS[1])["color"]
    slide = out_cubic(age / 0.5)
    band = pygame.Rect(0, 280, WIDTH, 160)
    band.x = int(-WIDTH + slide * WIDTH)
    pygame.draw.rect(surface, mix(color, INK, 0.55), band)
    pygame.draw.rect(surface, color, band.inflate(0, -16), 0)
    pygame.draw.line(surface, WHITE, (band.x, band.y + 8), (band.right, band.y + 8), 3)
    pygame.draw.line(surface, WHITE, (band.x, band.bottom - 9), (band.right, band.bottom - 9), 3)
    if slide > 0.6:
        text(surface, fonts, label or "", 52, (WIDTH // 2, band.centery), WHITE, INK, "center")


class PortalCutscene:
    """Cena curta: o Leo pula no portal atrás do Papaletras e chega ao próximo mundo."""

    LENGTH = 5.2

    def __init__(self, app, origin: int, target: int, on_done):
        self.app = app
        self.origin = origin
        self.target = target
        self.on_done = on_done
        self.time = 0.0
        self.done = False
        self.backdrop = Backdrop(f"bg_{origin}_10", darken=40)
        self.spoken = False
        self.light = is_constrained()

    def on_enter(self):
        self.app.audio.play_music("story")
        self.app.audio.play_sfx("transition")

    def update(self, dt, inp):
        self.app.handle_global(inp)
        self.time += dt
        self.backdrop.update(dt)
        if self.time > 2.6 and self.backdrop.name != f"map_{self.target}":
            self.backdrop.set(f"map_{self.target}", instant=True)
            self.backdrop.darken = 30
            self.app.audio.play_sfx("unlock")
        if self.time > 3.0 and not self.spoken:
            self.spoken = True
            self.app.speak(WORLDS[self.target]["name"] + ".", "narradora")
        if (inp.confirm or inp.click or inp.back) and self.time > 1.0:
            self.time = self.LENGTH
        if self.time >= self.LENGTH and not self.done:
            self.done = True
            self.on_done()

    def draw(self, surface):
        self.backdrop.draw(surface)
        t = self.time
        target_color = WORLDS[self.target]["color"]
        center = (WIDTH // 2, HEIGHT // 2 - 20)
        if t < 2.6:
            grow = out_cubic(t / 1.2)
            radius = int(40 + grow * 230)
            rings = 5 if self.light else 9
            for ring in range(rings, 0, -1):
                r = int(radius * ring / rings)
                spin = t * (2.5 + ring * 0.4)
                tone = mix(target_color, WHITE, ring / rings * 0.5) if ring % 2 else mix(target_color, INK, 0.3)
                pygame.draw.circle(surface, tone, center, r)
                for spoke in range(6):
                    angle = spin + spoke * math.pi / 3
                    px = center[0] + math.cos(angle) * r * 0.9
                    py = center[1] + math.sin(angle) * r * 0.9
                    pygame.draw.circle(surface, WHITE, (int(px), int(py)), max(2, r // 22))
            if t < 1.4:
                draw_papaletras(surface, int(center[0] + 260 - t * 180), int(center[1] + 170 - t * 120), int(260 * (1 - t / 1.6)), t)
            fly = out_cubic(max(0.0, (t - 0.9) / 1.5))
            hx = 200 + (center[0] - 200) * fly
            hy = 560 + (center[1] - 560) * fly
            scale = 1.6 * (1 - fly * 0.85)
            if scale > 0.3:
                draw_hero(surface, hx, hy, self.app.tick, scale=scale, facing=1, moving=True, world=self.origin)
            if t > 2.2:
                flash = int(255 * min(1.0, (t - 2.2) / 0.4))
                surface.blit(veil((255, 255, 255, flash)), (0, 0))
            return
        if t < 3.0:
            flash = int(255 * (1 - (t - 2.6) / 0.4))
            surface.blit(veil((255, 255, 255, max(0, flash))), (0, 0))
        land = out_back((t - 2.8) / 0.7)
        draw_hero(surface, WIDTH // 2, int(-80 + land * 640), self.app.tick, scale=1.6, facing=1, moving=False, world=self.target)
        if t > 3.0:
            _world_card(surface, self.app.fonts, f"MUNDO {self.target} · {WORLDS[self.target]['name']}", t - 3.0, self.target)
