"""Application loop: panel events, Moonraker state, compatibility pages."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Optional

from ..compat.sv08max.objects import KEYPAD_LABEL, KEYPAD_RANGE, KEYPAD_SHOW
from ..compat.sv08max.pages import (
    CHAMBER_TIP_YES,
    FAN_LED_CLOSE,
    FAN_LED_SWITCH,
    KEYPAD_BACK,
    MAIN_BED_TEMP,
    MAIN_CHAMBER_TEMP,
    MAIN_LED,
    MAIN_NOZZLE_TEMP,
    MAIN_WIFI,
    PAGE_CHAMBER_TIP,
    PAGE_FAN_LED,
    PAGE_MAIN,
    PAGE_STARTING,
    PAGE_TEMP_KEYPAD,
    PAGE_WIFI,
    WIFI_OK,
    describe_component,
)
from ..config import Config
from ..moonraker.client import MoonrakerClient
from ..moonraker.state import PrinterState, clamp_temperature
from ..panel.protocol import (
    ComponentEvent,
    SliderEvent,
    TextEvent,
    TouchEvent,
    page,
    text,
)
from ..panel.serial import Panel
from ..screens.fan import FanScreen
from ..screens.main import MainScreen
from ..screens.wifi import WifiScreen

log = logging.getLogger(__name__)

_TEMP_CONTROLS = {
    MAIN_NOZZLE_TEMP: ("extruder", "extruder", "Nozzle"),
    MAIN_BED_TEMP: ("heater_bed", "bed", "Bed"),
    MAIN_CHAMBER_TEMP: ("chamber_temp", "chamber", "Chamber"),
}


class App:
    def __init__(self, config: Config, state: PrinterState) -> None:
        self.config = config
        self.state = state
        self.events: asyncio.Queue = asyncio.Queue()
        self.panel = Panel(config.panel.port, config.panel.baud, self.events)
        self.moonraker = MoonrakerClient(config.moonraker.websocket, state)
        self.main = MainScreen(self.panel, state, config.ui)
        self.wifi = WifiScreen(self.panel)
        self.fan = FanScreen(self.panel, state)
        self._current_page: Optional[int] = None
        self._tasks: set[asyncio.Task] = set()

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        self.panel.start(loop)
        tasks = [
            asyncio.create_task(self.moonraker.run()),
            asyncio.create_task(self._refresh_loop()),
            asyncio.create_task(self._animation_loop()),
        ]
        try:
            self._show_page(PAGE_STARTING)
            await self._event_loop()
        finally:
            pending = list(self._tasks)
            for task in tasks + pending:
                task.cancel()
            self.panel.close()
            await asyncio.gather(*tasks, *pending, return_exceptions=True)
            self._tasks.clear()

    async def _event_loop(self) -> None:
        while True:
            event = await self.events.get()
            self._handle_event(event)

    def _handle_event(self, event: object) -> None:
        if isinstance(event, ComponentEvent):
            log.debug(
                "panel: component %s page=%s widget=%s pressed=%s",
                describe_component(event.page, event.component),
                event.page,
                event.component,
                event.pressed,
            )
            if event.pressed:
                self._handle_component(event)
        elif isinstance(event, SliderEvent):
            log.debug(
                "panel: slider %s page=%s widget=%s value=%s",
                describe_component(event.page, event.component),
                event.page,
                event.component,
                event.value,
            )
            self._handle_slider(event)
        elif isinstance(event, TextEvent):
            log.debug("panel text: %s", event.text)
        elif isinstance(event, TouchEvent):
            if not event.valid():
                log.debug("panel: ignoring out-of-range touch %s,%s", event.x, event.y)

    def _handle_component(self, event: ComponentEvent) -> None:
        if event.page == PAGE_TEMP_KEYPAD and event.component == KEYPAD_BACK:
            self._show_page(PAGE_MAIN)
            return
        if event.page == PAGE_CHAMBER_TIP and event.component == CHAMBER_TIP_YES:
            self._show_page(PAGE_MAIN)
            return
        if event.page == PAGE_WIFI and event.component == WIFI_OK:
            self._show_page(PAGE_MAIN)
            return
        if event.page == PAGE_FAN_LED:
            if event.component == FAN_LED_CLOSE:
                self._show_page(PAGE_MAIN)
            elif event.component == FAN_LED_SWITCH:
                self._toggle_light()
            return
        if event.page != PAGE_MAIN:
            return

        if event.component in _TEMP_CONTROLS:
            target = self._target_for(event.component)
            if target is None:
                self._show_page(PAGE_CHAMBER_TIP)
                return
            low, high = self._range_for(event.component)
            name = _TEMP_CONTROLS[event.component][2]
            self._show_page(PAGE_TEMP_KEYPAD)
            self.panel.send(text(KEYPAD_SHOW, str(int(round(target)))))
            self.panel.send(text(KEYPAD_LABEL, f"Set temp: {name} "))
            self.panel.send(text(KEYPAD_RANGE, f"{low}-{high}"))
            log.debug("panel: keypad range %s-%s", low, high)
        elif event.component == MAIN_LED:
            self._show_page(PAGE_FAN_LED)
            self.fan.reset()
            self.fan.update()
        elif event.component == MAIN_WIFI:
            self._show_page(PAGE_WIFI)
            self.wifi.reset()
            self.wifi.update()

    def _handle_slider(self, event: SliderEvent) -> None:
        if event.page == PAGE_FAN_LED:
            self._set_fan(event.component, event.value)
            return
        if event.page != PAGE_MAIN:
            return
        control = _TEMP_CONTROLS.get(event.component)
        if control is None:
            return
        heater, key, _ = control
        value = clamp_temperature(max(0, event.value), self.state.temp_ranges, key)
        if value != event.value:
            log.debug("panel: clamped %s to %s C", key, value)
        self._set_target(heater, value)
        self._show_page(PAGE_MAIN)

    def _set_target(self, heater: str, value: int) -> None:
        self._run_gcode(
            f"SET_HEATER_TEMPERATURE HEATER={heater} TARGET={value}"
        )

    def _set_fan(self, widget: int, value: int) -> None:
        fan = self.fan.fan_for_widget(widget)
        if fan is None:
            log.debug("panel: fan widget %s is unmapped", widget)
            return
        percent = max(0, min(100, value))
        if fan == "fan":
            self._run_gcode(f"M106 S{int(round(percent * 255.0 / 100.0))}")
        else:
            name = fan.removeprefix("fan_generic ")
            self._run_gcode(
                f"SET_FAN_SPEED FAN={name} SPEED={percent / 100.0:.2f}"
            )

    def _toggle_light(self) -> None:
        led = self.state.led_object
        if led is None:
            log.debug("panel: no LED object available")
            return
        value = 0 if self.state.lights_on else 1
        name = led.removeprefix("led ")
        self._run_gcode(f"SET_LED LED={name} WHITE={value} SYNC=0 TRANSMIT=1")

    def _run_gcode(self, script: str) -> None:
        task = asyncio.create_task(self.moonraker.gcode(script))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _range_for(self, component: int) -> tuple[int, int]:
        key = _TEMP_CONTROLS[component][1]
        low, high = self.state.temp_ranges.get(key, (0.0, 300.0))
        return int(round(low)), int(round(high))

    def _target_for(self, component: int) -> Optional[float]:
        if component == MAIN_NOZZLE_TEMP:
            return self.state.extruder.target
        if component == MAIN_BED_TEMP:
            return self.state.bed.target
        if component == MAIN_CHAMBER_TEMP and self.state.chamber is not None:
            return self.state.chamber.target
        return None

    async def _refresh_loop(self) -> None:
        while True:
            await asyncio.sleep(0.5)
            if self.state.klippy_state == "ready":
                if self._current_page in (None, PAGE_STARTING):
                    self._show_page(PAGE_MAIN)
                if self._current_page == PAGE_MAIN:
                    self.main.update()
                elif self._current_page == PAGE_WIFI:
                    self.wifi.update()
                elif self._current_page == PAGE_FAN_LED:
                    self.fan.update()
            else:
                if self._current_page in (None, PAGE_MAIN, PAGE_STARTING):
                    self._show_page(PAGE_STARTING)

    async def _animation_loop(self) -> None:
        while True:
            await asyncio.sleep(0.15)
            if self._current_page == PAGE_MAIN:
                self.main.animate(time.monotonic())

    def _show_page(self, page_id: int) -> None:
        if self._current_page == page_id:
            return
        if self.panel.send(page(page_id)):
            log.info("panel: page -> %s", page_id)
            self._current_page = page_id
            if page_id == PAGE_MAIN:
                self.main.reset()
                self.main.update()
                self.main.animate(time.monotonic())
