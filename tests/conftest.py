"""Cama de testes headless (pytest) para o Letraria.

Configura drivers dummy do SDL antes de qualquer import do pygame, fornece
fixtures isoladas (dados, áudio, tela headless, servidor TCP local e driver
de simulação) e aplica marcadores automáticos por categoria de diretório.
"""

from __future__ import annotations

import os
import socket
import threading
from pathlib import Path
from tempfile import TemporaryDirectory

# Drivers headless garantidos antes de qualquer import do pygame.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("LETRARIA_OFFLINE", "1")

import pygame
import pytest

from config import HEIGHT, WIDTH
from core.app import GameApp
from core.input_manager import InputManager, InputState
from core.save_manager import SaveManager
from data.worlds import SLOTS, phase_id

CATEGORY_MARKERS = ("smoke", "unit", "integration", "assets")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Garante o marcador de categoria conforme a pasta do arquivo de teste."""
    for item in items:
        parts = Path(str(item.fspath)).parts
        for category in CATEGORY_MARKERS:
            if category in parts:
                item.add_marker(getattr(pytest.mark, category))
                break


class HeadlessDriver:
    """Controlador de simulação headless para dirigir cenas e entradas no GameApp."""

    def __init__(self, app: GameApp):
        self.app = app

    def step(
        self,
        inp: InputState | None = None,
        frames: int = 1,
        dt: float = 0.05,
        render: bool = False,
    ) -> None:
        for _ in range(frames):
            self.app.tick += dt
            self.app.input_state = inp or InputState()
            self.app.scene.update(dt, self.app.input_state)
            if render:
                self.app.scene.draw(self.app.screen)
                pygame.display.flip()

    def finish_story(self, limit: int = 400) -> None:
        start = self.app.scene
        for _ in range(limit):
            if self.app.scene_name not in ("story", "portal"):
                return
            self.step(InputState(confirm=True))
            self.step(frames=3)
            if self.app.scene_name == "portal":
                self.app.scene.time = self.app.scene.LENGTH
        pytest.fail(f"História presa em {self.app.scene_name!r} (início {start})")

    def open_phase(self, pid: int):
        self.app.goto("phase", phase_id=pid)
        return self.app.scene

    def win_phase(self, pid: int, misses: int = 0, render: bool = False):
        phase = self.open_phase(pid)
        for _ in range(misses):
            phase.miss()
        guard = 0
        while not phase.victory and guard < 20:
            phase.debug_solve()
            self.step(render=render)
            guard += 1
        assert phase.victory, f"Fase {pid} não concluiu após {guard} passos."
        return phase

    def clear_world(self, world: int, misses: int = 0) -> None:
        for slot in range(1, SLOTS + 1):
            self.win_phase(phase_id(world, slot), misses=misses)
        self.app.show_results(self.app.scene._payload())
        self.app.after_results()


@pytest.fixture(scope="session")
def pygame_headless():
    """Inicializa pygame com vídeo dummy para testes de renderização e mídia."""
    if not pygame.get_init():
        pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED)
    yield pygame


@pytest.fixture
def headless_surface(pygame_headless) -> pygame.Surface:
    """Superfície offscreen limpa na resolução padrão do jogo."""
    return pygame.Surface((WIDTH, HEIGHT))


@pytest.fixture
def temp_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isola LETRARIA_DATA_DIR em pasta temporária por teste."""
    data_dir = tmp_path / "letraria_data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("LETRARIA_DATA_DIR", str(data_dir))
    return data_dir


@pytest.fixture
def save_manager(tmp_path: Path) -> SaveManager:
    """Instância limpa do SaveManager em SQLite temporário."""
    return SaveManager(tmp_path / "save")


@pytest.fixture
def input_manager(pygame_headless) -> InputManager:
    """InputManager headless sem joysticks físicos."""
    manager = InputManager()
    manager.joysticks = []
    return manager


@pytest.fixture
def make_headless_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Fábrica de GameApp headless completamente isolado com teardown seguro."""
    created: list[GameApp] = []

    def _factory(seed: int | None = 42, narration: bool = False) -> GameApp:
        data_dir = tmp_path / f"app_{len(created)}"
        data_dir.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv("LETRARIA_DATA_DIR", str(data_dir))
        if seed is not None:
            monkeypatch.setenv("LETRARIA_SEED", str(seed))
        else:
            monkeypatch.delenv("LETRARIA_SEED", raising=False)
        app = GameApp()
        app.settings["narration"] = narration
        app.audio.narration = narration
        created.append(app)
        return app

    yield _factory

    for app in created:
        app.network.shutdown()
        app.audio.shutdown()


@pytest.fixture(scope="module")
def shared_headless_app():
    """GameApp compartilhado no módulo para simulações rápidas e estáveis."""
    temp_dir = TemporaryDirectory(prefix="letraria_headless_")
    prev_data = os.environ.get("LETRARIA_DATA_DIR")
    os.environ["LETRARIA_DATA_DIR"] = temp_dir.name
    app = GameApp()
    app.settings["narration"] = False
    app.audio.narration = False
    try:
        yield app
    finally:
        app.network.shutdown()
        app.audio.shutdown()
        if prev_data is None:
            os.environ.pop("LETRARIA_DATA_DIR", None)
        else:
            os.environ["LETRARIA_DATA_DIR"] = prev_data
        temp_dir.cleanup()


@pytest.fixture
def game_driver(shared_headless_app: GameApp) -> HeadlessDriver:
    """Driver headless com novo perfil limpo antes de cada simulação."""
    shared_headless_app.new_profile("facil")
    shared_headless_app.settings["narration"] = False
    shared_headless_app.audio.narration = False
    return HeadlessDriver(shared_headless_app)


@pytest.fixture
def local_tcp_server():
    """Servidor TCP loopback efêmero para simular conectividade server/client."""
    stop_event = threading.Event()
    accepted: list[tuple[str, int]] = []
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(8)
    server.settimeout(0.1)
    host, port = server.getsockname()

    def _serve() -> None:
        while not stop_event.is_set():
            try:
                conn, addr = server.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            accepted.append(addr)
            conn.close()

    thread = threading.Thread(target=_serve, name="test-tcp-server", daemon=True)
    thread.start()
    try:
        yield {"host": host, "port": port, "accepted": accepted}
    finally:
        stop_event.set()
        server.close()
        thread.join(timeout=1.0)
