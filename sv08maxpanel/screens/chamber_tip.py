"""Compatibility-mode chamber-not-installed popup."""

from __future__ import annotations

from ..compat.sv08max.pages import ChamberTipWidget, Page
from .base import BaseScreen, ScreenContext


class ChamberTipScreen(BaseScreen):
    page = Page.CHAMBER_TIP

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == ChamberTipWidget.YES:
            ctx.show_page(Page.MAIN)
            return True
        return False
