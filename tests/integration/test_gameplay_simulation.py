"""3. Testes de Integração e Simulação (Headless Client) — Fluxo Completo do Jogo.

Dirige o GameApp de ponta a ponta sem janela física: menus, história, escolhas,
dificuldades, cálculo de estrelas, desbloqueio de fases/mundos, transições,
final da campanha, comandos globais e conclusão de todas as 50 fases.
"""

from __future__ import annotations

import pytest

from core.input_manager import InputState
from data.worlds import SLOTS, WORLD_COUNT, phase_id

pytestmark = pytest.mark.integration


def test_nova_aventura_escolhe_dificuldade_e_abre_o_prologo(game_driver):
    app = game_driver.app
    app.goto("title")
    scene = app.scene
    keys = [key for key, _label in scene.menu.options]
    assert "nova" not in keys
    scene.menu.index = keys.index("jogar")
    game_driver.step(InputState(confirm=True))
    assert scene.choosing is True
    assert scene.level == 0
    game_driver.step(InputState(down=True))
    game_driver.step(InputState(confirm=True))
    assert app.scene_name == "story"
    assert app.difficulty == "intermediario"
    game_driver.finish_story()
    assert app.scene_name == "map"
    assert app.story_state()["seen_prologue"] is True


def test_jogar_com_perfil_antigo_mantem_o_progresso(game_driver):
    app = game_driver.app
    game_driver.win_phase(1)
    old_id = app.profile["id"]
    app.goto("title")
    scene = app.scene
    keys = [key for key, _label in scene.menu.options]
    scene.menu.index = keys.index("jogar")
    game_driver.step(InputState(confirm=True))
    assert scene.choosing_play is True
    assert scene.play_index == 0  # Continuar aventura
    game_driver.step(InputState(confirm=True))
    assert app.profile["id"] == old_id
    assert app.save.unlocked(app.profile, 2) is True
    assert app.scene_name in {"map", "story"}


def test_prologo_avanca_sem_escolha(game_driver):
    app = game_driver.app
    app.play_prologue()
    scene = app.scene
    assert not any(panel.get("choices") for panel in scene.panels)
    scene._show(0)
    scene.visible = scene.total
    before = scene.index
    # Sem confirmação, não avança automaticamente.
    game_driver.step(frames=20)
    assert scene.index == before
    game_driver.step(InputState(confirm=True))
    assert scene.index == before + 1


def test_voltar_pula_a_historia(game_driver):
    app = game_driver.app
    app.play_prologue()
    game_driver.step(InputState(back=True))
    assert app.scene_name == "map"


def test_dicas_por_dificuldade(game_driver):
    app = game_driver.app

    app.set_difficulty("facil")
    phase = game_driver.open_phase(1)
    assert phase.show_answer_hint() is False
    phase.miss()
    assert phase.show_answer_hint() is True

    app.set_difficulty("intermediario")
    phase = game_driver.open_phase(1)
    phase.miss()
    assert phase.show_answer_hint() is False
    phase.miss()
    assert phase.show_answer_hint() is True
    phase.give_hint()
    phase.give_hint()
    assert phase.hints == 1

    app.set_difficulty("dificil")
    phase = game_driver.open_phase(1)
    for _ in range(4):
        phase.miss()
    phase.give_hint()
    assert phase.show_answer_hint() is False
    assert phase.hints == 0
    assert "ajuda" not in [key for key, _label in phase.pause_menu.options]


def test_estrelas_por_erros(game_driver):
    app = game_driver.app
    app.set_difficulty("facil")
    assert game_driver.win_phase(1, misses=1).stars() == 3
    assert game_driver.win_phase(1, misses=3).stars() == 2
    app.set_difficulty("dificil")
    assert game_driver.win_phase(1, misses=1).stars() == 2
    assert game_driver.win_phase(1, misses=4).stars() == 1


def test_fases_e_mundos_bloqueados(game_driver):
    app = game_driver.app
    save, profile = app.save, app.profile
    assert save.unlocked(profile, 1) is True
    assert save.unlocked(profile, 2) is False
    assert save.world_unlocked(profile, 2) is False
    game_driver.win_phase(1)
    assert save.unlocked(app.profile, 2) is True


def test_mundo_abaixo_da_meta_pede_para_jogar_de_novo(game_driver):
    app = game_driver.app
    app.set_difficulty("facil")
    game_driver.clear_world(1, misses=3)
    assert app.scene_name == "map"
    assert app.save.world_cleared(app.profile, 1) is False
    assert app.save.world_unlocked(app.profile, 2) is False
    assert app.scene.notice == app.ui_line("replay_world")


def test_mundo_na_meta_abre_transicao_portal_e_proximo_mundo(game_driver):
    app = game_driver.app
    app.set_difficulty("facil")
    game_driver.clear_world(1)
    assert app.scene_name == "story"
    assert 1 in app.story_state()["cleared"]
    game_driver.finish_story()
    assert app.scene_name == "map"
    assert app.scene.world == 2
    assert app.save.world_unlocked(app.profile, 2) is True
    assert 1 in app.story_state()["transitions_seen"]
    assert 2 in app.story_state()["arrivals_seen"]


def test_conclusao_do_mundo_final_dispara_encerramento_e_ranking(game_driver):
    app = game_driver.app
    app.save.clear_ranking()
    app.set_difficulty("facil")
    for world in range(1, WORLD_COUNT):
        app.mark_story("cleared", world)
    game_driver.clear_world(WORLD_COUNT)
    assert app.scene_name == "story"
    assert WORLD_COUNT in app.story_state()["cleared"]
    game_driver.finish_story()
    assert app.story_state()["ending_seen"] is True
    assert app.scene_name == "ranking"
    assert app.scene.mode == "entry"
    game_driver.step(InputState(chars="leo"), render=True)
    assert app.scene.mode == "board"
    assert any(row["initials"] == "LEO" for row in app.save.ranking_board())
    game_driver.step(InputState(confirm=True))
    assert app.scene_name == "map"
    assert app.scene.world == WORLD_COUNT
    assert app.scene.notice == app.ui_line("all_saved")


def test_mapa_nao_anda_para_fase_trancada(game_driver):
    app = game_driver.app
    app.goto("map", world=1)
    scene = app.scene
    assert scene.index == 0
    scene._move_to(1)
    assert scene.index == 0
    assert scene.notice_time > 0


def test_menu_cheats_desbloqueia_e_abre_final(game_driver):
    app = game_driver.app
    app.goto("title")
    game_driver.step(InputState(chars="zerar"))
    assert app.save.world_unlocked(app.profile, WORLD_COUNT) is True
    assert app.save.total_stars(app.profile) == WORLD_COUNT * SLOTS * 3

    game_driver.step(InputState(chars="final"))
    game_driver.step(frames=15)
    assert app.scene_name == "story"


def test_mapa_troca_de_mundo_so_se_aberto(game_driver):
    app = game_driver.app
    app.goto("map", world=1)
    game_driver.step(InputState(tab=1))
    assert app.scene.world == 1
    app.mark_story("cleared", 1)
    app.goto("map", world=1)
    game_driver.step(InputState(tab=1))
    assert app.scene.world == 2


def test_todas_as_cinquenta_fases_terminam_e_renderizam(game_driver):
    for world in range(1, WORLD_COUNT + 1):
        for slot in range(1, SLOTS + 1):
            phase = game_driver.win_phase(phase_id(world, slot), render=True)
            assert phase.victory is True


def test_pausa_comandos_globais_e_retorno_ao_mapa(game_driver):
    app = game_driver.app
    phase = game_driver.open_phase(4)

    # Comandos globais: conforto e telemetria.
    assert app.research is False
    game_driver.step(InputState(telemetry=True))
    assert app.research is True
    game_driver.step(InputState(telemetry=True))
    assert app.research is False

    before_comfort = app.settings.get("comfort", False)
    game_driver.step(InputState(comfort=True))
    assert app.settings["comfort"] is (not before_comfort)

    # Ciclo de pausa e saída para o mapa.
    game_driver.step(InputState(pause=True))
    assert phase.paused is True
    game_driver.step(InputState(back=True))
    assert phase.paused is False
    game_driver.step(InputState(pause=True))
    keys = [key for key, _label in phase.pause_menu.options]
    phase.pause_menu.index = keys.index("sair")
    game_driver.step(InputState(confirm=True))
    assert app.scene_name == "map"


def test_navegacao_e_desenho_de_todas_as_cenas_principais(game_driver):
    app = game_driver.app
    for name in ("title", "about", "settings", "progress", "map", "ranking"):
        app.goto(name)
        assert app.scene_name == name
        game_driver.step(render=True)
