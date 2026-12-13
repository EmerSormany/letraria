"""História dialogada: prólogo, chegadas, fugas e final.

Um toque completa o texto; outro toque passa para a próxima fala.
Não há avanço automático. VOLTAR pula a história.
"""

from __future__ import annotations

import math

import pygame

from config import HEIGHT, WIDTH, is_constrained
from data.worlds import WORLDS
from graphics.art import Backdrop, draw_papaletras, veil
from graphics.look import GOLD, INK, WHITE, draw_hero, mix, text

BOX = pygame.Rect(50, 486, 1180, 214)
BORDER = 4
PORTRAIT_W = 220
CHARS_PER_SECOND = 40
SPEAKER_STYLE = {
    "narradora": ((13, 148, 136), "NARRADORA"),
    "leo": ((37, 99, 235), "LEO"),
    "papaletras": ((147, 51, 234), "DR. PAPALETRAS"),
}
PORTRAIT = {"leo", "papaletras"}


def out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def reading_time(content: str) -> float:
    """Tempo de leitura quando não há voz (narração desligada ou sem áudio)."""
    return 1.6 + len(content) / 16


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
        self.size = 30
        self.entered = 0.0
        self.portrait_age = 0.0
        self.box_age = 0.0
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

    def _who(self, index: int | None = None) -> str:
        index = self.index if index is None else index
        return self.panels[index].get("who", "narradora")

    def _text_left(self, who: str) -> int:
        # Mesma faixa de retrato do Leo; Papaletras só ganha um pouco mais pela arma.
        if who == "papaletras":
            return BOX.x + PORTRAIT_W + 36
        if who == "leo":
            return BOX.x + PORTRAIT_W + 24
        return BOX.x + 48

    def _show(self, index: int) -> None:
        previous = self._who() if self.index >= 0 else None
        self.index = index
        panel = self._panel()
        who = self._who()
        self.backdrop.set(panel.get("image") or self.backdrop.name)
        width = BOX.right - 48 - self._text_left(who)
        self.size = 30
        self.lines = self.app.fonts.wrap(panel["text"], 30, width)
        if len(self.lines) > 3:
            self.size = 26
            self.lines = self.app.fonts.wrap(panel["text"], 26, width)
        self.total = sum(len(line) for line in self.lines)
        self.visible = 0.0
        self.entered = 0.0
        if who != previous:
            self.portrait_age = 0.0
        if previous is None:
            self.box_age = 0.0
        self.app.speak(panel["text"], who)

    def _complete(self) -> bool:
        return self.visible >= self.total

    def _next(self) -> None:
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
        self.portrait_age += dt
        self.box_age += dt
        self.visible = min(self.total, self.visible + CHARS_PER_SECOND * dt)
        if inp.confirm or inp.click:
            if not self._complete():
                self.visible = self.total
            else:
                self._next()

    # ----- desenho
    def draw(self, surface):
        self.backdrop.draw(surface)
        surface.blit(_bottom_fade(), (0, HEIGHT - 300))
        if self.card_time > 0:
            _world_card(surface, self.app.fonts, self.card, 2.1 - self.card_time, self.world)
            return
        if self.index < 0 or self.finished:
            return
        who = self._who()
        color, label = SPEAKER_STYLE.get(who, SPEAKER_STYLE["narradora"])
        rise = int((1 - out_back(self.box_age / 0.4)) * 60)
        box = BOX.move(0, rise)
        pygame.draw.rect(surface, (8, 12, 24), box.move(0, 6), border_radius=26)
        pygame.draw.rect(surface, (15, 23, 42), box, border_radius=26)
        pygame.draw.rect(surface, color, box, BORDER, border_radius=26)
        if who in PORTRAIT:
            self._portrait(surface, box, who)
            # Só a borda de baixo volta por cima do corpo; a cabeça fica na frente.
            pygame.draw.line(surface, color, (box.x + 20, box.bottom - 2), (box.right - 20, box.bottom - 2), BORDER)
        left = self._text_left(who)
        label_width = self.app.fonts.get(22).size(label)[0]
        pill = pygame.Rect(left - 8, box.y - 22, max(150, label_width + 44), 44)
        pygame.draw.rect(surface, color, pill, border_radius=22)
        pygame.draw.rect(surface, WHITE, pill, 3, border_radius=22)
        text(surface, self.app.fonts, label, 22, (pill.x + 20, pill.centery), WHITE, None, "midleft")
        if self.app.audio.speaking:
            for bar in range(4):
                height = 8 + abs(math.sin(self.app.tick * 9 + bar * 1.3)) * 18
                pygame.draw.rect(surface, WHITE, (pill.right + 14 + bar * 10, pill.centery - height / 2, 6, height), border_radius=3)
        shown = int(self.visible)
        line_gap = self.size + 10
        y = box.y + 40 + max(0, (3 - len(self.lines)) * line_gap // 2) - 10
        for line in self.lines:
            if shown <= 0:
                break
            part = line[:shown]
            shown -= len(line)
            text(surface, self.app.fonts, part, self.size, (left, y), WHITE, None, "topleft")
            y += line_gap
        for index in range(len(self.panels)):
            dot = (WIDTH - 40 - (len(self.panels) - 1 - index) * 22, 34)
            pygame.draw.circle(surface, GOLD if index == self.index else (148, 163, 184), dot, 7 if index == self.index else 5)

    def _portrait(self, surface, box: pygame.Rect, who: str) -> None:
        """Personagem dentro da caixa: a cabeça passa à frente da borda de cima e o corpo some atrás da de baixo."""
        emerge = int((1 - out_back(min(1.0, self.portrait_age / 0.55))) * 90)
        float_y = math.sin(self.app.tick * 2.2) * 7
        # Clip só corta a base; o topo fica livre para a cabeça atravessar a borda.
        # Papaletras usa o mesmo centro do Leo (um pouco maior) — arma cabe à esquerda do clip.
        width = PORTRAIT_W + (40 if who == "papaletras" else 0)
        left = max(0, box.x - 50) if who == "papaletras" else box.x + BORDER
        clip = pygame.Rect(left, 0, width + (60 if who == "papaletras" else -BORDER), box.bottom - BORDER)
        previous = surface.get_clip()
        surface.set_clip(clip.clip(previous) if previous else clip)
        glow = pygame.Rect(0, 0, PORTRAIT_W - 40, 120)
        glow.midbottom = (box.x + PORTRAIT_W // 2, box.bottom - 8)
        pygame.draw.ellipse(surface, mix(SPEAKER_STYLE[who][0], (15, 23, 42), 0.5), glow)
        center_x = box.x + PORTRAIT_W // 2
        if who == "leo":
            draw_hero(surface, center_x, box.y + 78 + emerge + float_y, self.app.tick, scale=1.7, facing=1,
                      moving=False, support=True, world=self.world, shadow=False)
        else:
            # +20% vs 200, 30px mais alto, centralizado na faixa do retrato.
            draw_papaletras(
                surface, center_x, box.bottom - 22 + emerge * 0.55 + float_y, 240, self.app.tick,
                fonts=self.app.fonts, shadow=False, walk=None, mood="idle",
            )
        surface.set_clip(previous)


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
    """Fuga do Papaletras + chegada ao próximo mundo. Cada origem tem uma transição própria."""

    LENGTH = 5.4

    def __init__(self, app, origin: int, target: int, on_done):
        self.app = app
        self.origin = origin
        self.target = target
        self.on_done = on_done
        self.time = 0.0
        self.done = False
        self.spoken = False
        self.light = is_constrained()
        self.backdrop = Backdrop(f"bg_{origin}_10", darken=40)

    def on_enter(self):
        self.app.audio.play_music("story")
        self.app.audio.play_sfx("transition")

    def update(self, dt, inp):
        self.app.handle_global(inp)
        self.time += dt
        self.backdrop.update(dt)
        if self.time > 2.7 and self.backdrop.name != f"map_{self.target}":
            self.backdrop.set(f"map_{self.target}", instant=True)
            self.backdrop.darken = 30
            self.app.audio.play_sfx("unlock")
        if self.time > 3.1 and not self.spoken:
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
        if t < 2.7:
            {
                1: self._dive,
                2: self._bubble,
                3: self._sled,
                4: self._rocket,
            }.get(self.origin, self._dive)(surface, t)
            return
        if t < 3.1:
            flash = int(255 * (1 - (t - 2.7) / 0.4))
            surface.blit(veil((255, 255, 255, max(0, flash))), (0, 0))
        land = out_back((t - 2.9) / 0.7)
        draw_hero(surface, WIDTH // 2, int(-80 + land * 640), self.app.tick, scale=1.6, facing=1,
                  moving=False, world=self.target)
        if t > 3.1:
            _world_card(surface, self.app.fonts, f"MUNDO {self.target} · {WORLDS[self.target]['name']}",
                        t - 3.1, self.target)

    def _flee_papa(self, surface, x, y, height, walk=None, flip=False):
        draw_papaletras(
            surface, x, y, height, self.app.tick, flip=flip, walk=walk, shadow=True,
            fonts=self.app.fonts,
        )

    def _dive(self, surface, t):
        """Floresta → Mar: água sobe e o Papaletras mergulha; o Leo pula atrás."""
        water = out_cubic(min(1.0, t / 1.8))
        level = int(HEIGHT - water * (HEIGHT * 0.72))
        for band in range(4 if self.light else 8):
            y = level + band * 18
            wave = int(math.sin(self.app.tick * 4 + band) * 10)
            pygame.draw.ellipse(surface, mix((14, 116, 144), WHITE, band * 0.05),
                                pygame.Rect(-40 + wave, y, WIDTH + 80, HEIGHT - y + 40))
        for i in range(0 if self.light else 10):
            bx = (i * 137 + t * 40) % WIDTH
            by = level + 40 + (i * 53) % max(1, HEIGHT - level - 40)
            pygame.draw.circle(surface, (186, 230, 253), (int(bx), int(by)), 3 + i % 4, 2)
        flee = out_cubic(min(1.0, t / 1.5))
        self._flee_papa(surface, 980 - flee * 420, level + 40 + flee * 180, int(240 * (1 - flee * 0.55)),
                        walk=(t * 2.2) % 1.0)
        dive = out_cubic(max(0.0, (t - 0.8) / 1.5))
        if dive < 1.0:
            draw_hero(surface, 220 + dive * 380, 520 - dive * 80 + dive * dive * 220, self.app.tick,
                      scale=1.5 * (1 - dive * 0.5), facing=1, moving=True, world=1)
        if t > 2.2:
            surface.blit(veil((14, 116, 144, int(255 * min(1.0, (t - 2.2) / 0.5)))), (0, 0))

    def _bubble(self, surface, t):
        """Mar → Neve: bolha sobe e congela no ar."""
        rise = out_cubic(min(1.0, t / 2.0))
        cy = int(560 - rise * 420)
        radius = int(70 + rise * 90)
        color = mix((56, 189, 248), (186, 230, 253), rise)
        pygame.draw.circle(surface, mix(color, WHITE, 0.35), (WIDTH // 2, cy), radius)
        pygame.draw.circle(surface, WHITE, (WIDTH // 2, cy), radius, 4)
        pygame.draw.arc(surface, WHITE, pygame.Rect(WIDTH // 2 - radius // 2, cy - radius // 2, radius, radius),
                        0.8, 2.2, 3)
        frost = out_cubic(max(0.0, (t - 1.2) / 1.2))
        if frost > 0:
            for flake in range(6 if self.light else 16):
                angle = flake * 0.7 + t
                fx = WIDTH // 2 + math.cos(angle) * (40 + flake * 12) * frost
                fy = cy + math.sin(angle * 1.3) * (30 + flake * 8) * frost
                pygame.draw.circle(surface, (248, 250, 252), (int(fx), int(fy)), 2 + flake % 3)
            surface.blit(veil((224, 242, 254, int(120 * frost))), (0, 0))
        self._flee_papa(surface, WIDTH // 2 + 10, cy + radius - 10, int(200 * (1 - rise * 0.3)),
                        walk=None if rise > 0.7 else (t * 1.6) % 1.0)
        chase = out_cubic(max(0.0, (t - 0.7) / 1.6))
        if chase < 1.0:
            draw_hero(surface, 180 + chase * 420, 600 - chase * 280, self.app.tick,
                      scale=1.4 * (1 - chase * 0.4), facing=1, moving=True, world=2)
        if t > 2.2:
            surface.blit(veil((255, 255, 255, int(255 * min(1.0, (t - 2.2) / 0.5)))), (0, 0))

    def _sled(self, surface, t):
        """Neve → Deserto: trenó desce a montanha; a neve vira areia."""
        slide = out_cubic(min(1.0, t / 2.1))
        melt = out_cubic(max(0.0, (t - 1.0) / 1.4))
        snow = mix((226, 232, 240), (251, 191, 36), melt)
        pygame.draw.polygon(surface, snow, [(0, 520), (WIDTH, 360 + melt * 80), (WIDTH, HEIGHT), (0, HEIGHT)])
        for dune in range(3):
            x = dune * 420 - melt * 80
            pygame.draw.ellipse(surface, mix((251, 191, 36), INK, 0.15),
                                pygame.Rect(x, 560 - dune * 20, 520, 180))
        if not self.light:
            for grit in range(18):
                gx = (grit * 97 + t * (80 + melt * 120)) % WIDTH
                gy = 200 + (grit * 41) % 360
                pygame.draw.circle(surface, mix((253, 224, 71), WHITE, 0.2), (int(gx), int(gy)), 2)
        sx = -80 + slide * (WIDTH + 200)
        sy = 180 + slide * 280
        self._flee_papa(surface, sx, sy + 40, 210, walk=(t * 2.8) % 1.0, flip=False)
        pygame.draw.polygon(surface, (120, 53, 15), [(sx - 70, sy + 30), (sx + 80, sy + 20), (sx + 70, sy + 55), (sx - 80, sy + 60)])
        chase = out_cubic(max(0.0, (t - 0.5) / 1.7))
        if chase < 1.0:
            draw_hero(surface, -40 + chase * (WIDTH + 100), 240 + chase * 260, self.app.tick,
                      scale=1.35, facing=1, moving=True, world=3)
        if t > 2.2:
            surface.blit(veil((251, 191, 36, int(220 * min(1.0, (t - 2.2) / 0.5)))), (0, 0))

    def _rocket(self, surface, t):
        """Deserto → Espaço: foguete sobe e o céu vira hiperespaço."""
        lift = out_cubic(min(1.0, t / 2.0))
        sky = mix((14, 165, 233), (15, 23, 42), lift)
        surface.blit(veil((*sky, int(80 + lift * 140))), (0, 0))
        for star in range(8 if self.light else 28):
            sx = (star * 97) % WIDTH
            sy = (star * 53 + t * (40 + lift * 180)) % HEIGHT
            pygame.draw.circle(surface, WHITE, (int(sx), int(sy)), 1 + star % 3)
        rx, ry = WIDTH // 2, int(560 - lift * 520)
        body = pygame.Rect(0, 0, 54, 120)
        body.midbottom = (rx, ry)
        pygame.draw.ellipse(surface, (226, 232, 240), body)
        pygame.draw.polygon(surface, (248, 113, 113), [(rx, ry - 140), (rx - 22, ry - 100), (rx + 22, ry - 100)])
        flame = 20 + int(abs(math.sin(t * 18)) * 30)
        pygame.draw.polygon(surface, (251, 146, 60), [(rx - 16, ry), (rx + 16, ry), (rx, ry + flame)])
        self._flee_papa(surface, rx + 8, ry - 20, int(160 * (1 - lift * 0.25)), walk=None)
        streak = out_cubic(max(0.0, (t - 0.9) / 1.3))
        if streak > 0:
            for line in range(6 if self.light else 14):
                y = 80 + line * 40
                length = int(120 + streak * 500)
                pygame.draw.line(surface, mix(WHITE, (168, 85, 247), 0.4), (WIDTH - length, y), (WIDTH, y), 3)
        chase = out_cubic(max(0.0, (t - 0.6) / 1.6))
        if chase < 1.0:
            draw_hero(surface, WIDTH // 2 - 40, 600 - chase * 500, self.app.tick,
                      scale=1.4 * (1 - chase * 0.55), facing=1, moving=True, world=4)
        if t > 2.2:
            surface.blit(veil((15, 23, 42, int(255 * min(1.0, (t - 2.2) / 0.5)))), (0, 0))
