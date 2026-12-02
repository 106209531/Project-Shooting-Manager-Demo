"""Prefixed IDs (see CLAUDE.md section 7)."""

from __future__ import annotations

import re
from enum import StrEnum


class IdPrefix(StrEnum):
    PLAYER = "p_"
    TEAM = "t_"
    AGENT = "a_"
    MAP = "m_"
    TOURNAMENT = "tr_"
    SPONSOR = "sp_"
    EVENT = "ev_"
    WEAPON = "w_"
    SHIELD = "sh_"


_BODY_PATTERN = r"[a-z0-9][a-z0-9_]*"
_BODY = re.compile(_BODY_PATTERN)


def id_pattern(prefix: IdPrefix) -> str:
    """Return an anchored regular expression for IDs with this prefix."""
    return f"^{re.escape(prefix.value)}{_BODY_PATTERN}$"


def is_valid_id(value: str, prefix: IdPrefix) -> bool:
    """Return True if ``value`` is ``prefix`` followed by lowercase letters, digits, or ``_``."""
    return (
        value.startswith(prefix.value) and _BODY.fullmatch(value[len(prefix.value) :]) is not None
    )


def require_id(value: str, prefix: IdPrefix) -> str:
    """Return ``value`` unchanged, or raise ValueError if it is not a valid ID."""
    if not is_valid_id(value, prefix):
        raise ValueError(f"expected an ID like '{prefix.value}name', got {value!r}")
    return value
