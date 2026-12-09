"""Compatibility-mode main page: drive the stock TFT objects."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from ..compat.sv08max.objects import (
    BED_TARGET,
    BED_TEMP,
    CHAMBER_TARGET,
    CHAMBER_TEMP,
    KEYPAD_LABEL,
    KEYPAD_RANGE,
    KEYPAD_SHOW,
    NOZZLE_TARGET,
    NOZZLE_TEMP,
    TEMP_GRAPH,
)
from ..compat.sv08max.pages import MainWidget, Page
from ..config import UiConfig
from ..moonraker.state import Heater, PrinterState, clamp_temperature
from ..panel.protocol import add
from ..panel.serial import Panel
from ..theme import heat_color, pulse_color, target_color
from .base import ScreenContext
from .widgets import TftWriter


@dataclass(frozen=True)
class TempControl:
    heater: str
    range_key: str
    label: str


_TEMP_CONTROLS: Dict[int, TempControl] = {
    MainWidget.NOZZLE_TEMP: TempControl("extruder", "extruder", "Nozzle"),
    MainWidget.BED_TEMP: TempControl("heater_bed", "bed", "Bed"),
    MainWidget.CHAMBER_TEMP: TempControl("chamber_temp", "chamber", "Chamber"),
}


class MainScreen:
    page = Page.MAIN

    def __init__(
        self, panel: Panel, state: PrinterState, ui: UiConfig
    ) -> None:
        self.panel = panel
        self.state = state
        self.ui = ui
        self.writer = TftWriter(panel)

    def reset(self) -> None:
        self.writer.reset()

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        control = _TEMP_CONTROLS.get(widget)
        if control is not None:
            target = self._target_for(widget)
            if target is None:
                ctx.show_page(Page.CHAMBER_TIP)
                return True
            low, high = self._range_for(widget)
            ctx.show_page(Page.TEMP_KEYPAD)
            self.writer.text(KEYPAD_SHOW, str(int(round(target))))
            self.writer.text(KEYPAD_LABEL, f"Set temp: {control.label} ")
            self.writer.text(KEYPAD_RANGE, f"{low}-{high}")
            return True
        if widget == MainWidget.LED:
            ctx.show_page(Page.FAN_LED)
            return True
        if widget == MainWidget.WIFI:
            ctx.show_page(Page.WIFI)
            return True
        return False

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        control = _TEMP_CONTROLS.get(widget)
        if control is None:
            return False
        value = clamp_temperature(max(0, value), self.state.temp_ranges, control.range_key)
        ctx.run_gcode(
            f"SET_HEATER_TEMPERATURE HEATER={control.heater} TARGET={value}"
        )
        ctx.show_page(Page.MAIN)
        return True

    def update(self) -> None:
        state = self.state
        self._set_heater(NOZZLE_TEMP, NOZZLE_TARGET, state.extruder)
        self._set_heater(BED_TEMP, BED_TARGET, state.bed)

        if state.chamber is not None:
            self._set_heater(CHAMBER_TEMP, CHAMBER_TARGET, state.chamber)
        else:
            self.writer.text(CHAMBER_TEMP, "X/")
            self.writer.text(CHAMBER_TARGET, "X")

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
        self.writer.color(obj, color)

    def _set_heater(
        self,
        temp_obj: str,
        target_obj: str,
        heater: Heater,
    ) -> None:
        self.writer.text(temp_obj, f"{_round(heater.temperature)}/")
        if heater.target > 0:
            power = int(round(max(0.0, min(1.0, heater.power)) * 100))
            target_text = f"{_round(heater.target)} {power}%"
        else:
            target_text = str(_round(heater.target))
        self.writer.text(target_obj, target_text)
        self.writer.color(
            target_obj, target_color(heater.temperature, heater.target)
        )

    def _range_for(self, widget: int) -> Tuple[int, int]:
        key = _TEMP_CONTROLS[widget].range_key
        low, high = self.state.temp_ranges.get(key, (0.0, 300.0))
        return int(round(low)), int(round(high))

    def _target_for(self, widget: int) -> Optional[float]:
        if widget == MainWidget.CHAMBER_TEMP and self.state.chamber is None:
            return None
        heater = _TEMP_CONTROLS[widget].heater
        if heater == "extruder":
            return self.state.extruder.target
        if heater == "heater_bed":
            return self.state.bed.target
        if self.state.chamber is not None:
            return self.state.chamber.target
        return None


def _round(value: float) -> int:
    return int(round(value))


def _graph_value(temperature: float) -> int:
    value = int(round((temperature + 15.0) * (255.0 / 315.0)))
    return max(0, min(255, value))
