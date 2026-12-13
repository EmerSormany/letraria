"""Ranking estilo arcade: iniciais de 3 letras, estrelas e tempo até zerar."""

from __future__ import annotations

import pygame

from data.speech import RANKING_PROMPT, RANKING_SAVED
from graphics.art import Backdrop
from graphics.look import GOLD, WHITE, round_box, text

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def format_time(seconds: int) -> str:
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


class RankingScene:
    def __init__(self, app, stars: int | None = None, seconds: int | None = None, enter: bool = True):
        self.app = app
        self.backdrop = Backdrop("story_final", darken=140)
        profile = app.profile
        self.stars = int(stars if stars is not None else (app.save.total_stars(profile) if profile else 0))
        self.seconds = int(
            seconds if seconds is not None else (app.save.adventure_seconds(profile) if profile else 0)
        )
        self.mode = "entry" if enter else "board"
        self.letters = [0, 0, 0]  # índices em ALPHABET → AAA
        self.slot = 0
        self.blink = 0.0
        self.board = app.save.ranking_board()
        self.highlight_id = None

    def on_enter(self):
        self.app.audio.play_music("victory")
        if self.mode == "entry":
            self.app.speak(RANKING_PROMPT, "narradora")

    def _initials(self) -> str:
        return "".join(ALPHABET[index] for index in self.letters)

    def _nudge(self, delta: int) -> None:
        self.letters[self.slot] = (self.letters[self.slot] + delta) % len(ALPHABET)
        self.app.audio.play_sfx("navigate")
        self.blink = 0.0

    def _advance(self) -> None:
        if self.slot < 2:
            self.slot += 1
            self.app.audio.play_sfx("select")
            self.blink = 0.0
            return
        self._submit()

    def _submit(self) -> None:
        entry_id = self.app.save.add_ranking(self._initials(), self.stars, self.seconds)
        self.board = self.app.save.ranking_board()
        self.highlight_id = entry_id
        self.mode = "board"
        self.app.audio.play_sfx("fanfare")
        self.app.speak(RANKING_SAVED, "leo")

    def _leave(self) -> None:
        from data.worlds import WORLD_COUNT

        self.app.goto("map", world=WORLD_COUNT, notice=self.app.ui_line("all_saved"))

    def update(self, dt, inp):
        self.app.handle_global(inp)
        self.backdrop.update(dt)
        self.blink += dt
        if self.mode == "board":
            if inp.confirm or inp.back or inp.click:
                self.app.audio.play_sfx("select")
                self._leave()
            return

        chars = getattr(inp, "chars", "") or ""
        for glyph in chars:
            letter = glyph.upper()
            if letter in ALPHABET:
                self.letters[self.slot] = ALPHABET.index(letter)
                self.app.audio.play_sfx("navigate")
                self._advance()

        if inp.up:
            self._nudge(1)
        elif inp.down:
            self._nudge(-1)
        elif inp.left:
            self.slot = (self.slot - 1) % 3
            self.app.audio.play_sfx("navigate")
            self.blink = 0.0
        elif inp.right:
            self.slot = (self.slot + 1) % 3
            self.app.audio.play_sfx("navigate")
            self.blink = 0.0
        elif inp.confirm or (inp.click and self._entry_rect().collidepoint(inp.mouse)):
            self._advance()
        elif inp.back:
            if self.slot > 0:
                self.slot -= 1
                self.app.audio.play_sfx("navigate")
            else:
                # Pula a gravação e só mostra o quadro.
                self.mode = "board"
                self.board = self.app.save.ranking_board()
                self.app.audio.play_sfx("select")

    def _entry_rect(self) -> pygame.Rect:
        return pygame.Rect(390, 250, 500, 120)

    def draw(self, surface):
        self.backdrop.draw(surface)
        fonts = self.app.fonts
        card = pygame.Rect(180, 40, 920, 640)
        round_box(surface, card, (15, 23, 42), GOLD, 24, 4)
        text(surface, fonts, "Ranking dos leitores", 40, (card.centerx, 62), WHITE, None, "midtop")
        text(
            surface,
            fonts,
            f"★ {self.stars} estrelas   ·   tempo {format_time(self.seconds)}",
            24,
            (card.centerx, 118),
            (254, 240, 138),
            None,
            "midtop",
        )
        if self.mode == "entry":
            self._draw_entry(surface, fonts, card)
        else:
            self._draw_board(surface, fonts, card)

    def _draw_entry(self, surface, fonts, card):
        text(surface, fonts, "Digite 3 letras do seu nome", 26, (card.centerx, 190), WHITE, None, "midtop")
        box = self._entry_rect()
        round_box(surface, box, (30, 41, 59), GOLD, 18, 3)
        for index, letter_i in enumerate(self.letters):
            x = box.x + 90 + index * 140
            focused = index == self.slot and (int(self.blink * 3) % 2 == 0)
            color = GOLD if focused else WHITE
            text(surface, fonts, ALPHABET[letter_i], 72, (x, box.centery), color, None, "center")
            if focused:
                pygame.draw.line(surface, GOLD, (x - 28, box.bottom - 22), (x + 28, box.bottom - 22), 3)
        text(
            surface,
            fonts,
            "← → escolhe a casa   ↑ ↓ troca a letra   Enter confirma",
            20,
            (card.centerx, 420),
            (203, 213, 225),
            None,
            "midtop",
        )
        text(surface, fonts, "Ou digite no teclado", 20, (card.centerx, 452), (148, 163, 184), None, "midtop")

    def _draw_board(self, surface, fonts, card):
        text(surface, fonts, "Melhores pontuações", 28, (card.centerx, 180), WHITE, None, "midtop")
        if not self.board:
            text(surface, fonts, "Ainda não há nomes no ranking.", 24, (card.centerx, 320), (203, 213, 225), None, "center")
        else:
            y = 230
            for place, row in enumerate(self.board, start=1):
                mine = self.highlight_id is not None and row["id"] == self.highlight_id
                fill = (60, 40, 10) if mine else (30, 41, 59)
                border = WHITE if mine else (71, 85, 105)
                line = pygame.Rect(240, y, 800, 42)
                round_box(surface, line, fill, border, 10, 2)
                tint = GOLD if mine else WHITE
                text(surface, fonts, f"{place:02d}", 24, (line.x + 24, line.centery), tint, None, "midleft")
                text(surface, fonts, row["initials"], 28, (line.x + 110, line.centery), tint, None, "midleft")
                text(surface, fonts, f"★ {row['stars']}", 24, (line.x + 320, line.centery), GOLD, None, "midleft")
                text(surface, fonts, format_time(row["seconds"]), 24, (line.right - 36, line.centery), tint, None, "midright")
                y += 48
        hint = "Enter ou clique para continuar"
        text(surface, fonts, hint, 22, (card.centerx, card.bottom - 36), (203, 213, 225), None, "midbottom")
