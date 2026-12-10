"""Printer state built from Moonraker object updates."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ..prompt import Prompt, apply_prompt_line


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
    print_duration: float = 0.0
    print_speed: float = 0.0
    print_speed_factor: float = 1.0
    flow_factor: float = 1.0
    z_offset: float = 0.0
    has_demon: bool = False
    prompt: Prompt = field(default_factory=Prompt)
    total_duration: float = 0.0
    filament_used: float = 0.0
    is_paused: bool = False
    idle_state: str = ""
    fake_print: bool = False
    fake_paused: bool = False
    dry_run: bool = False
    real_gcode: bool = False

    temp_ranges: Dict[str, Tuple[float, float]] = field(
        default_factory=lambda: {
            "extruder": (0.0, 300.0),
            "bed": (0.0, 100.0),
            "chamber": (0.0, 100.0),
        }
    )
    fans: Dict[str, float] = field(default_factory=dict)
    fan_objects: List[str] = field(default_factory=list)
    led_object: Optional[str] = None
    lights_on: bool = False

    @property
    def remaining_time(self) -> float:
        return max(0.0, self.total_duration - self.print_duration)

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

    def apply_gcode_response(self, message: str) -> None:
        apply_prompt_line(self.prompt, message)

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

        for name, value in status.items():
            if not isinstance(value, dict):
                continue
            if name == "fan" or name.startswith("fan_generic "):
                if "speed" in value:
                    self.fans[name] = _number(value["speed"])
            if name.startswith("led ") and "color_data" in value:
                if self.led_object is None or name == self.led_object:
                    self.lights_on = _led_on(value["color_data"])

        webhooks = status.get("webhooks")
        if isinstance(webhooks, dict):
            self.klippy_state = str(webhooks.get("state", self.klippy_state))
            self.state_message = str(webhooks.get("state_message", ""))

        gcode_move = status.get("gcode_move")
        if isinstance(gcode_move, dict):
            if "speed" in gcode_move:
                self.print_speed = _number(gcode_move["speed"])
            if "speed_factor" in gcode_move:
                self.print_speed_factor = _number(gcode_move["speed_factor"])
            if "extrude_factor" in gcode_move:
                self.flow_factor = _number(gcode_move["extrude_factor"])
            homing = gcode_move.get("homing_origin")
            if isinstance(homing, list) and len(homing) >= 3:
                self.z_offset = _number(homing[2])

        print_stats = status.get("print_stats")
        if isinstance(print_stats, dict):
            self.print_state = str(print_stats.get("state", self.print_state))
            self.filename = str(print_stats.get("filename", self.filename))
            self.message = str(print_stats.get("message", self.message))
            if "print_duration" in print_stats:
                self.print_duration = _number(print_stats["print_duration"])
            if "total_duration" in print_stats:
                self.total_duration = _number(print_stats["total_duration"])
            if "filament_used" in print_stats:
                self.filament_used = _number(print_stats["filament_used"])

        pause = status.get("pause_resume")
        if isinstance(pause, dict):
            self.is_paused = bool(pause.get("is_paused", self.is_paused))

        idle = status.get("idle_timeout")
        if isinstance(idle, dict):
            self.idle_state = str(idle.get("state", self.idle_state))

        display = status.get("display_status")
        if isinstance(display, dict) and "progress" in display:
            try:
                self.progress = max(0.0, min(100.0, float(display["progress"]) * 100.0))
            except (TypeError, ValueError):
                pass

        if self.fake_print:
            self.print_state = "paused" if self.fake_paused else "printing"
            self.filename = self.filename or "FAKE_PRINT.gcode"
            self.progress = 42.0
            self.print_duration = 123.0
            self.total_duration = 300.0
            self.print_speed = 600.0
            self.is_paused = self.fake_paused


def _led_on(color_data: object) -> bool:
    if not isinstance(color_data, list):
        return False
    for row in color_data:
        if isinstance(row, (list, tuple)) and any(_number(value) > 0.0 for value in row):
            return True
    return False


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
