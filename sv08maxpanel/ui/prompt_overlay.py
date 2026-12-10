"""Self-drawn prompt overlay for Moonraker/Demon action prompts."""

from __future__ import annotations

from typing import List, Tuple

from ..panel.protocol import raw
from ..panel.serial import Panel
from ..prompt import Prompt
from ..theme import rgb565

_BG = rgb565(20, 24, 32)
_PANEL = rgb565(38, 44, 56)
_BUTTON = rgb565(47, 57, 72)
_TEXT = rgb565(236, 239, 244)
_ACCENT = rgb565(0, 247, 255)


class PromptOverlay:
    def __init__(self, panel: Panel) -> None:
        self.panel = panel
        self.active = False
        self.revision = -1
        self._buttons: List[Tuple[int, int, int, int, str]] = []

    def draw(self, prompt: Prompt) -> None:
        self.panel.send(raw("sendxy=1"))
        self._fill(0, 0, 480, 272, _BG)
        self._fill(8, 8, 464, 34, _PANEL)
        self._text(16, 12, 448, 26, prompt.title, _ACCENT)

        y = 50
        for line in prompt.text:
            self._text(16, y, 448, 20, line, _TEXT)
            y += 19

        self._buttons.clear()
        columns = 2 if len(prompt.buttons) > 4 else 1
        width = 216 if columns == 2 else 448
        start_y = max(92, y + 8)
        for index, button in enumerate(prompt.buttons[:8]):
            col = index % columns
            row = index // columns
            x = 8 + col * 232
            by = start_y + row * 45
            self._fill(x, by, width, 38, _BUTTON)
            self._text(x + 4, by + 7, width - 8, 24, button.label, _TEXT)
            self._buttons.append((x, by, width, 38, button.command))

        self.active = True
        self.revision = prompt.revision

    def clear(self) -> None:
        self.active = False
        self._buttons.clear()

    def handle_touch(self, x: int, y: int) -> str | None:
        for left, top, width, height, command in self._buttons:
            if left <= x < left + width and top <= y < top + height:
                return command
        return None

    def _fill(self, x: int, y: int, w: int, h: int, color: int) -> None:
        self.panel.send(raw(f"fill {x},{y},{w},{h},{color}"))

    def _text(
        self, x: int, y: int, w: int, h: int, value: str, color: int
    ) -> None:
        safe = value.replace("\\", "/").replace('"', "'")
        self.panel.send(
            raw(f'xstr {x},{y},{w},{h},2,{color},{_BG},0,1,1,"{safe}"')
        )
