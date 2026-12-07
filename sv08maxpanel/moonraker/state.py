"""Printer state built from Moonraker object updates."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Heater:
    temperature: float = 0.0
    target: float = 0.0


@dataclass
class PrinterState:
    extruder: Heater = field(default_factory=Heater)
    bed: Heater = field(default_factory=Heater)
    chamber: Optional[Heater] = None

    klippy_state: str = "startup"
    state_message: str = ""

    print_state: str = "standby"
    filename: str = ""
    progress: float = 0.0
    message: str = ""

    def apply_status(self, status: dict) -> None:
        extruder = status.get("extruder")
        if isinstance(extruder, dict):
            self.extruder = _update_heater(self.extruder, extruder)

        bed = status.get("heater_bed")
        if isinstance(bed, dict):
            self.bed = _update_heater(self.bed, bed)

        chamber = status.get("heater_generic chamber_temp")
        if isinstance(chamber, dict):
            self.chamber = _update_heater(self.chamber or Heater(), chamber)

        webhooks = status.get("webhooks")
        if isinstance(webhooks, dict):
            self.klippy_state = str(webhooks.get("state", self.klippy_state))
            self.state_message = str(webhooks.get("state_message", ""))

        print_stats = status.get("print_stats")
        if isinstance(print_stats, dict):
            self.print_state = str(print_stats.get("state", self.print_state))
            self.filename = str(print_stats.get("filename", self.filename))
            self.message = str(print_stats.get("message", self.message))

        display = status.get("display_status")
        if isinstance(display, dict) and "progress" in display:
            try:
                self.progress = max(0.0, min(100.0, float(display["progress"]) * 100.0))
            except (TypeError, ValueError):
                pass


def _update_heater(current: Heater, data: dict) -> Heater:
    temperature = current.temperature
    target = current.target
    if "temperature" in data:
        temperature = _number(data["temperature"])
    if "target" in data:
        target = _number(data["target"])
    return Heater(temperature, target)


def _number(value: object) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
