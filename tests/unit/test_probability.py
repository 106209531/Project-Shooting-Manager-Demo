from __future__ import annotations

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tacsim.core.probability import clamp_probability, logit, sigmoid


@pytest.mark.parametrize(
    ("value", "expected"), [(0.1, 0.525), (0.2, 0.5498), (0.4, 0.5987), (0.8, 0.6900)]
)
def test_reading_guide_values(value: float, expected: float) -> None:
    # The table in docs/formulas.md section 1.
    assert round(sigmoid(value), 4) == pytest.approx(expected, abs=1e-4)


def test_sigmoid_extremes_do_not_overflow() -> None:
    assert sigmoid(1000.0) == 1.0
    assert sigmoid(-1000.0) == 0.0


# Beyond about +-15 the float gap between sigmoid(x) and 1.0 loses precision. Real
# checks are clamped to [0.02, 0.98] (logit about +-3.9), so +-15 is plenty.
@given(st.floats(min_value=-15.0, max_value=15.0))
def test_logit_inverts_sigmoid(value: float) -> None:
    assert math.isclose(logit(sigmoid(value)), value, rel_tol=1e-6, abs_tol=1e-6)


def test_clamp() -> None:
    assert clamp_probability(0.999, 0.02, 0.98) == 0.98
    assert clamp_probability(0.0, 0.02, 0.98) == 0.02
    with pytest.raises(ValueError):
        clamp_probability(0.5, 0.9, 0.1)
