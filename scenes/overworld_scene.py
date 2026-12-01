"""Mapa de cada mundo: dez fases numa trilha, abas dos mundos e meta de estrelas."""

from __future__ import annotations

import math

import pygame

from data import speech as S
from data.worlds import SLOTS, WORLD_COUNT, WORLDS, phase_id, phase_info
from graphics.art import Backdrop, draw_papaletras
from graphics.look import (
    GOLD,
    INK,
    WHITE,
    draw_hero,
    draw_map_node,
    draw_wifi,
    mix,
    round_box,
    text,
)

NODES = [
    (150, 560), (320, 488), (500, 560), (680, 488), (860, 560),
    (1080, 470), (980, 296), (780, 250), (580, 300), (380, 236),
]


def _spline(nodes, steps=12):
    points = []
    padded = [nodes[0]] + list(nodes) + [nodes[-1]]
    for index in range(1, len(padded) - 2):
        p0, p1, p2, p3 = padded[index - 1], padded[index], padded[index + 1], padded[index + 2]
        for step in range(steps):
            t = step / steps
            t2, t3 = t * t, t * t * t
            points.append(tuple(
                0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in range(2)
            ))
    points.append(nodes[-1])
    return points


PATH = _spline(NODES)


class MapScene:
    def __init__(self, app, world: int | None = None, notice: str = ""):
        self.app = app
        self.world = world or app.save.latest_world(app.profile)
        self.index = 0
        self.notice = notice
        self.notice_time = 5.0 if notice else 0.0
        self.backdrop = Backdrop(f"map_{self.world}", darken=10)
        self.hero = list(NODES[0])

    def on_enter(self):
        self.app.reload_profile()
        self._enter_world(self.world, speak=not self.notice)
        if self.notice:
            self.app.speak(self.notice, "leo")

    def _enter_world(self, world: int, speak: bool = True):
        self.world = world
        self.backdrop.set(f"map_{world}")
        self.app.audio.play_music(WORLDS[world]["music"])
        unlocked = [slot for slot in range(1, SLOTS + 1) if self._open(slot)]
        pending = [slot for slot in unlocked if not self._row(slot).get("completed")]
        self.index = ((pending[0] if pending else (unlocked[-1] if unlocked else 1)) - 1)
        self.hero = [NODES[self.index][0], NODES[self.index][1] - 20]
        if speak:
            self.app.speak(S.say(WORLDS[world]["name"] + ".", S.MAP_PICK))

    def _pid(self, slot: int) -> int:
        return phase_id(self.world, slot)

    def _row(self, slot: int) -> dict:
        return self.app.profile["phases"].get(self._pid(slot), {})

    def _open(self, slot: int) -> bool:
        return self.app.save.unlocked(self.app.profile, self._pid(slot))

    def _say_phase(self):
        self.app.speak(phase_info(self._pid(self.index + 1))["title"] + ".")

    def update(self, dt, inp):
        self.app.handle_global(inp)
        self.backdrop.update(dt)
        self.notice_time = max(0.0, self.notice_time - dt)
        if inp.back:
            self.app.goto("title")
            return
        if inp.tab or inp.hint or inp.listen:
            self._switch_world(inp.tab or (1 if inp.hint else -1))
            return
        if inp.left or inp.down:
            self.index = max(0, self.index - 1)
            self.app.audio.play_sfx("navigate")
            self._say_phase()
        elif inp.right or inp.up:
            self.index = min(SLOTS - 1, self.index + 1)
            self.app.audio.play_sfx("navigate")
            self._say_phase()
        elif inp.click:
            for world, rect in self._tabs():
                if rect.collidepoint(inp.mouse):
                    self._switch_world(world - self.world)
                    return
            for index, (x, y) in enumerate(NODES):
                if (inp.mouse[0] - x) ** 2 + (inp.mouse[1] - y) ** 2 < 50 ** 2:
                    if index != self.index:
                        self.index = index
                        self.app.audio.play_sfx("navigate")
                        self._say_phase()
                    else:
                        self._enter()
                    return
            if self._enter_rect().collidepoint(inp.mouse):
                self._enter()
        elif inp.confirm:
            self._enter()
        target = NODES[self.index]
        self.hero[0] += (target[0] - self.hero[0]) * min(1, dt * 6)
        self.hero[1] += (target[1] - 20 - self.hero[1]) * min(1, dt * 6)

    def _switch_world(self, step: int):
        world = self.world + step
        if step == 0 or not 1 <= world <= WORLD_COUNT:
            return
        if not self.app.save.world_unlocked(self.app.profile, world):
            self.app.audio.play_sfx("wrong")
            self.notice = self.app.ui_line("world_locked")
            self.notice_time = 3.0
            self.app.speak(self.notice, "leo")
            return
        self.app.audio.play_sfx("transition")
        self._enter_world(world)

    def _enter(self):
        slot = self.index + 1
        if self._open(slot):
            self.app.audio.play_sfx("select")
            self.app.goto("phase", phase_id=self._pid(slot))
        else:
            self.notice = self.app.ui_line("phase_locked")
            self.notice_time = 2.6
            self.app.audio.play_sfx("wrong")
            self.app.speak(self.notice, "leo")

    def _tabs(self):
        return [(world, pygame.Rect(470 + (world - 1) * 104, 14, 96, 50)) for world in range(1, WORLD_COUNT + 1)]

    def _enter_rect(self):
        return pygame.Rect(820, 640, 300, 60)

    def draw(self, surface):
        fonts = self.app.fonts
        self.backdrop.draw(surface)
        color = WORLDS[self.world]["color"]
        pygame.draw.lines(surface, (40, 24, 10), False, [(x, y + 8) for x, y in PATH], 24)
        pygame.draw.lines(surface, mix(color, INK, 0.35), False, PATH, 18)
        pygame.draw.lines(surface, mix(color, WHITE, 0.55), False, PATH, 6)
        cleared = self.app.save.world_cleared(self.app.profile, self.world)
        if not cleared:
            x, y = NODES[-1]
            draw_papaletras(surface, x - 150, y + 50, 165, self.app.tick)
        for index, (x, y) in enumerate(NODES):
            slot = index + 1
            row = self._row(slot)
            stars = int(row.get("stars", 0)) if row.get("completed") else 0
            info = phase_info(self._pid(slot))
            draw_map_node(surface, fonts, x, y, slot, info["label"], stars, index == self.index, self._open(slot), self.app.tick)
        moving = abs(self.hero[0] - NODES[self.index][0]) > 8
        draw_hero(surface, self.hero[0], self.hero[1] - 46, self.app.tick, scale=0.8, facing=1, moving=moving, world=self.world)
        self._top_bar(surface)
        self._bottom_bar(surface)
        if self.notice_time and self.notice:
            lines = fonts.wrap(self.notice, 22, 760)
            box = pygame.Rect(240, 96, 800, 24 + 30 * len(lines))
            round_box(surface, box, (15, 23, 42), GOLD, 16, 3)
            for number, line in enumerate(lines):
                text(surface, fonts, line, 22, (box.centerx, box.y + 12 + number * 30), WHITE, None, "midtop")

    def _top_bar(self, surface):
        fonts = self.app.fonts
        bar = pygame.Rect(16, 12, 440, 70)
        round_box(surface, bar, (15, 23, 42), WORLDS[self.world]["color"], 18, 3)
        text(surface, fonts, f"MUNDO {self.world}", 18, (34, 20), (254, 240, 138), None, "topleft")
        text(surface, fonts, WORLDS[self.world]["name"], 26, (34, 42), WHITE, None, "topleft")
        for world, rect in self._tabs():
            open_ = self.app.save.world_unlocked(self.app.profile, world)
            active = world == self.world
            fill = WORLDS[world]["color"] if open_ else (71, 85, 105)
            round_box(surface, rect, mix(fill, INK, 0.2 if active else 0.45), GOLD if active else WHITE, 14, 3 if active else 1)
            if open_:
                text(surface, fonts, str(world), 24, rect.center, WHITE, None, "center")
            else:
                body = pygame.Rect(0, 0, 22, 16)
                body.midtop = (rect.centerx, rect.centery - 2)
                pygame.draw.arc(surface, WHITE, pygame.Rect(body.x + 4, body.y - 12, 14, 22), 0, math.pi, 3)
                pygame.draw.rect(surface, WHITE, body, border_radius=3)
            if self.app.save.world_cleared(self.app.profile, world):
                pygame.draw.circle(surface, GOLD, (rect.right - 10, rect.y + 10), 7)
        stars = self.app.save.world_stars(self.app.profile, self.world)
        goal = self.app.save.star_goal(self.app.profile)
        box = pygame.Rect(1000, 12, 210, 70)
        round_box(surface, box, (15, 23, 42), GOLD, 18, 3)
        text(surface, fonts, f"★ {stars} / 30", 26, (box.centerx, box.y + 8), GOLD, None, "midtop")
        text(surface, fonts, f"Meta {goal}", 18, (box.centerx, box.y + 42), WHITE, None, "midtop")
        online = bool(getattr(self.app, "network", None) and self.app.network.online)
        draw_wifi(surface, 1248, 28, online)

    def _bottom_bar(self, surface):
        fonts = self.app.fonts
        info = phase_info(self._pid(self.index + 1))
        bar = pygame.Rect(16, 640, 790, 64)
        round_box(surface, bar, (15, 23, 42), WORLDS[self.world]["color"], 18, 3)
        text(surface, fonts, f"Fase {info['slot']} · {info['title']}", 24, (34, 650), WHITE, None, "topleft")
        guide = "LB/RB trocam de mundo   B volta" if self.app.input.device == "controle" else "Q/E trocam de mundo   Esc volta"
        text(surface, fonts, guide, 16, (34, 682), (147, 197, 253), None, "topleft")
        rect = self._enter_rect()
        open_ = self._open(self.index + 1)
        fill = (22, 163, 74) if open_ else (100, 116, 139)
        pulse = int(abs(math.sin(self.app.tick * 3)) * 4) if open_ else 0
        round_box(surface, rect.inflate(pulse, pulse), fill, GOLD if open_ else WHITE, 20, 3)
        text(surface, fonts, "JOGAR" if open_ else "TRANCADA", 28, rect.center, WHITE, INK, "center")
