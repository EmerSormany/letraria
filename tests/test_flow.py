"""Fluxo do jogo: história, dificuldades, estrelas, mundos e mecânicas."""

from __future__ import annotations

import os
import unittest
from tempfile import TemporaryDirectory

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from core.app import GameApp
from core.input_manager import InputState
from data.worlds import SLOTS, phase_id


class FlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._data = TemporaryDirectory()
        cls._previous = os.environ.get("LETRARIA_DATA_DIR")
        os.environ["LETRARIA_DATA_DIR"] = cls._data.name
        cls.app = GameApp()
        cls.app.settings["narration"] = False
        cls.app.audio.narration = False

    @classmethod
    def tearDownClass(cls):
        cls.app.audio.shutdown()
        if cls._previous is None:
            os.environ.pop("LETRARIA_DATA_DIR", None)
        else:
            os.environ["LETRARIA_DATA_DIR"] = cls._previous
        cls._data.cleanup()

    def setUp(self):
        self.app.new_profile("facil")
        self.app.settings["narration"] = False

    # ----- utilidades
    def step(self, inp=None, frames=1, dt=0.05):
        for _ in range(frames):
            self.app.input_state = inp or InputState()
            self.app.scene.update(dt, self.app.input_state)

    def finish_story(self, limit=400):
        start = self.app.scene
        for _ in range(limit):
            if self.app.scene_name not in ("story", "portal"):
                return
            self.step(InputState(confirm=True))
            self.step(frames=3)
            if self.app.scene_name == "portal":
                self.app.scene.time = self.app.scene.LENGTH
        self.fail(f"história presa em {self.app.scene_name} (início {start})")

    def win(self, pid, misses=0):
        self.app.goto("phase", phase_id=pid)
        phase = self.app.scene
        for _ in range(misses):
            phase.miss()
        guard = 0
        while not phase.victory and guard < 20:
            phase.debug_solve()
            self.step()
            guard += 1
        self.assertTrue(phase.victory)
        return phase

    def clear_world(self, world, misses=0):
        for slot in range(1, SLOTS + 1):
            self.win(phase_id(world, slot), misses)
        self.app.show_results(self.app.scene._payload())
        self.app.after_results()

    # ----- história e menus
    def test_nova_aventura_escolhe_dificuldade_e_abre_o_prologo(self):
        self.app.goto("title")
        scene = self.app.scene
        keys = [key for key, _label in scene.menu.options]
        scene.menu.index = keys.index("nova")
        self.step(InputState(confirm=True))
        self.assertTrue(scene.choosing)
        self.assertEqual(scene.level, 0)
        self.step(InputState(down=True))
        self.step(InputState(confirm=True))
        self.assertEqual(self.app.scene_name, "story")
        self.assertEqual(self.app.difficulty, "intermediario")
        self.finish_story()
        self.assertEqual(self.app.scene_name, "map")
        self.assertTrue(self.app.story_state()["seen_prologue"])

    def test_jogar_com_perfil_antigo_mantem_o_progresso(self):
        self.win(1)
        old = self.app.profile["id"]
        self.app.goto("title")
        scene = self.app.scene
        keys = [key for key, _label in scene.menu.options]
        scene.menu.index = keys.index("jogar")
        self.step(InputState(confirm=True))
        self.assertTrue(scene.choosing)
        self.step(InputState(confirm=True))
        self.assertEqual(self.app.scene_name, "story")
        self.assertEqual(self.app.profile["id"], old)
        self.assertTrue(self.app.save.unlocked(self.app.profile, 2))

    def test_prologo_tem_escolha_do_jogador(self):
        self.app.play_prologue()
        scene = self.app.scene
        index = next(i for i, panel in enumerate(scene.panels) if panel.get("choices"))
        scene._show(index)
        scene.visible = scene.total
        self.step(InputState(right=True))
        self.step(InputState(confirm=True))
        self.assertEqual(scene.chosen, 1)
        self.step(frames=30)
        self.assertEqual(scene.index, index + 1)

    def test_voltar_pula_a_historia(self):
        self.app.play_prologue()
        self.step(InputState(back=True))
        self.assertEqual(self.app.scene_name, "map")

    # ----- dificuldades
    def test_dicas_por_dificuldade(self):
        self.app.set_difficulty("facil")
        phase = self.win_ready(1)
        self.assertFalse(phase.show_answer_hint())
        phase.miss()
        self.assertTrue(phase.show_answer_hint())

        self.app.set_difficulty("intermediario")
        phase = self.win_ready(1)
        phase.miss()
        self.assertFalse(phase.show_answer_hint())
        phase.miss()
        self.assertTrue(phase.show_answer_hint())
        phase.give_hint()
        phase.give_hint()
        self.assertEqual(phase.hints, 1)

        self.app.set_difficulty("dificil")
        phase = self.win_ready(1)
        for _ in range(4):
            phase.miss()
        phase.give_hint()
        self.assertFalse(phase.show_answer_hint())
        self.assertEqual(phase.hints, 0)
        self.assertNotIn("ajuda", [key for key, _label in phase.pause_menu.options])

    def win_ready(self, pid):
        self.app.goto("phase", phase_id=pid)
        return self.app.scene

    def test_estrelas_por_erros(self):
        self.app.set_difficulty("facil")
        self.assertEqual(self.win(1, misses=1).stars(), 3)
        self.assertEqual(self.win(1, misses=3).stars(), 2)
        self.app.set_difficulty("dificil")
        self.assertEqual(self.win(1, misses=1).stars(), 2)
        self.assertEqual(self.win(1, misses=4).stars(), 1)

    # ----- mundos
    def test_fases_e_mundos_bloqueados(self):
        save, profile = self.app.save, self.app.profile
        self.assertTrue(save.unlocked(profile, 1))
        self.assertFalse(save.unlocked(profile, 2))
        self.assertFalse(save.world_unlocked(profile, 2))
        self.win(1)
        self.assertTrue(save.unlocked(self.app.profile, 2))

    def test_mundo_abaixo_da_meta_pede_para_jogar_de_novo(self):
        self.app.set_difficulty("facil")
        self.clear_world(1, misses=3)
        self.assertEqual(self.app.scene_name, "map")
        self.assertFalse(self.app.save.world_cleared(self.app.profile, 1))
        self.assertFalse(self.app.save.world_unlocked(self.app.profile, 2))
        self.assertEqual(self.app.scene.notice, self.app.ui_line("replay_world"))

    def test_mundo_na_meta_abre_transicao_e_proximo_mundo(self):
        self.app.set_difficulty("facil")
        self.clear_world(1)
        self.assertEqual(self.app.scene_name, "story")
        self.assertIn(1, self.app.story_state()["cleared"])
        self.finish_story()
        self.assertEqual(self.app.scene_name, "map")
        self.assertEqual(self.app.scene.world, 2)
        self.assertTrue(self.app.save.world_unlocked(self.app.profile, 2))
        self.assertIn(1, self.app.story_state()["transitions_seen"])
        self.assertIn(2, self.app.story_state()["arrivals_seen"])

    def test_mapa_troca_de_mundo_so_se_aberto(self):
        self.app.goto("map", world=1)
        self.step(InputState(tab=1))
        self.assertEqual(self.app.scene.world, 1)
        self.app.mark_story("cleared", 1)
        self.app.goto("map", world=1)
        self.step(InputState(tab=1))
        self.assertEqual(self.app.scene.world, 2)

    # ----- mecânicas e pausa
    def test_todas_as_fases_terminam(self):
        for world in range(1, 6):
            for slot in range(1, SLOTS + 1):
                with self.subTest(world=world, slot=slot):
                    self.win(phase_id(world, slot))

    def test_pausa_e_retorno_ao_mapa(self):
        phase = self.win_ready(4)
        self.step(InputState(pause=True))
        self.assertTrue(phase.paused)
        self.step(InputState(back=True))
        self.assertFalse(phase.paused)
        self.step(InputState(pause=True))
        keys = [key for key, _label in phase.pause_menu.options]
        phase.pause_menu.index = keys.index("sair")
        self.step(InputState(confirm=True))
        self.assertEqual(self.app.scene_name, "map")

    def test_navegacao_de_cenas(self):
        for name in ("title", "settings", "progress", "map"):
            self.app.goto(name)
            self.assertEqual(self.app.scene_name, name)
            self.step()
            self.app.scene.draw(self.app.screen)


if __name__ == "__main__":
    unittest.main()
