"""Compatibility-mode printing page (read-only dashboard)."""

from __future__ import annotations

from ..compat.sv08max.objects import (
    PRINT_BED_TARGET,
    PRINT_BED_TEMP,
    PRINT_CHAMBER_TARGET,
    PRINT_CHAMBER_TEMP,
    PRINT_FILENAME,
    PRINT_NOZZLE_TARGET,
    PRINT_NOZZLE_TEMP,
    PRINT_PERCENT,
    PRINT_PROGRESS,
    PRINT_REMAINING,
    PRINT_SPEED,
)
from ..compat.sv08max.pages import Page
from ..formatting import format_duration_compact
from ..moonraker.state import PrinterState, clamp_temperature
from ..panel.serial import Panel
from ..theme import heat_color, target_color
from .base import BaseScreen, ScreenContext
from .keypad import open_temperature_keypad
from .widgets import TftWriter

_NOZZLE = 0
_BED = 1
_FAN_LED = 2
_PAUSE_RESUME = 3
_STOP = 4
_WIFI = 6
_CHAMBER = 8


class PrintingScreen(BaseScreen):
    page = Page.PRINTING

    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.panel = panel
        self.state = state
        self.writer = TftWriter(panel)

    def reset(self) -> None:
        self.writer.reset()

    def update(self) -> None:
        state = self.state
        self.writer.text(PRINT_FILENAME, state.filename or "-")
        elapsed = format_duration_compact(state.print_duration)
        total = format_duration_compact(state.total_duration)
        self.writer.text(PRINT_REMAINING, f"{elapsed}/{total}")
        speed = state.print_speed / 60.0 * state.print_speed_factor
        self.writer.text(PRINT_SPEED, f"{int(round(speed))}mm/s")
        self._set_heater_pair(
            PRINT_NOZZLE_TEMP,
            PRINT_NOZZLE_TARGET,
            "extruder_temp",
            "extru_target",
            state.extruder.temperature,
            state.extruder.target,
            "extruder",
        )
        self._set_heater_pair(
            PRINT_BED_TEMP,
            PRINT_BED_TARGET,
            "hot_bed_temp",
            "bed_target",
            state.bed.temperature,
            state.bed.target,
            "bed",
        )
        if state.chamber is None:
            for obj in (PRINT_CHAMBER_TEMP, "chamber_temp"):
                self.writer.text(obj, "X/")
            for obj in (PRINT_CHAMBER_TARGET, "chamber_target"):
                self.writer.text(obj, "X")
        else:
            self._set_heater_pair(
                PRINT_CHAMBER_TEMP,
                PRINT_CHAMBER_TARGET,
                "chamber_temp",
                "chamber_target",
                state.chamber.temperature,
                state.chamber.target,
                "chamber",
            )
        percent = int(round(max(0.0, min(100.0, state.progress))))
        self.writer.text(PRINT_PERCENT, f"{percent}%")
        self.writer.value(PRINT_PROGRESS, percent)

    def _set_heater_pair(
        self,
        temp_obj: str,
        target_obj: str,
        alt_temp_obj: str,
        alt_target_obj: str,
        temperature: float,
        target: float,
        range_key: str,
    ) -> None:
        temp_text = f"{int(round(temperature))}/"
        target_text = str(int(round(target)))
        temp_range = self.state.temp_ranges.get(range_key, (0.0, 300.0))
        temp_pco = heat_color(temperature, temp_range)
        target_pco = target_color(temperature, target)
        for obj in (temp_obj, alt_temp_obj):
            self.writer.text(obj, temp_text)
            self.writer.color(obj, temp_pco)
        for obj in (target_obj, alt_target_obj):
            self.writer.text(obj, target_text)
            self.writer.color(obj, target_pco)

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == _NOZZLE:
            open_temperature_keypad(
                self.panel, self.state, ctx, "extruder", "extruder", "Nozzle"
            )
            return True
        if widget == _BED:
            open_temperature_keypad(
                self.panel, self.state, ctx, "heater_bed", "bed", "Bed"
            )
            return True
        if widget == _CHAMBER:
            open_temperature_keypad(
                self.panel, self.state, ctx, "chamber_temp", "chamber", "Chamber"
            )
            return True
        if widget == _FAN_LED:
            ctx.show_page(Page.FAN_LED)
            return True
        if widget == _WIFI:
            ctx.show_page(Page.WIFI)
            return True
        if widget == _PAUSE_RESUME:
            ctx.run_gcode(
                "PAUSE" if self.state.print_state == "printing" else "RESUME"
            )
            return True
        if widget == _STOP:
            ctx.show_page(Page.IF_STOP)
            return True
        if widget == 5:
            ctx.show_page(Page.OPERATE)
            return True
        if widget == 7:
            ctx.show_page(
                Page.PAUSE_TIP
                if self.state.print_state == "printing"
                else Page.PRINT_FILAMENT
            )
            return True
        return False

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        controls = {
            _NOZZLE: ("extruder", "extruder"),
            _BED: ("heater_bed", "bed"),
            _CHAMBER: ("chamber_temp", "chamber"),
        }
        control = controls.get(widget)
        if control is None:
            return False
        heater, key = control
        target = clamp_temperature(
            max(0, value), self.state.temp_ranges, key
        )
        ctx.run_gcode(
            f"SET_HEATER_TEMPERATURE HEATER={heater} TARGET={target}"
        )
        ctx.return_page()
        return True
