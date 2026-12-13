"""Tela inicial: arte-chave, logo LETRARIA e menu principal."""

from __future__ import annotations

import pygame

from config import HEIGHT, WIDTH
from data.worlds import DIFFICULTIES, DIFFICULTY_LABEL, DIFFICULTY_NOTE
from graphics.art import Backdrop, load
from graphics.look import GOLD, INK, WHITE, draw_button, overlay, round_box, text
from scenes.story_scene import out_cubic
from ui.widgets import Menu

MENU_BOUNDS = pygame.Rect(70, 290, 400, 400)
_LEFT_FADE = {}
_LOGO: pygame.Surface | None = None
PLAY_OPTIONS = (
    ("continuar", "Continuar aventura"),
    ("nova", "Nova aventura"),
)
CHEAT_GAP = 1.2
CHEAT_CHIME_HOLD = 0.48  # deixa o tinido soar antes de trocar de cena
CHEATS = {
    "zerar": "unlock",
    "final": "ending",
}


def left_fade() -> pygame.Surface:
    sheet = _LEFT_FADE.get("left")
    if sheet is None:
        sheet = pygame.Surface((700, HEIGHT), pygame.SRCALPHA)
        for x in range(700):
            alpha = int(210 * (1 - x / 699) ** 1.15)
            pygame.draw.line(sheet, (8, 12, 28, alpha), (x, 0), (x, HEIGHT))
        _LEFT_FADE["left"] = sheet
    return sheet


def title_logo(width: int = 720) -> pygame.Surface | None:
    """Rosto do jogo: grande o bastante para ser admirado, sem cobrir o menu."""
    global _LOGO
    source = load("logo_letraria")
    if source is None:
        return None
    height = max(1, int(source.get_height() * width / source.get_width()))
    if height > 230:
        height = 230
        width = max(1, int(source.get_width() * height / source.get_height()))
    key = (width, height)
    if _LOGO is None or _LOGO.get_size() != key:
        _LOGO = pygame.transform.smoothscale(source, (width, height))
    return _LOGO


class TitleScene:
    def __init__(self, app):
        self.app = app
        self.time = 0.0
        self.backdrop = Backdrop("keyart")
        self.profile = app.save.latest_profile()
        self.has_progress = bool(
            self.profile and (self.profile["phases"] or self.profile["story"].get("seen_prologue"))
        )
        self.menu = Menu([
            ("jogar", "Jogar"),
            ("progresso", "Progresso"),
            ("ajustes", "Configurações"),
            ("sobre", "Sobre"),
            ("sair", "Sair"),
        ])
        self.choosing = False
        self.choosing_play = False
        self.play_index = 0
        self.resume = False
        self.level = 0
        self._cheat = ""
        self._cheat_age = 0.0
        self._cheat_pending = ""
        self._cheat_hold = 0.0

    def on_enter(self):
        self.app.audio.play_music("title")
        self.profile = self.app.save.latest_profile()
        self.has_progress = bool(
            self.profile and (self.profile["phases"] or self.profile["story"].get("seen_prologue"))
        )
        if not self.app.welcomed:
            self.app.welcomed = True
            self.app.speak(self.app.welcome_line(), "leo")

    def _run_cheat(self, action: str) -> None:
        if action == "unlock":
            self.app.cheat_unlock_all()
            self.profile = self.app.profile
            self.has_progress = True
        elif action == "ending":
            self.app.cheat_show_ending()

    def _feed_cheat(self, dt, inp) -> bool:
        """Lê digitação rápida no menu; devolve True se um macete disparou."""
        if self._cheat_pending:
            self._cheat_hold -= dt
            if self._cheat_hold <= 0:
                action = self._cheat_pending
                self._cheat_pending = ""
                self._run_cheat(action)
            return True
        self._cheat_age += dt
        if self._cheat and self._cheat_age > CHEAT_GAP:
            self._cheat = ""
        chars = getattr(inp, "chars", "") or ""
        if not chars:
            return False
        for glyph in chars:
            self._cheat += glyph
            self._cheat_age = 0.0
            for word, action in CHEATS.items():
                if self._cheat.endswith(word):
                    self._cheat = ""
                    self.app.audio.play_sfx("cheat")
                    if action == "ending":
                        # Troca imediata corta o tinido; espera ele soar.
                        self._cheat_pending = action
                        self._cheat_hold = CHEAT_CHIME_HOLD
                    else:
                        self._run_cheat(action)
                    return True
        if len(self._cheat) > 12:
            self._cheat = self._cheat[-12:]
        return False

    def update(self, dt, inp):
        self.app.handle_global(inp)
        self.time += dt
        self.backdrop.update(dt)
        if not self.choosing and not self.choosing_play and self._feed_cheat(dt, inp):
            return
        if self.choosing_play:
            self._choose_play(inp)
            return
        if self.choosing:
            self._choose_level(inp)
            return
        choice = self.menu.handle(inp, MENU_BOUNDS)
        if choice == "__nav__":
            self.app.audio.play_sfx("navigate")
        elif choice == "jogar":
            self.app.audio.play_sfx("select")
            if self.has_progress:
                self.choosing_play = True
                self.play_index = 0
                self.app.speak(self.app.ui_line("choose_play") or "Continuar aventura ou nova aventura?", "leo")
            else:
                self._open_levels()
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
        elif choice == "sobre":
            self.app.audio.play_sfx("select")
            self.app.goto("about")
        elif choice == "sair":
            self.app.quit()

    def _open_levels(self, resume: bool = False):
        self.choosing = True
        self.choosing_play = False
        self.resume = resume
        if resume and self.profile is not None:
            self.app.start_profile(self.profile)
        self.level = DIFFICULTIES.index(self.app.difficulty)
        self.app.speak(self.app.ui_line("choose_difficulty"), "leo")

    def _play_rects(self):
        return [pygame.Rect(330, 260 + index * 120, 620, 96) for index in range(len(PLAY_OPTIONS))]

    def _choose_play(self, inp):
        if inp.back:
            self.choosing_play = False
            return
        moved = False
        if inp.up or inp.left:
            self.play_index = (self.play_index - 1) % len(PLAY_OPTIONS)
            moved = True
        elif inp.down or inp.right:
            self.play_index = (self.play_index + 1) % len(PLAY_OPTIONS)
            moved = True
        if moved:
            self.app.audio.play_sfx("navigate")
            self.app.speak(PLAY_OPTIONS[self.play_index][1], "leo")
        picked = inp.confirm
        if inp.click:
            for index, rect in enumerate(self._play_rects()):
                if rect.collidepoint(inp.mouse):
                    self.play_index = index
                    picked = True
        if not picked:
            return
        self.app.audio.play_sfx("select")
        key = PLAY_OPTIONS[self.play_index][0]
        self.choosing_play = False
        if key == "continuar":
            self.app.start_profile(self.profile)
            self.app.begin_adventure()
        else:
            self._open_levels()

    def _level_rects(self):
        return [pygame.Rect(330, 230 + index * 112, 620, 96) for index in range(len(DIFFICULTIES))]

    def _choose_level(self, inp):
        if inp.back:
            self.choosing = False
            if self.has_progress:
                self.choosing_play = True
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
        slide = int((1 - out_cubic(self.time / 0.75)) * -70)
        logo = title_logo(720)
        if logo is not None:
            rect = logo.get_rect(topleft=(36 + slide, 42))
            shadow = logo.copy()
            shadow.fill((0, 0, 0, 90), special_flags=pygame.BLEND_RGBA_MULT)
            surface.blit(shadow, (rect.x + 4, rect.y + 5))
            surface.blit(logo, rect)
        else:
            text(surface, fonts, "LETRARIA", 96, (60 + slide, 72), WHITE, INK, "topleft")
        self.menu.draw(surface, fonts, self.app.palette, MENU_BOUNDS.move(slide, 0), self.app.tick)
        if self.choosing_play:
            self._draw_play(surface)
        elif self.choosing:
            self._draw_levels(surface)

    def _draw_play(self, surface):
        fonts = self.app.fonts
        surface.blit(overlay((WIDTH, HEIGHT), (8, 12, 24, 170)), (0, 0))
        card = pygame.Rect(290, 160, 700, 380)
        round_box(surface, card, (15, 23, 42), GOLD, 28, 4)
        text(surface, fonts, "O que você quer fazer?", 36, (card.centerx, 190), WHITE, None, "midtop")
        fills = {"continuar": (22, 163, 74), "nova": (37, 99, 235)}
        for index, (rect, (key, label)) in enumerate(zip(self._play_rects(), PLAY_OPTIONS)):
            focused = index == self.play_index
            draw_button(surface, fonts, rect, "", fills[key], WHITE, focused)
            body = rect.move(0, -5 if focused else 0)
            text(surface, fonts, label, 30, (body.centerx, body.centery), WHITE, INK, "center")

    def _draw_levels(self, surface):
        fonts = self.app.fonts
        surface.blit(overlay((WIDTH, HEIGHT), (8, 12, 24, 170)), (0, 0))
        card = pygame.Rect(290, 120, 700, 500)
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
