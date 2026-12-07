"""Compatibility-mode main page: drive the stock TFT objects."""

from __future__ import annotations

from typing import Dict

from ..moonraker.state import PrinterState
from ..panel.protocol import add, text
from ..panel.serial import Panel


class MainScreen:
    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.panel = panel
        self.state = state
        self._last: Dict[str, str] = {}

    def update(self) -> None:
        state = self.state
        self._set_text("extruder_temp", f"{_round(state.extruder.temperature)}/")
        self._set_text("hot_bed_temp", f"{_round(state.bed.temperature)}/")
        self._set_text("extru_target", str(_round(state.extruder.target)))
        self._set_text("bed_target", str(_round(state.bed.target)))

        if state.chamber is not None:
            self._set_text("chamber_temp", f"{_round(state.chamber.temperature)}/")
            self._set_text("chamber_target", str(_round(state.chamber.target)))

        self.panel.send(add("s0.id", "0", _graph_value(state.extruder.temperature)))
        self.panel.send(add("s0.id", "1", _graph_value(state.bed.temperature)))

    def _set_text(self, obj: str, value: str) -> None:
        if self._last.get(obj) == value:
            return
        if self.panel.send(text(obj, value)):
            self._last[obj] = value


def _round(value: float) -> int:
    return int(round(value))


def _graph_value(temperature: float) -> int:
    value = int(round((temperature + 15.0) * (255.0 / 315.0)))
    return max(0, min(255, value))
