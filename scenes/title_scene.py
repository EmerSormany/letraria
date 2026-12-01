"""Tela inicial: arte-chave viva, menu e escolha de dificuldade."""

from __future__ import annotations

import pygame

from config import GAME_SUBTITLE, HEIGHT, WIDTH
from data.worlds import DIFFICULTIES, DIFFICULTY_LABEL, DIFFICULTY_NOTE
from graphics.art import Backdrop
from graphics.look import (
    GOLD,
    INK,
    WHITE,
    draw_button,
    draw_wifi,
    overlay,
    round_box,
    text,
)
from scenes.story_scene import out_cubic
from ui.widgets import Menu

MENU_BOUNDS = pygame.Rect(70, 330, 420, 360)
_LEFT_FADE = {}


def left_fade() -> pygame.Surface:
    sheet = _LEFT_FADE.get("left")
    if sheet is None:
        sheet = pygame.Surface((620, HEIGHT), pygame.SRCALPHA)
        for x in range(620):
            alpha = int(225 * (1 - x / 619) ** 1.2)
            pygame.draw.line(sheet, (8, 12, 28, alpha), (x, 0), (x, HEIGHT))
        _LEFT_FADE["left"] = sheet
    return sheet


class TitleScene:
    def __init__(self, app):
        self.app = app
        self.time = 0.0
        self.backdrop = Backdrop("keyart")
        self.profile = app.save.latest_profile()
        has_progress = bool(self.profile and (self.profile["phases"] or self.profile["story"].get("seen_prologue")))
        self.menu = Menu([
            ("jogar", "Continuar aventura" if has_progress else "Jogar"),
            ("nova", "Nova aventura"),
            ("historia", "Ver a história"),
            ("progresso", "Progresso"),
            ("ajustes", "Ajustes"),
            ("sair", "Sair"),
        ])
        self.choosing = False
        self.resume = False
        self.level = 0

    def on_enter(self):
        self.app.audio.play_music("title")
        if not self.app.welcomed:
            self.app.welcomed = True
            self.app.speak(self.app.ui_line("welcome"), "leo")

    def update(self, dt, inp):
        self.app.handle_global(inp)
        self.time += dt
        self.backdrop.update(dt)
        if self.choosing:
            self._choose_level(inp)
            return
        choice = self.menu.handle(inp, MENU_BOUNDS)
        if choice == "__nav__":
            self.app.audio.play_sfx("navigate")
        elif choice == "jogar":
            self.app.audio.play_sfx("select")
            if self.profile is None or not self.profile["story"].get("seen_prologue"):
                self._open_levels(resume=True)
            else:
                self.app.start_profile(self.profile)
                self.app.begin_adventure()
        elif choice == "nova":
            self.app.audio.play_sfx("select")
            self._open_levels()
        elif choice == "historia":
            profile = self.profile or self.app.save.create_profile("Jogador")
            self.app.start_profile(profile)
            self.app.play_prologue(then=lambda: self.app.goto("title"))
        elif choice == "progresso":
            if self.profile is None:
                from data.speech import PROGRESS_EMPTY

                self.app.speak(PROGRESS_EMPTY)
                return
            self.app.start_profile(self.profile)
            self.app.goto("progress")
        elif choice == "ajustes":
            if self.profile:
                self.app.start_profile(self.profile)
            self.app.goto("settings", origin="title")
        elif choice == "sair":
            self.app.quit()

    def _open_levels(self, resume: bool = False):
        self.choosing = True
        self.resume = resume
        if resume and self.profile is not None:
            self.app.start_profile(self.profile)
        self.level = DIFFICULTIES.index(self.app.difficulty)
        self.app.speak(self.app.ui_line("choose_difficulty"), "leo")

    def _level_rects(self):
        return [pygame.Rect(330, 230 + index * 112, 620, 96) for index in range(len(DIFFICULTIES))]

    def _choose_level(self, inp):
        if inp.back:
            self.choosing = False
            return
        moved = False
        if inp.up or inp.left:
            self.level = (self.level - 1) % len(DIFFICULTIES)
            moved = True
        elif inp.down or inp.right:
            self.level = (self.level + 1) % len(DIFFICULTIES)
            moved = True
        if moved:
            self.app.audio.play_sfx("navigate")
            self.app.speak(DIFFICULTY_NOTE[DIFFICULTIES[self.level]])
        picked = inp.confirm
        if inp.click:
            for index, rect in enumerate(self._level_rects()):
                if rect.collidepoint(inp.mouse):
                    self.level = index
                    picked = True
        if picked:
            self.app.audio.play_sfx("select")
            if self.resume and self.profile is not None:
                self.app.start_profile(self.profile)
                self.app.set_difficulty(DIFFICULTIES[self.level])
            else:
                self.app.new_profile(DIFFICULTIES[self.level])
            self.app.play_prologue()

    def draw(self, surface):
        self.backdrop.draw(surface)
        surface.blit(left_fade(), (0, 0))
        fonts = self.app.fonts
        slide = int((1 - out_cubic(self.time / 0.8)) * -60)
        x = 70 + slide
        pill = pygame.Rect(x, 70, 210, 38)
        pygame.draw.rect(surface, (220, 38, 38), pill, border_radius=19)
        text(surface, fonts, "JOGO EDUCATIVO", 18, pill.center, WHITE, None, "center")
        text(surface, fonts, "LETRARIA", 88, (x - 4, 116), WHITE, INK, "topleft")
        text(surface, fonts, GAME_SUBTITLE, 32, (x, 222), (254, 240, 138), INK, "topleft")
        text(surface, fonts, "Ajude o Leo a devolver as letras aos mundos!", 20, (x, 276), (226, 232, 240), None, "topleft")
        self.menu.draw(surface, fonts, self.app.palette, MENU_BOUNDS.move(slide, 0), self.app.tick)
        guide = "Setas escolhem   OK confirma" if self.app.input.device != "controle" else "Direcional escolhe   A confirma"
        text(surface, fonts, guide, 16, (x, HEIGHT - 26), (203, 213, 225), None, "topleft")
        online = bool(getattr(self.app, "network", None) and self.app.network.online)
        draw_wifi(surface, 1248, 28, online)
        if self.choosing:
            self._draw_levels(surface)

    def _draw_levels(self, surface):
        fonts = self.app.fonts
        surface.blit(overlay((WIDTH, HEIGHT), (8, 12, 24, 170)), (0, 0))
        card = pygame.Rect(290, 120, 700, 530)
        round_box(surface, card, (15, 23, 42), GOLD, 28, 4)
        text(surface, fonts, "Como você quer jogar?", 38, (card.centerx, 150), WHITE, None, "midtop")
        fills = {"facil": (22, 163, 74), "intermediario": (217, 119, 6), "dificil": (220, 38, 38)}
        for index, (rect, key) in enumerate(zip(self._level_rects(), DIFFICULTIES)):
            focused = index == self.level
            draw_button(surface, fonts, rect, "", fills[key], WHITE, focused)
            body = rect.move(0, -5 if focused else 0)
            label = DIFFICULTY_LABEL[key] + ("  (recomendado)" if key == "facil" else "")
            text(surface, fonts, label, 28, (body.x + 28, body.y + 16), WHITE, INK, "topleft")
            text(surface, fonts, DIFFICULTY_NOTE[key], 20, (body.x + 30, body.y + 58), (254, 249, 195), None, "topleft")
        text(surface, fonts, "Dá para mudar depois em Ajustes.", 18, (card.centerx, card.bottom - 40), (203, 213, 225), None, "midtop")
