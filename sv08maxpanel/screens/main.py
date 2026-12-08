"""Compatibility-mode main page: drive the stock TFT objects."""

from __future__ import annotations

from typing import Dict, Tuple

from ..compat.sv08max.objects import (
    BED_TARGET,
    BED_TEMP,
    CHAMBER_TARGET,
    CHAMBER_TEMP,
    NOZZLE_TARGET,
    NOZZLE_TEMP,
    TEMP_GRAPH,
)
from ..config import UiConfig
from ..moonraker.state import Heater, PrinterState
from ..panel.protocol import add, text
from ..panel.protocol import color as color_cmd
from ..panel.serial import Panel
from ..theme import heat_color, pulse_color, target_color


class MainScreen:
    def __init__(
        self, panel: Panel, state: PrinterState, ui: UiConfig
    ) -> None:
        self.panel = panel
        self.state = state
        self.ui = ui
        self._last: Dict[str, str] = {}
        self._last_colors: Dict[str, int] = {}

    def reset(self) -> None:
        """Force all text/colour updates after the page is re-entered."""
        self._last.clear()
        self._last_colors.clear()

    def update(self) -> None:
        state = self.state
        self._set_heater(NOZZLE_TEMP, NOZZLE_TARGET, state.extruder)
        self._set_heater(BED_TEMP, BED_TARGET, state.bed)

        if state.chamber is not None:
            self._set_heater(
                CHAMBER_TEMP, CHAMBER_TARGET, state.chamber
            )
        else:
            self._set_text(CHAMBER_TEMP, "X/")
            self._set_text(CHAMBER_TARGET, "X")

        self.panel.send(add(TEMP_GRAPH, 0, _graph_value(state.extruder.temperature)))
        self.panel.send(add(TEMP_GRAPH, 1, _graph_value(state.bed.temperature)))

    def animate(self, now: float) -> None:
        self._animate_current(
            NOZZLE_TEMP,
            self.state.extruder,
            "extruder",
            self.ui.pulse_min_nozzle,
            (0.0, 300.0),
            now,
        )
        self._animate_current(
            BED_TEMP,
            self.state.bed,
            "bed",
            self.ui.pulse_min_bed,
            (0.0, 100.0),
            now,
        )
        if self.state.chamber is not None:
            self._animate_current(
                CHAMBER_TEMP,
                self.state.chamber,
                "chamber",
                self.ui.pulse_min_chamber,
                (0.0, 100.0),
                now,
            )

    def _animate_current(
        self,
        obj: str,
        heater: Heater,
        range_key: str,
        threshold: float,
        default_range: Tuple[float, float],
        now: float,
    ) -> None:
        temp_range = self.state.temp_ranges.get(range_key, default_range)
        if self.ui.pulse and heater.temperature >= threshold:
            phase = (now * self.ui.pulse_rate_hz) % 1.0
            color = pulse_color(
                heater.temperature,
                temp_range,
                phase,
                self.ui.pulse_amount,
            )
        else:
            color = heat_color(heater.temperature, temp_range)
        self._set_color(obj, color)

    def _set_heater(
        self,
        temp_obj: str,
        target_obj: str,
        heater: Heater,
    ) -> None:
        self._set_text(temp_obj, f"{_round(heater.temperature)}/")
        if heater.target > 0:
            power = int(round(max(0.0, min(1.0, heater.power)) * 100))
            target_text = f"{_round(heater.target)} {power}%"
        else:
            target_text = str(_round(heater.target))
        self._set_text(target_obj, target_text)
        self._set_color(
            target_obj, target_color(heater.temperature, heater.target)
        )

    def _set_text(self, obj: str, value: str) -> None:
        if self._last.get(obj) == value:
            return
        if self.panel.send(text(obj, value)):
            self._last[obj] = value

    def _set_color(self, obj: str, value: int) -> None:
        if self._last_colors.get(obj) == value:
            return
        if self.panel.send(color_cmd(obj, value)):
            self._last_colors[obj] = value


def _round(value: float) -> int:
    return int(round(value))


def _graph_value(temperature: float) -> int:
    value = int(round((temperature + 15.0) * (255.0 / 315.0)))
    return max(0, min(255, value))
