"""2. Testes Unitários (Lógica Pura) — Mundos, Gerador de Desafios e Fonética."""

from __future__ import annotations

import re

import pytest

from data import speech as S
from data.pedagogical_db import mouth_for, say_letter, say_syllable, words_for_level
from data.worlds import (
    SLOTS,
    STAR_GOAL,
    WORLD_COUNT,
    WORLDS,
    WorldGenerator,
    all_phase_ids,
    phase_id,
    phase_info,
    split_phase,
)

pytestmark = pytest.mark.unit

ANSWER_KINDS = ("carry", "bubbles", "pick")
LONE_CAPITAL = re.compile(r"\s[AEIOU](?:[\s.,!?:]|$)")


def _iter_challenges(world: int, seed: int, support: int):
    generator = WorldGenerator(world, seed=seed, support=support)
    for slot in range(1, SLOTS):
        for index in range(4):
            yield slot, generator.make(slot, index)
    for index, kind in enumerate(generator.portal_plan(4)):
        yield SLOTS, generator.portal(index, kind)


def test_estrutura_cinco_mundos_de_dez_fases():
    assert WORLD_COUNT == 5
    assert SLOTS == 10
    assert len(all_phase_ids()) == 50
    assert split_phase(phase_id(3, 7)) == (3, 7)
    assert [WORLDS[w]["skill"] for w in range(1, 6)] == [
        "vogais",
        "consoantes",
        "silabas",
        "palavras",
        "frases",
    ]
    assert STAR_GOAL == {"facil": 26, "intermediario": 28, "dificil": 30}


def test_phase_info_mapeia_metadados_de_todas_as_fases():
    for pid in all_phase_ids():
        world, slot = split_phase(pid)
        info = phase_info(pid)
        assert info["id"] == pid
        assert info["world"] == world
        assert info["slot"] == slot
        assert info["background"] == f"bg_{world}_{slot}"
        assert info["music"] == f"world{world}"
        assert info["skill"] == WORLDS[world]["skill"]


@pytest.mark.parametrize("world", range(1, WORLD_COUNT + 1))
@pytest.mark.parametrize("support", (0, 2, 4))
def test_gerador_cobre_todos_os_mundos_e_niveis_de_apoio(world: int, support: int):
    for seed in range(6):
        for slot, item in _iter_challenges(world, seed, support):
            assert item["spoken"], f"Fala vazia em mundo {world}, slot {slot}, seed {seed}"
            assert item["world"] == world
            if item["kind"] in ANSWER_KINDS and "cards" in item:
                ids = [card["id"] for card in item["cards"]]
                assert ids.count(item["answer"]) == 1


def test_semente_reproduz_desafios_identicos():
    first = WorldGenerator(2, seed=99, support=1).make(3)
    second = WorldGenerator(2, seed=99, support=1).make(3)
    assert first == second


def test_aleatoriedade_varia_as_rodadas():
    answers = {
        str(WorldGenerator(1, seed=seed, support=0).make(1)["answer"])
        for seed in range(20)
    }
    assert len(answers) >= 3


@pytest.mark.parametrize("world", range(1, WORLD_COUNT + 1))
def test_unidade_pedida_fica_sozinha_no_trecho(world: int):
    """Nada de 'a letra E' emendado: o nome da unidade sai num trecho próprio."""
    for seed in range(4):
        for slot, item in _iter_challenges(world, seed, 2):
            for text in (item["spoken"], item.get("hint_spoken") or ""):
                for part in S.segments(text):
                    assert LONE_CAPITAL.search(part) is None, (
                        f"Vogal isolada colada no texto em mundo {world} slot {slot}: {part!r}"
                    )


def test_regras_foneticas_de_fala_e_silabas():
    assert S.letter("E") == "é."
    assert S.letter("A") == "á."
    assert S.letter("Á") == "á."
    assert say_letter("O") == "ó"
    assert say_syllable("BA") == "bá"
    assert say_syllable("DO") == "dó"
    assert S.segments(S.say(S.TRACE_VOWEL, S.letter("E"))) == [S.TRACE_VOWEL, "é."]
    assert S.tile("O") == "u."
    assert S.tile("E") == "i."
    assert S.tile("CASA") == "casa."
    assert S.encounter("AI") == "ai."


def test_mouth_for_e_words_for_level():
    assert mouth_for("A") == "OPEN_WIDE"
    assert mouth_for("b") == "BILABIAL"
    assert mouth_for("desconhecido") == "OPEN_WIDE"
    level1 = words_for_level(1)
    level3 = words_for_level(3)
    assert level1
    assert len(level3) >= len(level1)
    assert all(item["level"] <= 1 for item in level1)
