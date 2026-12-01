"""Teclado, mouse e joystick USB com detecção do dispositivo ativo."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from config import DEADZONE, NAV_REPEAT_DELAY, NAV_REPEAT_RATE

CONFIRM_KEYS = {pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER}
HINT_KEYS = {pygame.K_h, pygame.K_F1}
LISTEN_KEYS = {pygame.K_l}
TAB_KEYS = {pygame.K_q: -1, pygame.K_PAGEUP: -1, pygame.K_e: 1, pygame.K_PAGEDOWN: 1}
PAUSE_KEYS = {pygame.K_ESCAPE, pygame.K_BACKSPACE}
FULLSCREEN_KEYS = {pygame.K_F11}
TELEMETRY_KEYS = {pygame.K_F9}
COMFORT_KEYS = {pygame.K_F10}

# Mapeamento USB comum (Xbox, Android, clones SNES):
# 0=A/cruz, 1=B/círculo, 2=X/quadrado, 3=Y/triângulo,
# 4=LB, 5=RB, 6=Select/Back, 7=Start, 9=A extra,
# 11–14=D-pad quando o aparelho não expõe hat.
CONFIRM_BUTTONS = {0, 2, 9}
BACK_BUTTONS = {1, 6}
PAUSE_BUTTONS = {7, 8}
HINT_BUTTONS = {3, 5}
LISTEN_BUTTONS = {4}
DPAD_BUTTONS = {11: (0, -1), 12: (0, 1), 13: (-1, 0), 14: (1, 0)}


def action_for_button(button: int) -> str | None:
    if button in CONFIRM_BUTTONS:
        return "confirm"
    if button in BACK_BUTTONS:
        return "back"
    if button in PAUSE_BUTTONS:
        return "pause"
    if button in HINT_BUTTONS:
        return "hint"
    if button in LISTEN_BUTTONS:
        return "listen"
    if button in DPAD_BUTTONS:
        dx, dy = DPAD_BUTTONS[button]
        if dy < 0:
            return "up"
        if dy > 0:
            return "down"
        if dx < 0:
            return "left"
        if dx > 0:
            return "right"
    return None


@dataclass
class InputState:
    held_x: float = 0.0
    held_y: float = 0.0
    left: bool = False
    right: bool = False
    up: bool = False
    down: bool = False
    confirm: bool = False
    confirm_held: bool = False
    back: bool = False
    hint: bool = False
    listen: bool = False
    tab: int = 0
    pause: bool = False
    fullscreen: bool = False
    telemetry: bool = False
    comfort: bool = False
    click: bool = False
    mouse: tuple[int, int] = (0, 0)
    pointer: tuple[float, float] = (640, 360)
    device: str = "teclado"
    joystick_name: str = ""


class InputManager:
    def __init__(self):
        self.joysticks: list[pygame.joystick.Joystick] = []
        self.device = "teclado"
        self.joystick_name = ""
        self.pointer = [640.0, 360.0]
        self._nav_hold = 0.0
        self._nav_dir = (0, 0)
        self.available = True
        self.refresh_joysticks()

    def refresh_joysticks(self) -> None:
        self.joysticks = []
        try:
            if not pygame.get_init():
                return
            if not pygame.joystick.get_init():
                pygame.joystick.init()
            for index in range(pygame.joystick.get_count()):
                joy = pygame.joystick.Joystick(index)
                joy.init()
                self.joysticks.append(joy)
            if self.joysticks and self.device != "controle":
                self.joystick_name = self.joysticks[0].get_name()
            self.available = True
        except pygame.error:
            self.joysticks = []
            self.available = False

    def _read_stick(self, joy) -> tuple[float, float, int, int]:
        axis_x = 0.0
        axis_y = 0.0
        hat_x = 0
        hat_y = 0
        try:
            if joy.get_numaxes() >= 1:
                raw_x = joy.get_axis(0)
                if abs(raw_x) > DEADZONE:
                    axis_x = raw_x
            if joy.get_numaxes() >= 2:
                raw_y = joy.get_axis(1)
                if abs(raw_y) > DEADZONE:
                    axis_y = raw_y
            if joy.get_numhats():
                hat_x, hat_y_raw = joy.get_hat(0)
                hat_y = -hat_y_raw
            count = joy.get_numbuttons()
            for button, (dx, dy) in DPAD_BUTTONS.items():
                if button < count and joy.get_button(button):
                    if dx:
                        hat_x = dx
                    if dy:
                        hat_y = dy
        except pygame.error:
            pass
        return axis_x, axis_y, hat_x, hat_y

    def poll(self, events: list, dt: float = 0.016) -> InputState:
        state = InputState(device=self.device, joystick_name=self.joystick_name)
        keys = pygame.key.get_pressed() if pygame.get_init() else []
        keyboard_x = 0.0
        keyboard_y = 0.0
        if keys:
            if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                keyboard_x -= 1
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                keyboard_x += 1
            if keys[pygame.K_UP] or keys[pygame.K_w]:
                keyboard_y -= 1
            if keys[pygame.K_DOWN] or keys[pygame.K_s]:
                keyboard_y += 1
            state.confirm_held = bool(keys[pygame.K_RETURN] or keys[pygame.K_SPACE])

        axis_x = 0.0
        axis_y = 0.0
        hat_x = 0
        hat_y = 0
        joy_confirm = False
        for joy in list(self.joysticks):
            try:
                jx, jy, hx, hy = self._read_stick(joy)
                if abs(jx) > abs(axis_x):
                    axis_x = jx
                if abs(jy) > abs(axis_y):
                    axis_y = jy
                if hx:
                    hat_x = hx
                if hy:
                    hat_y = hy
                for button in range(min(joy.get_numbuttons(), 16)):
                    if joy.get_button(button) and action_for_button(button) == "confirm":
                        joy_confirm = True
                        break
            except pygame.error:
                continue

        state.held_x = axis_x or float(hat_x) or keyboard_x
        state.held_y = axis_y or float(hat_y) or keyboard_y
        if abs(state.held_x) < 0.2:
            state.held_x = 0.0
        if abs(state.held_y) < 0.2:
            state.held_y = 0.0

        digital_x = 0
        digital_y = 0
        if state.held_x < -DEADZONE or hat_x < 0 or keyboard_x < 0:
            digital_x = -1
        elif state.held_x > DEADZONE or hat_x > 0 or keyboard_x > 0:
            digital_x = 1
        if state.held_y < -DEADZONE or hat_y < 0 or keyboard_y < 0:
            digital_y = -1
        elif state.held_y > DEADZONE or hat_y > 0 or keyboard_y > 0:
            digital_y = 1

        if (digital_x, digital_y) != (0, 0):
            if (digital_x, digital_y) != self._nav_dir:
                self._nav_dir = (digital_x, digital_y)
                self._nav_hold = 0.0
                state.left = digital_x < 0
                state.right = digital_x > 0
                state.up = digital_y < 0
                state.down = digital_y > 0
            else:
                self._nav_hold += dt
                if self._nav_hold >= NAV_REPEAT_DELAY:
                    self._nav_hold = NAV_REPEAT_DELAY - NAV_REPEAT_RATE
                    state.left = digital_x < 0
                    state.right = digital_x > 0
                    state.up = digital_y < 0
                    state.down = digital_y > 0
        else:
            self._nav_dir = (0, 0)
            self._nav_hold = 0.0

        for event in events:
            if event.type == pygame.JOYDEVICEADDED or event.type == pygame.JOYDEVICEREMOVED:
                self.refresh_joysticks()
                if self.joysticks:
                    self.device = "controle"
                    self.joystick_name = self.joysticks[0].get_name()
                else:
                    self.joystick_name = ""
                    if self.device == "controle":
                        self.device = "teclado"
            elif event.type == pygame.KEYDOWN:
                self.device = "teclado"
                if event.key in CONFIRM_KEYS:
                    state.confirm = True
                elif event.key in HINT_KEYS:
                    state.hint = True
                elif event.key in LISTEN_KEYS:
                    state.listen = True
                elif event.key in TAB_KEYS:
                    state.tab = TAB_KEYS[event.key]
                elif event.key in PAUSE_KEYS:
                    state.pause = True
                    state.back = True
                elif event.key in FULLSCREEN_KEYS:
                    state.fullscreen = True
                elif event.key in TELEMETRY_KEYS:
                    state.telemetry = True
                elif event.key in COMFORT_KEYS:
                    state.comfort = True
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.device = "mouse"
                state.click = True
                state.mouse = event.pos
                self.pointer = [float(event.pos[0]), float(event.pos[1])]
            elif event.type == pygame.MOUSEMOTION:
                if event.rel != (0, 0):
                    self.device = "mouse"
                state.mouse = event.pos
                self.pointer = [float(event.pos[0]), float(event.pos[1])]
            elif event.type == pygame.JOYBUTTONDOWN:
                self.device = "controle"
                if self.joysticks:
                    self.joystick_name = self.joysticks[0].get_name()
                action = action_for_button(event.button)
                if action == "confirm":
                    state.confirm = True
                elif action == "back":
                    state.back = True
                    state.pause = True
                elif action == "pause":
                    state.pause = True
                    state.back = True
                elif action == "hint":
                    state.hint = True
                elif action == "listen":
                    state.listen = True
                elif action == "up":
                    state.up = True
                elif action == "down":
                    state.down = True
                elif action == "left":
                    state.left = True
                elif action == "right":
                    state.right = True
            elif event.type in {pygame.JOYAXISMOTION, pygame.JOYHATMOTION}:
                self.device = "controle"

        state.confirm_held = state.confirm_held or joy_confirm
        if self.device != "mouse":
            speed = 640.0
            self.pointer[0] = min(1270.0, max(10.0, self.pointer[0] + state.held_x * speed * dt))
            self.pointer[1] = min(710.0, max(10.0, self.pointer[1] + state.held_y * speed * dt))
        state.pointer = (self.pointer[0], self.pointer[1])
        state.mouse = (int(state.mouse[0] or self.pointer[0]), int(state.mouse[1] or self.pointer[1]))
        state.device = self.device
        state.joystick_name = self.joystick_name
        return state

    def control_caption(self) -> str:
        if self.device == "controle":
            name = self.joystick_name or "controle USB"
            return f"{name}: direcional move   A confirma   Y ajuda   LB ouve   B pausa"
        if self.device == "mouse":
            return "Mouse aponta   Clique confirma   H dica   Esc pausa"
        return "Setas movem   Enter confirma   H dica   Esc pausa"
