"""2. Testes Unitários (Lógica Pura) — Motor Adaptativo."""

from __future__ import annotations

import pytest

from core.adaptive_engine import AdaptiveEngine, normalize_difficulty

pytestmark = pytest.mark.unit


def test_facil_comeca_com_apoio_e_nunca_zera():
    engine = AdaptiveEngine("facil")
    assert engine.support == 2
    for _ in range(12):
        engine.record("vogais", True, response_time=1, hints=0)
    assert engine.support >= 1


def test_sobe_depois_de_erros():
    engine = AdaptiveEngine("facil")
    before = engine.support
    engine.record("vogais", False, response_time=2)
    engine.record("vogais", False, response_time=2)
    assert engine.support > before


def test_tempo_sozinho_nao_aumenta_apoio():
    engine = AdaptiveEngine("facil")
    before = engine.support
    engine.record("vogais", True, response_time=30)
    assert engine.support == before


def test_tempo_lento_com_erro_sobe_apoio():
    engine = AdaptiveEngine("facil")
    before = engine.support
    engine.record("vogais", False, response_time=15)
    assert engine.support == before + 1


def test_desce_depois_de_acertos_consistentes():
    engine = AdaptiveEngine("facil")
    engine.support = 3
    for _ in range(4):
        engine.record("silabas", True, response_time=3, hints=0)
    assert engine.support < 3


def test_intermediario_limita_apoio_e_dicas():
    engine = AdaptiveEngine("intermediario")
    for _ in range(5):
        engine.record("palavras", False, response_time=2)
    engine.note_help("palavras")
    assert engine.support <= 1
    assert engine.hints_per_round() == 1


def test_dificil_sem_apoio_e_sem_dicas():
    engine = AdaptiveEngine("dificil")
    for _ in range(5):
        engine.record("frases", False, response_time=2)
    engine.note_help("frases")
    assert engine.support == 0
    assert engine.hints_per_round() == 0


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("facil", "facil"),
        ("intermediario", "intermediario"),
        ("dificil", "dificil"),
        ("guiado", "facil"),
        ("adaptativo", "facil"),
        ("autonomo", "intermediario"),
        ("qualquer", "facil"),
        (None, "facil"),
        ("", "facil"),
    ],
)
def test_modos_antigos_e_invalidos_viram_dificuldades(raw, expected):
    assert normalize_difficulty(raw) == expected


def test_restaura_estado_e_snapshot():
    engine = AdaptiveEngine("facil")
    engine.record("vogais", False)
    engine.record("vogais", False)
    other = AdaptiveEngine("facil")
    other.restore(engine.snapshot())
    assert other.support == engine.support
    assert other.mastery("vogais") == engine.mastery("vogais")


def test_mastery_weak_skills_e_niveis_de_ajuda():
    engine = AdaptiveEngine("facil")
    assert engine.mastery("habilidade_nova") == pytest.approx(0.45)

    for _ in range(4):
        engine.record("vogais", True, hints=0)
    for _ in range(4):
        engine.record("frases", False, hints=1)

    assert engine.mastery("vogais") > engine.mastery("frases")
    assert engine.weak_skills(limit=1)[0] == "frases"
    assert set(engine.mastery_map()) >= {"vogais", "consoantes", "silabas", "palavras", "frases"}

    engine.support = 1
    assert (engine.highlight(), engine.show_arrow(), engine.simplify(), engine.demonstrate()) == (
        True,
        False,
        False,
        False,
    )
    engine.support = 4
    assert (engine.highlight(), engine.show_arrow(), engine.simplify(), engine.demonstrate()) == (
        True,
        True,
        True,
        True,
    )


def test_set_mode_restringe_suporte_ao_novo_teto():
    engine = AdaptiveEngine("facil")
    engine.support = 4
    engine.set_mode("intermediario")
    assert engine.support == 1
    engine.set_mode("dificil")
    assert engine.support == 0
