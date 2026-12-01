"""3. Testes de Integração e Simulação (Headless Server/Client) — Rede, Áudio e Cache de Voz.

Simula comunicação real cliente/servidor via socket TCP loopback local para
validar NetworkWatch/probe_online sem depender da internet externa, além da
integração headless do AudioEngine com o cache de voz.
"""

from __future__ import annotations

import socket
import time
from pathlib import Path

import pytest

from core import network as net
from core import voice
from core.audio_engine import AudioEngine

pytestmark = pytest.mark.integration


def _unused_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_probe_online_conecta_em_servidor_tcp_headless(local_tcp_server, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("LETRARIA_OFFLINE", raising=False)
    real_connect = socket.create_connection

    def _redirect(_address, timeout=1.2):
        return real_connect((local_tcp_server["host"], local_tcp_server["port"]), timeout=timeout)

    monkeypatch.setattr(net.socket, "create_connection", _redirect)
    assert net.probe_online(timeout=0.5) is True
    # Aguarda brevemente o servidor registrar a conexão aceita.
    deadline = time.monotonic() + 1.0
    while not local_tcp_server["accepted"] and time.monotonic() < deadline:
        time.sleep(0.01)
    assert len(local_tcp_server["accepted"]) >= 1


def test_probe_online_retorna_false_quando_servidor_recusa(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("LETRARIA_OFFLINE", raising=False)
    closed_port = _unused_loopback_port()
    real_connect = socket.create_connection

    def _redirect(_address, timeout=0.3):
        return real_connect(("127.0.0.1", closed_port), timeout=timeout)

    monkeypatch.setattr(net.socket, "create_connection", _redirect)
    assert net.probe_online(timeout=0.3) is False


def test_probe_online_respeita_letraria_offline(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("LETRARIA_OFFLINE", "1")
    called = False

    def _fail_if_called(*_args, **_kwargs):
        nonlocal called
        called = True
        raise AssertionError("Não deveria abrir socket em modo LETRARIA_OFFLINE=1")

    monkeypatch.setattr(net.socket, "create_connection", _fail_if_called)
    assert net.probe_online(timeout=0.2) is False
    assert called is False


def test_network_watch_monitora_servidor_headless_e_encerra_limpo(
    local_tcp_server, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("LETRARIA_OFFLINE", raising=False)
    monkeypatch.setenv("SDL_AUDIODRIVER", "pulse")
    real_connect = socket.create_connection

    def _redirect(_address, timeout=0.6):
        return real_connect((local_tcp_server["host"], local_tcp_server["port"]), timeout=timeout)

    monkeypatch.setattr(net.socket, "create_connection", _redirect)

    watch = net.NetworkWatch()
    try:
        assert watch.online is True
        assert watch._thread is not None
        assert watch._thread.is_alive() is True
    finally:
        watch.shutdown()
        if watch._thread is not None:
            watch._thread.join(timeout=1.0)
    assert watch._thread is not None and not watch._thread.is_alive()


def test_audio_engine_ciclo_headless_e_shutdown_idempotente():
    engine = AudioEngine()
    assert engine.initialize() is True
    assert engine.available is True
    engine.play_music("title")
    engine.play_sfx("select")
    engine.update()
    engine.shutdown()
    assert engine.available is False
    assert engine._closed is True
    # Segundo shutdown não pode lançar exceção.
    engine.shutdown()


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
