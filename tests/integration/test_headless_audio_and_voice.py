"""3. Testes de Integração e Simulação — Áudio Headless, Reamostragem e Cache de Voz.

Valida o ciclo headless do AudioEngine (inicialização, música, efeitos, estado
busy, shutdown idempotente), reamostragem da narradora, saudações por horário
e invalidação/reaproveitamento do cache offline de voz.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from core import voice
from core.audio_engine import AudioEngine, _resample_playback
from data import speech as S

pytestmark = pytest.mark.integration


def test_audio_engine_ciclo_headless_e_shutdown_idempotente():
    engine = AudioEngine()
    assert engine.initialize() is True
    assert engine.available is True
    assert engine.busy is False
    engine.play_music("title")
    engine.play_sfx("select")
    engine.play_sfx("cheat")
    engine.update()
    engine.shutdown()
    assert engine.available is False
    assert engine._closed is True
    # Segundo shutdown não pode lançar exceção.
    engine.shutdown()


def test_resample_playback_ajusta_duracao_sem_alterar_dtype():
    mono = np.linspace(-1000, 1000, 1000, dtype=np.int16)
    faster = _resample_playback(mono, 2.0)
    slower = _resample_playback(mono, 0.5)
    same = _resample_playback(mono, 1.0)
    assert faster.dtype == mono.dtype
    assert slower.dtype == mono.dtype
    assert len(faster) == 500
    assert len(slower) == 2000
    assert np.array_equal(same, mono)

    stereo = np.column_stack([mono, -mono])
    stereo_fast = _resample_playback(stereo, 1.25)
    assert stereo_fast.shape == (800, 2)
    assert stereo_fast.dtype == stereo.dtype


def test_saudacoes_por_horario():
    assert S.leo_greeting(datetime(2026, 1, 1, 8, 0)) == S.GREETING_MORNING
    assert S.leo_greeting(datetime(2026, 1, 1, 14, 0)) == S.GREETING_AFTERNOON
    assert S.leo_greeting(datetime(2026, 1, 1, 20, 0)) == S.GREETING_EVENING
    assert S.leo_greeting(datetime(2026, 1, 1, 2, 0)) == S.GREETING_LATE


def test_cache_de_voz_invalida_versao_antiga_e_reaproveita_mp3(tmp_path: Path):
    root = tmp_path / "voice_cache"
    root.mkdir()
    stale_mp3 = root / "antigo.mp3"
    stale_mp3.write_bytes(b"0" * 256)
    (root / "voz.txt").write_text("stamp-antigo\n", encoding="utf-8")

    # Garante que prepare_cache avalie a pasta temporária do zero.
    voice._PREPARED.discard(str(root.resolve()))
    prepared = voice.prepare_cache(root)
    assert prepared == root
    assert not stale_mp3.exists()
    assert (root / "voz.txt").read_text(encoding="utf-8").strip() == voice.STAMP

    target = voice.cache_path(root, "Olá, Leo!", "leo")
    assert voice.is_cached(root, "Olá, Leo!", "leo") is False
    target.write_bytes(b"ID3" + b"\x00" * 128)
    assert voice.is_cached(root, "Olá, Leo!", "leo") is True
