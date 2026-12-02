"""Logit-space helpers. See ``docs/formulas.md`` sections 1 and 7."""

from __future__ import annotations

import math


def sigmoid(logit: float) -> float:
    """Return 1 / (1 + exp(-logit)), computed without overflow."""
    if logit >= 0:
        return 1.0 / (1.0 + math.exp(-logit))
    exp_value = math.exp(logit)
    return exp_value / (1.0 + exp_value)


def logit(probability: float) -> float:
    """Return log(p / (1 - p)) for 0 < p < 1."""
    if not 0.0 < probability < 1.0:
        raise ValueError(f"probability must be strictly between 0 and 1, got {probability}")
    return math.log(probability / (1.0 - probability))


def clamp_probability(probability: float, lower: float, upper: float) -> float:
    """Clamp a probability to [lower, upper]. Applied once, at the end of a check."""
    if not 0.0 <= lower <= upper <= 1.0:
        raise ValueError(f"invalid clamp range [{lower}, {upper}]")
    return max(lower, min(upper, probability))
