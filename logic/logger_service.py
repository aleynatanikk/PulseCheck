from __future__ import annotations

import collections
import threading
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Deque, List


@dataclass
class LogEvent:
    timestamp: datetime
    level: str  # Ör: "INFO", "WARNING", "ERROR"
    message: str

    def format_for_display(self) -> str:
        time_str = self.timestamp.strftime("%H:%M:%S")
        return f"[{time_str}] [{self.level}] {self.message}"


class LoggerService:
    """
    Basit, thread-safe log servisi.
    Hem Log Panel'e, hem de ileride dosyaya yazmak için kullanılabilir.
    """

    def __init__(self, max_history: int = 1000) -> None:
        self._lock = threading.Lock()
        self._subscribers: List[Callable[[LogEvent], None]] = []
        self._history: Deque[LogEvent] = collections.deque(maxlen=max_history)

    def subscribe(self, callback: Callable[[LogEvent], None]) -> None:
        with self._lock:
            if callback not in self._subscribers:
                self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[LogEvent], None]) -> None:
        with self._lock:
            if callback in self._subscribers:
                self._subscribers.remove(callback)

    def log_info(self, message: str) -> None:
        self._log("INFO", message)

    def log_warning(self, message: str) -> None:
        self._log("WARNING", message)

    def log_error(self, message: str) -> None:
        self._log("ERROR", message)

    def log_success(self, message: str) -> None:
        self._log("SUCCESS", message)

    def _log(self, level: str, message: str) -> None:
        event = LogEvent(timestamp=datetime.now(), level=level, message=message)
        with self._lock:
            self._history.append(event)
            subscribers_copy = list(self._subscribers)
        for callback in subscribers_copy:
            try:
                callback(event)
            except Exception as exc:  # noqa: BLE001
                print(f"Error in LoggerService subscriber: {exc}")

    def get_log_history(self) -> List[LogEvent]:
        """Rapor dışa aktarma için tüm log geçmişini döner."""
        with self._lock:
            return list(self._history)


_LOGGER_INSTANCE = LoggerService()


def get_logger() -> LoggerService:
    return _LOGGER_INSTANCE

