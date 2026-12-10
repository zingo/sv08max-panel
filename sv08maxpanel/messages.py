"""Transient info and persistent warning/error messages for the TFT."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

INFO = "info"
WARNING = "warning"
ERROR = "error"


@dataclass
class Message:
    text: str
    severity: str = INFO
    source: str = ""
    expires_at: float = 0.0
    revision: int = 0

    @property
    def persistent(self) -> bool:
        return self.severity in (WARNING, ERROR)


class MessageCenter:
    def __init__(self) -> None:
        self.current: Optional[Message] = None
        self.revision = 0

    def info(
        self, text: str, source: str = "", timeout: float = 6.0,
        now: Optional[float] = None
    ) -> bool:
        text = text.strip()
        if not text:
            return False
        if self.current is not None and self.current.persistent:
            return False
        current_time = now if now is not None else time.monotonic()
        if len(text) > 120:
            timeout = max(timeout, 12.0)
        if self.current is not None and self.current.text == text:
            self.current.expires_at = current_time + timeout
            return False
        self.current = Message(
            text, INFO, source, current_time + timeout, self.revision + 1
        )
        self.revision += 1
        return True

    def warning(
        self, text: str, source: str = "", now: Optional[float] = None
    ) -> bool:
        return self._persistent(WARNING, text, source, now)

    def error(self, text: str, source: str = "", now: Optional[float] = None) -> bool:
        return self._persistent(ERROR, text, source, now)

    def dismiss(self) -> bool:
        if self.current is None:
            return False
        self.current = None
        self.revision += 1
        return True

    def clear_source(self, source: str) -> bool:
        if self.current is None or self.current.source != source:
            return False
        self.current = None
        self.revision += 1
        return True

    def tick(self, now: Optional[float] = None) -> bool:
        current = self.current
        if current is None or current.persistent:
            return False
        current_time = now if now is not None else time.monotonic()
        if current_time >= current.expires_at:
            self.current = None
            self.revision += 1
            return True
        return False

    def _persistent(
        self, severity: str, text: str, source: str, now: Optional[float]
    ) -> bool:
        text = text.strip()
        if not text:
            return False
        if self.current is not None:
            if self.current.text == text and self.current.severity == severity:
                return False
            if self.current.severity == ERROR and severity != ERROR:
                return False
        self.current = Message(
            text, severity, source, 0.0, self.revision + 1
        )
        self.revision += 1
        return True
