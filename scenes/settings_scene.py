"""Configurações de áudio, dificuldade e acessibilidade."""

from __future__ import annotations

import pygame

from data.speech import PROFILE_RESET, RANKING_RESET
from data.worlds import DIFFICULTIES, DIFFICULTY_LABEL, DIFFICULTY_NOTE
from graphics.art import Backdrop
from graphics.look import GOLD, INK, WHITE, round_box, text


class SettingsScene:
    def __init__(self, app, origin="title"):
        self.app = app
        self.origin = origin
        self.index = 0
        self.rows = [
            "difficulty", "music", "sfx", "voice", "narration",
            "comfort", "reduce_motion", "high_contrast", "fullscreen",
            "story", "reset", "clear_ranking", "back",
        ]
        self.backdrop = Backdrop("keyart", darken=150)

    def on_enter(self):
        self.app.audio.play_music("title")

    def update(self, dt, inp):
        self.app.handle_global(inp)
        self.backdrop.update(dt)
        if inp.up:
            self.index = (self.index - 1) % len(self.rows)
            self.app.audio.play_sfx("navigate")
        elif inp.down:
            self.index = (self.index + 1) % len(self.rows)
            self.app.audio.play_sfx("navigate")
        elif inp.click:
            for index, rect in enumerate(self._rects()):
                if rect.collidepoint(inp.mouse):
                    self.index = index
                    self._change(1, confirm=True)
        elif inp.left or inp.right or inp.confirm:
            self._change(-1 if inp.left else 1, confirm=inp.confirm)
        elif inp.back:
            self._leave()

    def _change(self, direction: int, confirm: bool = False):
        key = self.rows[self.index]
        settings = self.app.settings
        if key in {"music", "sfx", "voice"}:
            settings[key] = round(min(1.0, max(0.0, settings[key] + direction * 0.1)), 2)
            self.app.apply_settings()
        elif key == "narration":
            settings["narration"] = not settings["narration"]
            self.app.apply_settings()
        elif key == "difficulty":
            current = DIFFICULTIES.index(self.app.difficulty)
            value = DIFFICULTIES[(current + direction) % len(DIFFICULTIES)]
            self.app.set_difficulty(value)
            self.app.speak(DIFFICULTY_NOTE[value])
        elif key in {"comfort", "reduce_motion", "high_contrast", "fullscreen"}:
            settings[key] = not settings[key]
            if key == "fullscreen":
                self.app.apply_display()
            if key == "comfort" and settings["comfort"]:
                settings["reduce_motion"] = True
            self.app.refresh_palette()
            self.app.scenery.clear()
        elif key == "story":
            if confirm:
                self._persist()
                if self.app.profile is None:
                    self.app.start_profile(self.app.save.latest_profile() or self.app.save.create_profile("Jogador"))
                self.app.play_prologue(then=lambda: self.app.goto("settings", origin=self.origin))
            return
        elif key == "reset":
            if confirm and self.app.profile:
                self.app.profile = self.app.save.reset_profile(self.app.profile["id"])
                self.app.start_profile(self.app.profile)
                self.app.speak(PROFILE_RESET)
        elif key == "clear_ranking":
            if confirm:
                self.app.save.clear_ranking()
                self.app.speak(RANKING_RESET)
        elif key == "back":
            self._leave()
            return
        self._persist()
        self.app.audio.play_sfx("select")

    def _persist(self):
        self.app.persist_settings()

    def _leave(self):
        self._persist()
        if self.origin == "map" and self.app.profile:
            self.app.goto("map")
        else:
            self.app.goto("title")

    def _rects(self):
        return [pygame.Rect(260, 108 + index * 40, 760, 36) for index in range(len(self.rows))]

    def draw(self, surface):
        self.backdrop.draw(surface)
        fonts = self.app.fonts
        card = pygame.Rect(220, 28, 840, 664)
        round_box(surface, card, (15, 23, 42), GOLD, 24, 4)
        text(surface, fonts, "Configurações", 40, (card.centerx, 44), WHITE, None, "midtop")
        s = self.app.settings
        on = lambda flag: "ligado" if flag else "desligado"
        labels = {
            "difficulty": f"Dificuldade  {DIFFICULTY_LABEL[self.app.difficulty]}",
            "music": f"Música  {int(s['music'] * 100)}%",
            "sfx": f"Efeitos  {int(s['sfx'] * 100)}%",
            "voice": f"Volume da voz  {int(s['voice'] * 100)}%",
            "narration": f"Vozes  {on(s['narration'])}",
            "comfort": f"Conforto sensorial  {on(s['comfort'])}",
            "reduce_motion": f"Reduzir animações  {on(s['reduce_motion'])}",
            "high_contrast": f"Alto contraste  {on(s['high_contrast'])}",
            "fullscreen": f"Tela cheia  {on(s['fullscreen'])}",
            "story": "Ver a história de novo",
            "reset": "Apagar progresso da última aventura",
            "clear_ranking": "Zerar ranking",
            "back": "Voltar",
        }
        for index, (key, rect) in enumerate(zip(self.rows, self._rects())):
            focused = index == self.index
            if focused:
                round_box(surface, rect, GOLD, WHITE, 10, 2)
            text(surface, fonts, labels[key], 24, (rect.x + 16, rect.y + 4), INK if focused else WHITE, None, "topleft")
        if self.rows[self.index] == "difficulty":
            text(surface, fonts, DIFFICULTY_NOTE[self.app.difficulty], 20, (card.centerx, card.bottom - 28), (254, 240, 138), None, "midtop")
