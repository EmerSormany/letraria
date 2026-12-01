"""Abertura: um livro se abre, as letras voam e o nome LETRARIA nasce letra a letra.

Na primeira execução com narração, prepara as vozes do jogo. As falas da
história vêm primeiro; o resto continua em segundo plano.
"""

from __future__ import annotations

import math
import os
import threading

import pygame

from config import GAME_SUBTITLE, HEIGHT, WIDTH, is_constrained
from core.voice import (
    catalog_lines,
    missing_lines,
    preload_catalog,
    priority_lines,
    voice_root,
)
from graphics.art import fallback
from graphics.look import GOLD, INK, WHITE, mix, text
from scenes.story_scene import out_back, out_cubic

MIN_TIME = 2.6
MAX_WAIT = 45.0
SKIP_AFTER = 3.0
NAME = "LETRARIA"
FLYING = "AEIOUBLMPRSTV"


def voice_needed() -> bool:
    if os.environ.get("SDL_AUDIODRIVER") == "dummy" or os.environ.get("LETRARIA_OFFLINE") == "1":
        return False
    return bool(missing_lines(voice_root()))


class BootScene:
    def __init__(self, app):
        self.app = app
        self.time = 0.0
        self.skip = False
        self.first_run = False
        self.done = 0
        self.total = 1
        self.priority_ready = True
        self._stop = threading.Event()

    def on_enter(self):
        self.app.audio.play_music("title")
        if not self.app.settings.get("narration", True) or not voice_needed():
            return
        root = voice_root()
        self.first_run = True
        self.priority_ready = not missing_lines(root, priority_lines())
        everything = catalog_lines()
        self.total = len(everything)
        self.done = self.total - len(missing_lines(root, everything))
        threading.Thread(target=self._work, name="letraria-vozes", daemon=True).start()

    def _work(self):
        root = voice_root()
        start = self.done

        def tick(done, _total):
            self.done = start + done

        preload_catalog(root, self._stop, tick, lines=priority_lines())
        self.priority_ready = True
        start = self.done
        preload_catalog(root, self._stop, tick)

    def update(self, dt, inp):
        self.app.handle_global(inp)
        self.time += dt
        if self.first_run and self.time > SKIP_AFTER and (inp.confirm or inp.click or inp.back):
            self.skip = True
        ready = self.priority_ready or self.skip or self.time > MAX_WAIT
        if self.time > MIN_TIME and ready:
            self.app.goto("title")

    def draw(self, surface):
        fallback(surface, (14, 20, 48), (52, 28, 92))
        t = self.time
        fonts = self.app.fonts
        cx, cy = WIDTH // 2, 300
        pop = out_back(min(1.0, t / 0.6))
        opening = out_cubic((t - 0.6) / 0.7) if t > 0.6 else 0.0
        if opening > 0:
            rays = 5 if is_constrained() else 9
            for ray in range(rays):
                angle = -math.pi + (ray + 0.5) * math.pi / rays
                length = 120 + 160 * opening
                end = (cx + math.cos(angle) * length, cy - 20 + math.sin(angle) * length)
                pygame.draw.line(surface, mix(GOLD, WHITE, 0.4), (cx, cy - 20), end, 4)
            pygame.draw.circle(surface, (254, 240, 138), (cx, cy - 20), int(40 + 30 * opening))
            for index, letter in enumerate(FLYING):
                phase = (t * 0.35 + index / len(FLYING)) % 1.0
                angle = -math.pi + (index + 0.5) * math.pi / len(FLYING)
                dist = 60 + phase * 260 * opening
                lx = cx + math.cos(angle) * dist
                ly = cy - 30 + math.sin(angle) * dist * 0.8
                text(surface, fonts, letter, int(22 + phase * 20), (lx, ly), mix(WHITE, GOLD, phase), None, "center")
        _book(surface, cx, cy, 120 * pop, opening)
        start = 0.9
        for index, letter in enumerate(NAME):
            appear = t - start - index * 0.07
            if appear <= 0:
                continue
            lift = (1 - out_back(min(1.0, appear / 0.4))) * 30
            x = cx - (len(NAME) - 1) * 38 + index * 76
            text(surface, fonts, letter, 84, (x, 470 + lift), WHITE, INK, "center")
        if t > 1.6:
            text(surface, fonts, GAME_SUBTITLE.upper(), 30, (cx, 540), (254, 240, 138), None, "center")
        if self.first_run:
            bar = pygame.Rect(340, 612, 600, 22)
            pygame.draw.rect(surface, (30, 41, 59), bar, border_radius=11)
            ratio = min(1.0, self.done / max(1, self.total))
            pygame.draw.rect(surface, (16, 185, 129), (bar.x, bar.y, max(16, int(bar.w * ratio)), bar.h), border_radius=11)
            pygame.draw.rect(surface, (254, 243, 199), bar, 2, border_radius=11)
            text(surface, fonts, f"Preparando as vozes do jogo... {self.done} de {self.total}", 20, (cx, 588), WHITE, None, "center")
            note = "Isso acontece só na primeira vez."
            if self.time > SKIP_AFTER:
                note += "  OK continua (o resto segue sozinho)."
            text(surface, fonts, note, 16, (cx, 652), (203, 213, 225), None, "center")
        else:
            text(surface, fonts, "Um jogo para ouvir, traçar e juntar letras", 18, (cx, HEIGHT - 40), (203, 213, 225), None, "center")


def _book(surface, cx, cy, size, opening):
    if size < 4:
        return
    cover = (180, 83, 9)
    page = (254, 249, 235)
    spine = (cx, cy + size * 0.5)
    lift = opening * size * 0.55
    left = [(spine[0], spine[1]), (cx - size * 1.2, cy + size * 0.35 - lift * 0.3), (cx - size * 1.2, cy - size * 0.55 - lift * 0.3), (cx, cy - size * 0.4)]
    right = [(spine[0], spine[1]), (cx + size * 1.2, cy + size * 0.35 - lift * 0.3), (cx + size * 1.2, cy - size * 0.55 - lift * 0.3), (cx, cy - size * 0.4)]
    if opening <= 0.05:
        closed = pygame.Rect(0, 0, int(size * 1.4), int(size * 1.0))
        closed.center = (cx, cy)
        pygame.draw.rect(surface, cover, closed, border_radius=10)
        pygame.draw.rect(surface, GOLD, closed, 4, border_radius=10)
        text_rect = closed.inflate(-30, -50)
        pygame.draw.rect(surface, (254, 240, 138), text_rect, 3, border_radius=6)
        return
    shadow = [(x, y + 10) for x, y in left + right[::-1]]
    pygame.draw.polygon(surface, (8, 12, 24), shadow)
    pygame.draw.polygon(surface, cover, [(x - 8 if x < cx else x, y + 8) for x, y in left])
    pygame.draw.polygon(surface, cover, [(x + 8 if x > cx else x, y + 8) for x, y in right])
    pygame.draw.polygon(surface, page, left)
    pygame.draw.polygon(surface, page, right)
    for line in range(4):
        y = cy - size * 0.3 + line * size * 0.18 - lift * 0.15
        pygame.draw.line(surface, (203, 213, 225), (cx - size * 1.0, y), (cx - size * 0.15, y + size * 0.06), 3)
        pygame.draw.line(surface, (203, 213, 225), (cx + size * 0.15, y + size * 0.06), (cx + size * 1.0, y), 3)
    pygame.draw.line(surface, (148, 163, 184), (cx, cy - size * 0.4), spine, 3)
