"""Non-sensitive user preferences (auto-lock delay, clipboard clear delay)."""
from __future__ import annotations

from app.config import DEFAULT_AUTO_LOCK_MINUTES, DEFAULT_CLIPBOARD_CLEAR_SECONDS
from database.db_manager import DatabaseManager

AUTO_LOCK_RANGE = (1, 60)  # minutes
CLIPBOARD_RANGE = (5, 120)  # seconds


class SettingsService:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def _get_int(self, key: str, default: int, bounds: tuple[int, int]) -> int:
        try:
            value = int(self._db.get_setting(key) or default)
        except ValueError:
            return default
        return min(max(value, bounds[0]), bounds[1])

    def _set_int(self, key: str, value: int, bounds: tuple[int, int]) -> None:
        if not bounds[0] <= value <= bounds[1]:
            raise ValueError(f"La valeur doit être comprise entre {bounds[0]} et {bounds[1]}.")
        self._db.set_setting(key, str(value))

    @property
    def auto_lock_minutes(self) -> int:
        return self._get_int("auto_lock_minutes", DEFAULT_AUTO_LOCK_MINUTES, AUTO_LOCK_RANGE)

    @auto_lock_minutes.setter
    def auto_lock_minutes(self, value: int) -> None:
        self._set_int("auto_lock_minutes", value, AUTO_LOCK_RANGE)

    @property
    def clipboard_clear_seconds(self) -> int:
        return self._get_int("clipboard_clear_seconds", DEFAULT_CLIPBOARD_CLEAR_SECONDS, CLIPBOARD_RANGE)

    @clipboard_clear_seconds.setter
    def clipboard_clear_seconds(self, value: int) -> None:
        self._set_int("clipboard_clear_seconds", value, CLIPBOARD_RANGE)
