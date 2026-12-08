"""Printer state built from Moonraker object updates."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple


@dataclass
class Heater:
    temperature: float = 0.0
    target: float = 0.0
    power: float = 0.0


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

    temp_ranges: Dict[str, Tuple[float, float]] = field(
        default_factory=lambda: {
            "extruder": (0.0, 300.0),
            "bed": (0.0, 100.0),
            "chamber": (0.0, 100.0),
        }
    )

    def apply_config_settings(self, settings: dict) -> None:
        mapping = {
            "extruder": "extruder",
            "heater_bed": "bed",
            "heater_generic chamber_temp": "chamber",
        }
        for section_name, key in mapping.items():
            section = settings.get(section_name)
            if not isinstance(section, dict):
                continue
            low, high = self.temp_ranges[key]
            if "min_temp" in section:
                low = _number(section["min_temp"])
            if "max_temp" in section:
                high = _number(section["max_temp"])
            if high > low:
                self.temp_ranges[key] = (low, high)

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


def clamp_temperature(
    value: int, ranges: Dict[str, Tuple[float, float]], key: str
) -> int:
    low, high = ranges.get(key, (0.0, 300.0))
    return max(int(round(low)), min(int(round(high)), int(value)))


def _update_heater(current: Heater, data: dict) -> Heater:
    temperature = current.temperature
    target = current.target
    power = current.power
    if "temperature" in data:
        temperature = _number(data["temperature"])
    if "target" in data:
        target = _number(data["target"])
    if "power" in data:
        power = _number(data["power"])
    return Heater(temperature, target, power)


def _number(value: object) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
