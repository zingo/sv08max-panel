"""Application loop: panel events, Moonraker state, compatibility pages."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Optional

from ..config import Config
from ..moonraker.client import MoonrakerClient
from ..moonraker.state import PrinterState
from ..pages import (
    KEYBOARD_BACK,
    MAIN_CHAMBER,
    MAIN_EXTRUDE,
    MAIN_HOT_BED,
    MAIN_LED,
    MAIN_WIFI,
    PAGE_KEYBOARD,
    PAGE_MAIN,
    PAGE_STARTING,
)
from ..panel.protocol import (
    ComponentEvent,
    SliderEvent,
    TextEvent,
    TouchEvent,
    page,
    text,
)
from ..panel.serial import Panel
from ..screens.main import MainScreen

log = logging.getLogger(__name__)


class App:
    def __init__(self, config: Config, state: PrinterState) -> None:
        self.config = config
        self.state = state
        self.events: asyncio.Queue = asyncio.Queue()
        self.panel = Panel(config.panel.port, config.panel.baud, self.events)
        self.moonraker = MoonrakerClient(config.moonraker.websocket, state)
        self.main = MainScreen(self.panel, state, config.ui)
        self._current_page: Optional[int] = None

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
            for task in tasks:
                task.cancel()
            self.panel.close()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _event_loop(self) -> None:
        while True:
            event = await self.events.get()
            self._handle_event(event)

    def _handle_event(self, event: object) -> None:
        if isinstance(event, ComponentEvent):
            if event.pressed:
                self._handle_component(event)
        elif isinstance(event, SliderEvent):
            self._handle_slider(event)
        elif isinstance(event, TextEvent):
            log.debug("panel text: %s", event.text)
        elif isinstance(event, TouchEvent):
            if not event.valid():
                log.debug("panel: ignoring out-of-range touch %s,%s", event.x, event.y)

    def _handle_component(self, event: ComponentEvent) -> None:
        if event.page == PAGE_KEYBOARD and event.component == KEYBOARD_BACK:
            self._show_page(PAGE_MAIN)
            return
        if event.page != PAGE_MAIN:
            return

        if event.component in (MAIN_EXTRUDE, MAIN_HOT_BED, MAIN_CHAMBER):
            target = self._target_for(event.component)
            if target is None:
                return
            self.panel.send(text("show", str(int(round(target)))))
            self._show_page(PAGE_KEYBOARD)
        elif event.component == MAIN_LED:
            log.info("main: LED page is not implemented yet")
        elif event.component == MAIN_WIFI:
            log.info("main: Wi-Fi/IP page is not implemented yet")

    def _handle_slider(self, event: SliderEvent) -> None:
        if event.page != PAGE_MAIN:
            return
        value = max(0, event.value)
        if event.component == MAIN_EXTRUDE:
            self._set_target("extruder", value)
        elif event.component == MAIN_HOT_BED:
            self._set_target("heater_bed", value)
        elif event.component == MAIN_CHAMBER:
            self._set_target("chamber_temp", value)
        else:
            return
        self._show_page(PAGE_MAIN)

    def _set_target(self, heater: str, value: int) -> None:
        asyncio.create_task(
            self.moonraker.gcode(
                f"SET_HEATER_TEMPERATURE HEATER={heater} TARGET={value}"
            )
        )

    def _target_for(self, component: int) -> Optional[float]:
        if component == MAIN_EXTRUDE:
            return self.state.extruder.target
        if component == MAIN_HOT_BED:
            return self.state.bed.target
        if component == MAIN_CHAMBER and self.state.chamber is not None:
            return self.state.chamber.target
        return None

    async def _refresh_loop(self) -> None:
        while True:
            await asyncio.sleep(0.5)
            if self.state.klippy_state == "ready":
                self._show_page(PAGE_MAIN)
                if self._current_page == PAGE_MAIN:
                    self.main.update()
            else:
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
            self._current_page = page_id
            if page_id == PAGE_MAIN:
                self.main.reset()
                self.main.update()
                self.main.animate(time.monotonic())
