"""2. Testes Unitários (Lógica Pura) — Entrada, Física, Config, Widgets e Síntese."""

from __future__ import annotations

import numpy as np
import pygame
import pytest

from config import (
    FPS,
    FPS_TVBOX,
    active_palette,
    comfort_color,
    is_constrained,
    target_fps,
)
from core.audio_engine import SR, THEME_VOICES, THEMES, compose_track
from core.input_manager import InputManager, InputState, action_for_button
from graphics.look import HeroMotion
from ui.widgets import CardPicker, Menu, layout_cards

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("button", "expected"),
    [
        (0, "confirm"),
        (2, "confirm"),
        (9, "confirm"),
        (1, "back"),
        (6, "back"),
        (3, "hint"),
        (5, "hint"),
        (4, "listen"),
        (7, "pause"),
        (8, "pause"),
        (11, "up"),
        (12, "down"),
        (13, "left"),
        (14, "right"),
        (20, None),
    ],
)
def test_mapeamento_usb_do_controle(button: int, expected: str | None):
    assert action_for_button(button) == expected


def test_input_manager_eventos_de_teclado_mouse_e_controle(input_manager: InputManager):
    events = [
        pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RETURN}),
        pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_h}),
        pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_l}),
        pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_e}),
    ]
    state = input_manager.poll(events, 0.016)
    assert state.device == "teclado"
    assert state.confirm is True
    assert state.hint is True
    assert state.listen is True
    assert state.tab == 1

    mouse_state = input_manager.poll(
        [pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"button": 1, "pos": (320, 240)})],
        0.016,
    )
    assert mouse_state.device == "mouse"
    assert mouse_state.click is True
    assert mouse_state.mouse == (320, 240)
    assert "Mouse" in input_manager.control_caption()

    joy_state = input_manager.poll(
        [pygame.event.Event(pygame.JOYBUTTONDOWN, {"button": 0})],
        0.016,
    )
    assert joy_state.device == "controle"
    assert joy_state.confirm is True
    input_manager.joystick_name = "USB Gamepad"
    assert "A confirma" in input_manager.control_caption()


def test_hero_motion_respeita_limites_e_fisica_dos_cinco_mundos():
    bounds = pygame.Rect(60, 170, 1160, 420)
    for world in range(1, 6):
        motion = HeroMotion(world, 640, 380, bounds)
        # Em espaço aberto, acelerar à direita vira o personagem para a direita.
        for _ in range(4):
            motion.update(0.05, InputState(held_x=1.0))
        assert motion.facing == 1
        assert motion.moving is True

        # Mesmo em movimento prolongado, nunca ultrapassa os limites da arena.
        for _ in range(30):
            motion.update(0.05, InputState(held_x=1.0, held_y=-1.0))
        assert bounds.left <= motion.x <= bounds.right
        assert bounds.top <= motion.y <= bounds.bottom

    # No mundo 1 (chão firme), clique teletransporta imediatamente.
    land = HeroMotion(1, 100, 200, bounds)
    land.update(0.05, InputState(click=True, mouse=(500, 350)))
    assert (land.x, land.y) == (500.0, 350.0)

    # No mundo 3 (gelo), bater na borda quica invertendo a velocidade.
    ice = HeroMotion(3, bounds.right - 2, 300, bounds)
    ice.vx = 500.0
    ice.update(0.05, InputState())
    assert ice.x == bounds.right
    assert ice.vx < 0


def test_paleta_conforto_e_config_tvbox(monkeypatch: pytest.MonkeyPatch):
    normal = active_palette("natureza", comfort=False)
    calm = active_palette("natureza", comfort=True)
    assert normal["ink"] == calm["ink"]
    assert normal["sky_top"] != calm["sky_top"]
    assert comfort_color((0, 0, 0), 0.0) == (0, 0, 0)

    monkeypatch.setenv("LETRARIA_TVBOX", "1")
    assert is_constrained() is True
    assert target_fps() == FPS_TVBOX

    monkeypatch.delenv("LETRARIA_TVBOX", raising=False)
    monkeypatch.setattr("config.platform.machine", lambda: "x86_64")
    assert is_constrained() is False
    assert target_fps() == FPS


def test_widgets_menu_e_card_picker():
    menu = Menu([("a", "A"), ("b", "B"), ("c", "C")])
    bounds = pygame.Rect(100, 100, 300, 240)
    assert menu.handle(InputState(down=True), bounds) == "__nav__"
    assert menu.index == 1
    assert menu.handle(InputState(up=True), bounds) == "__nav__"
    assert menu.index == 0
    assert menu.handle(InputState(confirm=True), bounds) == "a"

    rects = menu.layout(bounds)
    assert menu.handle(InputState(click=True, mouse=rects[2].center), bounds) == "c"
    assert menu.index == 2

    picker = CardPicker()
    picker.rects = layout_cards(3, y=200)
    assert len(picker.rects) == 3
    assert picker.update(InputState(right=True), 3) == "__nav__"
    assert picker.focus == 1
    assert picker.update(InputState(confirm=True), 3) == 1
    assert picker.update(InputState(click=True, mouse=picker.rects[2].center), 3) == 2


def test_sintese_musical_gera_trilhas_unicas_e_distintas():
    kinds = [
        "portal", "river", "trail", "atelier", "bridge",
        "forge", "clearing", "station", "market", "castle",
    ]
    for kind in kinds:
        assert kind in THEMES
    voices = {THEME_VOICES[kind] for kind in kinds}
    assert len(voices) >= 5

    tracks = {kind: compose_track(kind, 0) for kind in kinds}
    assert len({track.tobytes() for track in tracks.values()}) == len(kinds)
    assert compose_track("portal", 0).tobytes() != compose_track("portal", 1).tobytes()
    assert compose_track("portal", 1).tobytes() != compose_track("portal", 2).tobytes()
    for kind, track in tracks.items():
        assert len(track) / SR > 30, kind

    def _spectrum(samples: np.ndarray) -> np.ndarray:
        clip = samples[: SR * 8]
        spec = np.abs(np.fft.rfft(clip * np.hanning(len(clip))))
        return spec / (float(spec.sum()) + 1e-9)

    def _cosine(left: np.ndarray, right: np.ndarray) -> float:
        size = min(len(left), len(right))
        a, b = left[:size], right[:size]
        return float(np.dot(a, b) / ((np.linalg.norm(a) * np.linalg.norm(b)) + 1e-9))

    specs = {kind: _spectrum(track) for kind, track in tracks.items()}
    unlike = (
        ("portal", "forge"),
        ("river", "castle"),
        ("station", "atelier"),
        ("market", "clearing"),
        ("bridge", "trail"),
    )
    for left, right in unlike:
        assert _cosine(specs[left], specs[right]) < 0.93, f"{left} parece {right}"
