"""Sinal discreto de internet para a TV Box, sem travar o jogo."""

from __future__ import annotations

import os
import socket
import threading
import time


class NetworkWatch:
    def __init__(self):
        self.online = False
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        if os.environ.get("LETRARIA_OFFLINE") == "1":
            return
        if os.environ.get("SDL_AUDIODRIVER") == "dummy":
            return
        self.online = probe_online(0.6)
        self._thread = threading.Thread(target=self._loop, name="letraria-rede", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.online = probe_online()
            self._stop.wait(8.0)

    def shutdown(self) -> None:
        self._stop.set()


def probe_online(timeout: float = 1.2) -> bool:
    if os.environ.get("LETRARIA_OFFLINE") == "1":
        return False
    for host, port in (("1.1.1.1", 443), ("8.8.8.8", 53)):
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            continue
    return False
