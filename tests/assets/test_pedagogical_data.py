"""4. Validação de Assets e Integridade de Dados — Bancos Pedagógicos e JSONs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.voice import STORY_PATH, load_story
from data.pedagogical_db import (
    CONSONANTS,
    DOT_PATH,
    LETTER_PATHS,
    RHYME_PAIRS,
    RULES_PATH,
    SENTENCES,
    VOWELS,
    WORDS,
    validate_content,
)
from graphics.icons import icon_keys

pytestmark = pytest.mark.assets

ROOT = Path(__file__).resolve().parents[2]
CONTENT_DIR = ROOT / "content"


def test_banco_pedagogico_e_valido():
    assert len(WORDS) >= 60
    assert len(SENTENCES) >= 25
    assert validate_content(icon_keys()) == []


def test_tracos_das_letras_e_ponto_final_sao_validos():
    expected_letters = set(VOWELS) | set(CONSONANTS)
    assert expected_letters <= set(LETTER_PATHS)
    for letter in ("A", "E"):
        assert len(LETTER_PATHS[letter]) >= 3

    for letter, strokes in LETTER_PATHS.items():
        assert strokes, f"Letra {letter} sem traços"
        for stroke in strokes:
            assert len(stroke) >= 2, f"Traço curto demais na letra {letter}"
            for x, y in stroke:
                assert 0 <= x <= 100 and 0 <= y <= 100, f"Ponto fora da grade em {letter}: {(x, y)}"

    # O precisa fechar o ciclo até o primeiro ponto.
    oval = LETTER_PATHS["O"][0]
    assert oval[0] == oval[-1]
    assert DOT_PATH and len(DOT_PATH[0]) >= 2


def test_activity_rules_json_tem_campos_obrigatorios():
    assert RULES_PATH.exists()
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    for key in (
        "window",
        "errors_to_raise",
        "corrects_to_lower",
        "slow_seconds",
        "slow_only_with_error",
        "support_max",
        "alt_counts",
        "hint_messages",
    ):
        assert key in rules, f"Campo ausente em activity_rules.json: {key}"
    assert rules["window"] >= 1
    assert rules["errors_to_raise"] >= 1
    assert rules["corrects_to_lower"] >= 1


def test_word_bank_json_sincronizado_e_integro():
    path = CONTENT_DIR / "word_bank.json"
    assert path.exists()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert set(payload) >= {"words", "rhymes", "sentences"}
    assert len(payload["words"]) >= 60
    assert len(payload["sentences"]) >= 25
    assert len(payload["rhymes"]) >= 1
    json_word_ids = {item["id"] for item in payload["words"]}
    py_word_ids = {item["id"] for item in WORDS}
    assert json_word_ids == py_word_ids
    assert len(payload["sentences"]) == len(SENTENCES)
    assert len(payload["rhymes"]) == len(RHYME_PAIRS)


def test_world_01_json_valido():
    path = CONTENT_DIR / "worlds" / "world_01.json"
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["id"] == "vale"
    assert len(data["phases"]) == 10
    assert [p["id"] for p in data["phases"]] == list(range(1, 11))


def test_story_json_completo_e_estruturado():
    assert STORY_PATH.exists()
    story = load_story()
    assert story, "story.json vazio ou inválido"
    assert len(story["prologue"]) >= 6
    speakers = {panel.get("who") for panel in story["prologue"]}
    assert {"leo", "papaletras"} <= speakers
    assert not any(panel.get("choices") for panel in story["prologue"])
    assert not any(panel.get("who") == "jogador" for panel in story["prologue"])
    assert sorted(story["transitions"]) == ["1", "2", "3", "4"]
    for data in story["transitions"].values():
        assert any(panel.get("who") == "leo" for panel in data["panels"])
        assert not any(panel.get("choices") for panel in data["panels"])
    assert story["ending"]
    assert set(story["ui"]) >= {
        "welcome",
        "welcome_morning",
        "welcome_afternoon",
        "welcome_evening",
        "welcome_late",
        "choose_difficulty",
        "choose_play",
        "world_locked",
        "phase_locked",
        "replay_world",
        "world_ready",
        "all_saved",
    }
