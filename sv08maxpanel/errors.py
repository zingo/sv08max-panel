"""Error filtering and timed dismissal for the dashboard."""

from __future__ import annotations

from typing import Iterable, Optional


class ErrorTracker:
    def __init__(
        self, ignored_errors: Iterable[str] = (), auto_dismiss_sec: int = 0
    ) -> None:
        self._ignored = tuple(item.lower() for item in ignored_errors if item)
        self._auto_dismiss = max(0, int(auto_dismiss_sec))
        self._message = ""
        self._shown_at = 0.0

    def update(self, message: str, now: float) -> None:
        message = message.strip()
        if not message or self._is_ignored(message):
            self._message = ""
            return
        if message != self._message:
            self._message = message
            self._shown_at = now

    def active(self, now: float) -> Optional[str]:
        if not self._message:
            return None
        if self._auto_dismiss and now - self._shown_at >= self._auto_dismiss:
            return None
        return self._message

    def _is_ignored(self, message: str) -> bool:
        text = message.lower()
        return any(item in text for item in self._ignored)
