"""Compatibility-mode temperature keypad page."""

from __future__ import annotations

from ..compat.sv08max.pages import KeypadWidget, Page
from .base import BaseScreen, ScreenContext


class KeypadScreen(BaseScreen):
    page = Page.TEMP_KEYPAD

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == KeypadWidget.BACK:
            ctx.show_page(Page.MAIN)
            return True
        return False
