"""3. Testes de Integração e Simulação — Persistência Local (SQLite) e Exportação."""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

import pytest

from config import SCHEMA_VERSION
from core.save_manager import SaveManager
from data.worlds import SLOTS, phase_id

pytestmark = pytest.mark.integration


def test_ciclo_completo_de_progresso_e_exportacao_anonimizada(save_manager: SaveManager):
    profile = save_manager.create_profile("Ana")
    assert save_manager.unlocked(profile, 1) is True
    assert save_manager.unlocked(profile, 2) is False

    save_manager.complete_phase(profile["id"], 1, 3, 1.0)
    save_manager.complete_phase(profile["id"], 1, 2, 0.75)  # melhor estrela é preservada
    save_manager.record_event(
        profile["id"],
        {
            "phase_id": 1,
            "skill": "vogais",
            "correct": True,
            "response_time": 2.5,
            "hints": 0,
            "support": 0,
            "mode": "adaptativo",
        },
    )

    loaded = save_manager.profile(profile["id"])
    assert save_manager.unlocked(loaded, 2) is True
    assert loaded["phases"][1]["stars"] == 3
    assert loaded["phases"][1]["attempts"] == 2
    assert loaded["skills"]["vogais"]["correct"] == 1

    paths = save_manager.export_summary(profile["id"])
    assert paths["json"].exists()
    assert paths["csv"].exists()

    json_text = paths["json"].read_text(encoding="utf-8")
    assert "Ana" not in json_text
    payload = json.loads(json_text)
    assert payload["fases"][0]["estrelas"] == 3
    assert payload["habilidades"][0]["habilidade"] == "vogais"

    with paths["csv"].open("r", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1
    assert rows[0]["habilidade"] == "vogais"
    assert rows[0]["acertos"] == "1"


def test_reinicio_do_perfil_demo_nao_apaga_outro_perfil(save_manager: SaveManager):
    demo = save_manager.ensure_demo()
    other = save_manager.create_profile("Visitante")
    save_manager.complete_phase(other["id"], 1, 2, 0.8)
    save_manager.complete_phase(demo["id"], 1, 3, 1.0)

    save_manager.ensure_demo()
    assert save_manager.profile(other["id"])["phases"][1]["stars"] == 2
    assert save_manager.profile(demo["id"])["phases"] == {}


def test_arquivo_danificado_faz_backup_e_recria_banco(tmp_path: Path):
    db_path = tmp_path / "progresso.sqlite3"
    db_path.write_text("isso nao e sqlite", encoding="utf-8")

    save = SaveManager(tmp_path)
    profile = save.create_profile("Novo")
    assert profile["nickname"] == "Novo"
    assert any(tmp_path.glob("*.bak-*"))


def test_versao_de_schema_futura_dispara_backup_e_recuperacao(tmp_path: Path):
    db_path = tmp_path / "progresso.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 99}")
    conn.commit()
    conn.close()

    save = SaveManager(tmp_path)
    profile = save.create_profile("Recuperado")
    assert profile["nickname"] == "Recuperado"
    assert any(tmp_path.glob("*.bak-*"))


def test_meta_de_estrelas_e_desbloqueio_de_mundo_no_save(save_manager: SaveManager):
    profile = save_manager.create_profile("Estrelas")
    for slot in range(1, SLOTS + 1):
        save_manager.complete_phase(profile["id"], phase_id(1, slot), 3, 1.0)

    loaded = save_manager.profile(profile["id"])
    assert save_manager.world_done(loaded, 1) is True
    assert save_manager.world_stars(loaded, 1) == 30
    assert save_manager.world_reached_goal(loaded, 1) is True
    assert save_manager.world_unlocked(loaded, 2) is False

    story = dict(loaded["story"])
    story["cleared"] = [1]
    save_manager.save_story(profile["id"], story)
    updated = save_manager.profile(profile["id"])
    assert save_manager.world_unlocked(updated, 2) is True
    assert save_manager.latest_world(updated) == 2


def test_ranking_persiste_ordena_e_zera(save_manager: SaveManager):
    profile = save_manager.create_profile("Campeao")
    save_manager.complete_phase(profile["id"], 1, 3, 1.0)
    save_manager.complete_phase(profile["id"], 2, 2, 0.8)
    loaded = save_manager.profile(profile["id"])
    assert save_manager.total_stars(loaded) == 5
    assert save_manager.adventure_seconds(loaded) >= 0

    save_manager.add_ranking("bob", 120, 400)
    save_manager.add_ranking("ana", 150, 500)
    save_manager.add_ranking("z!", 150, 320)

    board = save_manager.ranking_board()
    assert [(row["initials"], row["stars"], row["seconds"]) for row in board] == [
        ("ZAA", 150, 320),
        ("ANA", 150, 500),
        ("BOB", 120, 400),
    ]

    save_manager.clear_ranking()
    assert save_manager.ranking_board() == []
