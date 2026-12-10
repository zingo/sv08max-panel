"""Compatibility-mode filament load/unload page."""

from __future__ import annotations

from ..compat.sv08max.pages import Page
from .base import BaseScreen, ScreenContext


class FilamentScreen(BaseScreen):
    page = Page.PRINT_FILAMENT

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == 8:
            ctx.return_page()
            return True
        if widget == 5:
            ctx.run_gcode("LOAD_FILAMENT")
            return True
        if widget == 6:
            ctx.run_gcode("UNLOAD_FILAMENT")
            return True
        if widget == 7:
            ctx.run_gcode("BUFFER_LONG_UNLOAD_FILAMENT")
            return True
        return False
