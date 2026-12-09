"""Compatibility-mode fan/LED page."""

from __future__ import annotations

from typing import Dict

from ..compat.sv08max.objects import (
    FAN_LABEL,
    FAN_LIGHT_ICON,
    FAN_SPEED_BAR,
    FAN_SPEED_VALUE,
)
from ..moonraker.state import PrinterState
from ..panel.protocol import number, picture, raw, text
from ..panel.serial import Panel


def fan_label(name: str | None) -> str:
    if not name:
        return ""
    if name == "fan":
        return "Nozzle Fan"
    return name.removeprefix("fan_generic ")


class FanScreen:
    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.panel = panel
        self.state = state
        self._last_text: Dict[str, str] = {}
        self._last_values: Dict[str, int] = {}
        self._last_light = False

    def reset(self) -> None:
        self._last_text.clear()
        self._last_values.clear()
        self._last_light = not self.state.lights_on

    def fan_for_widget(self, widget: int) -> str | None:
        if 0 <= widget < len(self.state.fan_objects):
            return self.state.fan_objects[widget]
        return None

    def update(self) -> None:
        for index in range(4):
            obj = self.fan_for_widget(index)
            self._set_text(f"{FAN_LABEL}{index}", fan_label(obj))
            speed = self.state.fans.get(obj, 0.0) if obj else 0.0
            value = int(round(max(0.0, min(1.0, speed)) * 100))
            self._set_value(f"{FAN_SPEED_BAR}{index}", value)
            self._set_value(f"{FAN_SPEED_VALUE}{index}", value)
        self._set_light(self.state.lights_on)

    def _set_text(self, obj: str, value: str) -> None:
        if self._last_text.get(obj) == value:
            return
        if self.panel.send(text(obj, value)):
            self._last_text[obj] = value

    def _set_value(self, obj: str, value: int) -> None:
        if self._last_values.get(obj) == value:
            return
        if self.panel.send(number(obj, value)):
            self._last_values[obj] = value

    def _set_light(self, on: bool) -> None:
        if self._last_light == on:
            return
        picc, picc2 = (95, 98) if on else (98, 95)
        self.panel.send(picture(FAN_LIGHT_ICON, picc))
        self.panel.send(raw(f"{FAN_LIGHT_ICON}.picc2={picc2}"))
        self._last_light = on
