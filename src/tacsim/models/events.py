"""Random events (data/events.json) as plain runtime data (docs/management.md section 10)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EventCondition:
    field: str  # morale, fatigue, form, funds, reputation, chemistry, available
    comparison: str  # lt, le, ge, gt, eq
    value: float

    def holds(self, actual: float) -> bool:
        if self.comparison == "lt":
            return actual < self.value
        if self.comparison == "le":
            return actual <= self.value
        if self.comparison == "ge":
            return actual >= self.value
        if self.comparison == "gt":
            return actual > self.value
        return actual == self.value


@dataclass(frozen=True, slots=True)
class EventEffect:
    field: str
    change: float
    duration_weeks: int  # 0 = permanent


@dataclass(frozen=True, slots=True)
class RandomEvent:
    id: str
    name: str
    scope: str  # "player" or "team"
    weight: int
    text_key: str
    conditions: tuple[EventCondition, ...]
    effects: tuple[EventEffect, ...]
