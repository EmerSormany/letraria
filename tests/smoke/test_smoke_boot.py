"""1. Smoke tests (testes de fumaça) em ambiente 100% headless.

Validam rapidamente que o ambiente SDL dummy inicializa, os módulos críticos
importam sem erro, o GameApp sobe e renderiza todas as cenas principais, e
falhas de áudio/controle/rede não derrubam a aplicação.
"""

from __future__ import annotations

import importlib
import os

import pygame
import pytest

from config import HEIGHT, WIDTH
from core.audio_engine import AudioEngine
from core.input_manager import InputManager, InputState
from core.network import NetworkWatch

pytestmark = pytest.mark.smoke

CRITICAL_MODULES = (
    "config",
    "main",
    "core.adaptive_engine",
    "core.app",
    "core.audio_engine",
    "core.diagnostics",
    "core.input_manager",
    "core.lifecycle",
    "core.network",
    "core.save_manager",
    "core.voice",
    "data.pedagogical_db",
    "data.speech",
    "data.worlds",
    "graphics.actors",
    "graphics.art",
    "graphics.icons",
    "graphics.kit",
    "graphics.look",
    "graphics.scenery",
    "scenes.boot_scene",
    "scenes.overworld_scene",
    "scenes.progress_scene",
    "scenes.results_scene",
    "scenes.settings_scene",
    "scenes.story_scene",
    "scenes.title_scene",
    "scenes.phases.base",
    "scenes.phases.mechanics",
    "ui.widgets",
)


@pytest.mark.parametrize("module_name", CRITICAL_MODULES)
def test_import_modulos_criticos(module_name: str):
    mod = importlib.import_module(module_name)
    assert mod is not None


def test_ambiente_sdl_esta_headless():
    assert os.environ.get("SDL_VIDEODRIVER") == "dummy"
    assert os.environ.get("SDL_AUDIODRIVER") == "dummy"


def test_boot_headless_e_renderizacao_das_cenas_principais(make_headless_app):
    app = make_headless_app(seed=101)
    assert app.screen is not None
    assert app.screen.get_size() == (WIDTH, HEIGHT)
    assert app.scene_name == "boot"

    # Executa alguns frames de boot sem exceção.
    for _ in range(3):
        app.tick += 0.05
        app.scene.update(0.05, InputState())
        app.scene.draw(app.screen)
        pygame.display.flip()

    app.new_profile("facil")
    app.settings["narration"] = False
    app.audio.narration = False

    for scene_name in ("title", "map", "progress", "settings"):
        app.goto(scene_name)
        assert app.scene_name == scene_name
        app.scene.update(0.05, InputState())
        app.scene.draw(app.screen)
        pygame.display.flip()

    # Entra na primeira fase e desenha um frame completo.
    app.goto("phase", phase_id=1)
    assert app.scene_name == "phase"
    app.scene.update(0.05, InputState())
    app.scene.draw(app.screen)
    pygame.display.flip()


def test_falha_de_audio_nao_interrompe_o_jogo():
    if pygame.mixer.get_init():
        pygame.mixer.quit()

    def broken_init(*_args, **_kwargs):
        raise RuntimeError("dispositivo ausente")

    engine = AudioEngine()
    assert engine.initialize(broken_init) is False
    engine.play_music("vale")
    engine.play_sfx("correct", streak=2)
    engine.speak("olá")
    engine.apply_settings(0.2, 0.2, 0.2, False)
    assert engine.available is False
    assert "ausente" in engine.last_error


def test_entrada_funciona_sem_joystick(pygame_headless):
    manager = InputManager()
    manager.joysticks = []
    state = manager.poll([], 0.016)
    assert state.device in {"teclado", "mouse", "controle"}
    assert state.confirm is False
    assert "Enter" in manager.control_caption()


def test_network_watch_nao_trava_em_modo_headless():
    watch = NetworkWatch()
    assert watch.online is False
    assert watch._thread is None
    watch.shutdown()
