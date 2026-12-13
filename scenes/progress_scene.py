"""Resumo do progresso por mundo e exportação para a pesquisa."""

from __future__ import annotations

import pygame

from data.worlds import DIFFICULTY_LABEL, WORLD_COUNT, WORLDS
from graphics.art import Backdrop
from graphics.look import GOLD, WHITE, draw_button, round_box, text

EXPORT_BUTTON = pygame.Rect(890, 620, 300, 56)


class ProgressScene:
    def __init__(self, app):
        self.app = app
        self.notice = ""
        self.backdrop = Backdrop("story_mundos", darken=150)

    def on_enter(self):
        self.app.audio.play_music("title")
        self.app.reload_profile()

    def update(self, dt, inp):
        self.app.handle_global(inp)
        self.backdrop.update(dt)
        if inp.back:
            self.app.goto("title")
        elif inp.confirm or (inp.click and EXPORT_BUTTON.collidepoint(inp.mouse)):
            paths = self.app.save.export_summary(self.app.profile["id"])
            self.notice = f"Resumo salvo em {paths['json'].parent}"
            self.app.audio.play_sfx("reward")

    def draw(self, surface):
        self.backdrop.draw(surface)
        fonts = self.app.fonts
        profile = self.app.profile
        card = pygame.Rect(70, 30, 1140, 660)
        round_box(surface, card, (15, 23, 42), GOLD, 24, 4)
        text(surface, fonts, "Progresso da aventura", 40, (96, 48), WHITE, None, "topleft")
        goal = self.app.save.star_goal(profile)
        text(surface, fonts, f"Dificuldade: {DIFFICULTY_LABEL[self.app.difficulty]} · meta de {goal} estrelas por mundo", 22, (96, 100), (254, 240, 138), None, "topleft")
        y = 150
        for world in range(1, WORLD_COUNT + 1):
            meta = WORLDS[world]
            stars = self.app.save.world_stars(profile, world)
            open_ = self.app.save.world_unlocked(profile, world)
            cleared = self.app.save.world_cleared(profile, world)
            row = pygame.Rect(96, y, 1088, 70)
            round_box(surface, row, (30, 41, 59), meta["color"] if open_ else (71, 85, 105), 16, 3)
            text(surface, fonts, f"{world}. {meta['name']}", 26, (row.x + 20, row.y + 10), WHITE, None, "topleft")
            status = "salvo!" if cleared else ("em andamento" if open_ else "trancado")
            text(surface, fonts, status, 18, (row.x + 22, row.y + 42), (203, 213, 225), None, "topleft")
            bar = pygame.Rect(row.x + 520, row.y + 26, 360, 18)
            pygame.draw.rect(surface, (15, 23, 42), bar, border_radius=9)
            pygame.draw.rect(surface, GOLD, (bar.x, bar.y, int(bar.w * stars / 30), bar.h), border_radius=9)
            mark = bar.x + int(bar.w * goal / 30)
            pygame.draw.line(surface, WHITE, (mark, bar.y - 5), (mark, bar.bottom + 5), 2)
            text(surface, fonts, f"★ {stars}/30", 22, (row.right - 150, row.y + 22), GOLD, None, "topleft")
            y += 84
        skills = profile["skills"]
        x = 96
        for world in range(1, WORLD_COUNT + 1):
            skill = WORLDS[world]["skill"]
            item = skills.get(skill)
            correct = int(item["correct"]) if item else 0
            total = correct + (int(item["wrong"]) if item else 0)
            label = f"{WORLDS[world]['unit'].capitalize()}: {int(100 * correct / total)}%" if total else f"{WORLDS[world]['unit'].capitalize()}: —"
            text(surface, fonts, label, 20, (x, 584), WHITE, None, "topleft")
            x += 220
        draw_button(surface, fonts, EXPORT_BUTTON, "Exportar resumo", (37, 99, 235), WHITE, True)
        if self.notice:
            text(surface, fonts, self.notice, 18, (96, 640), (134, 239, 172), None, "topleft")
