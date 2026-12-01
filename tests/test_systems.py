"""Áudio pode falhar sem encerrar o jogo. Entrada funciona sem controle."""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from core.audio_engine import AudioEngine
from core.input_manager import InputManager, InputState, action_for_button


class MusicTests(unittest.TestCase):
    def test_cada_fase_tem_musica_propria(self):
        import numpy as np

        from core.audio_engine import SR, THEME_VOICES, THEMES, compose_track

        kinds = [
            "portal", "river", "trail", "atelier", "bridge",
            "forge", "clearing", "station", "market", "castle",
        ]
        for kind in kinds:
            self.assertIn(kind, THEMES)
        voices = {THEME_VOICES[kind] for kind in kinds}
        self.assertGreaterEqual(len(voices), 5)
        tracks = {kind: compose_track(kind, 0) for kind in kinds}
        self.assertEqual(len({track.tobytes() for track in tracks.values()}), len(kinds))
        self.assertNotEqual(compose_track("portal", 0).tobytes(), compose_track("portal", 1).tobytes())
        self.assertNotEqual(compose_track("portal", 1).tobytes(), compose_track("portal", 2).tobytes())
        for kind, track in tracks.items():
            self.assertGreater(len(track) / SR, 30, kind)

        def spectrum(samples):
            clip = samples[: SR * 8]
            spec = np.abs(np.fft.rfft(clip * np.hanning(len(clip))))
            spec = spec / (float(spec.sum()) + 1e-9)
            return spec

        def cosine(left, right):
            size = min(len(left), len(right))
            a = left[:size]
            b = right[:size]
            return float(np.dot(a, b) / ((np.linalg.norm(a) * np.linalg.norm(b)) + 1e-9))

        specs = {kind: spectrum(track) for kind, track in tracks.items()}
        unlike = (
            ("portal", "forge"),
            ("river", "castle"),
            ("station", "atelier"),
            ("market", "clearing"),
            ("bridge", "trail"),
        )
        for left, right in unlike:
            self.assertLess(cosine(specs[left], specs[right]), 0.93, f"{left} parece {right}")


class AudioTests(unittest.TestCase):
    def test_falha_de_audio_nao_interrompe(self):
        if pygame.mixer.get_init():
            pygame.mixer.quit()

        def broken(*_args, **_kwargs):
            raise RuntimeError("dispositivo ausente")

        engine = AudioEngine()
        self.assertFalse(engine.initialize(broken))
        engine.play_music("vale")
        engine.play_sfx("correct", streak=2)
        engine.speak("olá")
        engine.apply_settings(0.2, 0.2, 0.2, False)
        self.assertFalse(engine.available)
        self.assertIn("ausente", engine.last_error)

    def test_shutdown_encerra_o_mixer(self):
        engine = AudioEngine()
        engine.initialize()
        engine.shutdown()
        self.assertFalse(engine.available)
        self.assertTrue(engine._closed)
        engine.shutdown()


class InputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not pygame.get_init():
            pygame.init()

    def test_sem_joystick(self):
        manager = InputManager()
        manager.joysticks = []
        state = manager.poll([], 0.016)
        self.assertIn(state.device, {"teclado", "mouse", "controle"})
        self.assertFalse(state.confirm)
        self.assertIn("Enter", manager.control_caption())

    def test_mapeamento_usb_do_controle(self):
        self.assertEqual(action_for_button(0), "confirm")
        self.assertEqual(action_for_button(2), "confirm")
        self.assertEqual(action_for_button(1), "back")
        self.assertEqual(action_for_button(3), "hint")
        self.assertEqual(action_for_button(4), "listen")
        self.assertEqual(action_for_button(7), "pause")
        self.assertEqual(action_for_button(11), "up")
        self.assertEqual(action_for_button(12), "down")
        self.assertEqual(action_for_button(13), "left")
        self.assertEqual(action_for_button(14), "right")
        self.assertIsNone(action_for_button(20))
        state = InputState()
        self.assertFalse(state.listen)
        manager = InputManager()
        manager.device = "controle"
        manager.joystick_name = "USB Gamepad"
        self.assertIn("A confirma", manager.control_caption())


if __name__ == "__main__":
    unittest.main()
