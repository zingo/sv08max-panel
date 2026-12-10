"""Transient info and persistent warning/error messages for the TFT."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, Optional

INFO = "info"
WARNING = "warning"
ERROR = "error"

_RANK = {INFO: 1, WARNING: 2, ERROR: 3}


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
        self._messages: Dict[str, Message] = {}
        self.revision = 0

    @property
    def current(self) -> Optional[Message]:
        if not self._messages:
            return None
        return max(
            self._messages.values(),
            key=lambda message: (_RANK[message.severity], message.revision),
        )

    def info(
        self, text: str, source: str = "", timeout: float = 6.0,
        now: Optional[float] = None
    ) -> bool:
        text = text.strip()
        if not text:
            return False
        key = source or text
        existing = self._messages.get(key)
        if existing is not None and existing.severity != INFO:
            return False
        current_time = now if now is not None else time.monotonic()
        if len(text) > 120:
            timeout = max(timeout, 12.0)
        if existing is not None and existing.text == text:
            existing.expires_at = current_time + timeout
            return False
        self._messages[key] = Message(
            text, INFO, source, current_time + timeout, self.revision + 1
        )
        self.revision += 1
        return True

    def warning(
        self, text: str, source: str = "", now: Optional[float] = None
    ) -> bool:
        return self._persistent(WARNING, text, source)

    def error(self, text: str, source: str = "", now: Optional[float] = None) -> bool:
        return self._persistent(ERROR, text, source)

    def dismiss(self) -> bool:
        current = self.current
        if current is None:
            return False
        self._messages.pop(current.source or current.text, None)
        self.revision += 1
        return True

    def clear_source(self, source: str) -> bool:
        if source not in self._messages:
            return False
        self._messages.pop(source)
        self.revision += 1
        return True

    def tick(self, now: Optional[float] = None) -> bool:
        current_time = now if now is not None else time.monotonic()
        expired = [
            key
            for key, message in self._messages.items()
            if not message.persistent and current_time >= message.expires_at
        ]
        for key in expired:
            self._messages.pop(key, None)
        if expired:
            self.revision += 1
            return True
        return False

    def _persistent(
        self, severity: str, text: str, source: str,
        now: Optional[float] = None
    ) -> bool:
        text = text.strip()
        if not text:
            return False
        key = source or text
        existing = self._messages.get(key)
        if existing is not None:
            if existing.text == text and existing.severity == severity:
                return False
            if _RANK[existing.severity] > _RANK[severity]:
                return False
        self._messages[key] = Message(
            text, severity, source, 0.0, self.revision + 1
        )
        self.revision += 1
        return True
