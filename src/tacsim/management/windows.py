"""Transfer windows and season boundaries (docs/management.md section 3)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

SEASON_CLOSE_WEEK = 41
WEEKS = 52


@dataclass(frozen=True, slots=True)
class WindowCalendar:
    """Transfer windows as week ranges. A window starting at week 1 continues the
    window that ends at week 52 (the off-season spans the new year)."""

    windows: tuple[tuple[int, int], ...]
    off_season_start: int = 44

    @staticmethod
    def from_ranges(ranges: Sequence[tuple[int, int]]) -> WindowCalendar:
        return WindowCalendar(tuple(sorted((start, end) for start, end in ranges)))

    def _wraps(self) -> bool:
        return any(end == WEEKS for _, end in self.windows) and any(
            start == 1 for start, _ in self.windows
        )

    def window_id(self, season: int, week: int) -> str | None:
        """Stable ID of the window open in ``week`` of ``season``, or None."""
        for start, end in self.windows:
            if start <= week <= end:
                if start == 1 and self._wraps():
                    wrap_start = next(s for s, e in self.windows if e == WEEKS)
                    return f"{season - 1}-W{wrap_start}"
                return f"{season}-W{start}"
        return None

    def is_open(self, season: int, week: int) -> bool:
        return self.window_id(season, week) is not None

    def next_window_id(self, season: int, week: int) -> str:
        """ID of the next window to open after ``week`` (for emergency signings)."""
        for start, _ in self.windows:
            if start > week and not (start == 1 and self._wraps()):
                return f"{season}-W{start}"
        first_start = self.windows[0][0]
        if first_start == 1 and self._wraps():
            wrap_start = next(s for s, e in self.windows if e == WEEKS)
            return f"{season}-W{wrap_start}"
        return f"{season + 1}-W{first_start}"


def competitive_season(season: int, week: int, off_season_start: int = 44) -> int:
    """Moves in the off-season (week 44+) count toward the next competitive season."""
    return season + 1 if week >= off_season_start else season
