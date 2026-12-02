from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tacsim.core.ratings import (
    RATING_MAX,
    RATING_MIN,
    RatingError,
    format_rating,
    normalize,
    parse_rating,
    round_rating,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0, 0), (20, 2000), (14.35, 1435), (15.6, 1560), (16.05, 1605), ("9.99", 999), (10.0, 1000)],
)
def test_parse_valid(value: object, expected: int) -> None:
    assert parse_rating(value) == expected


@pytest.mark.parametrize("value", [14.355, -0.01, 20.01, True, None, "abc", float("inf"), [1]])
def test_parse_invalid(value: object) -> None:
    with pytest.raises(RatingError):
        parse_rating(value)


def test_format_and_normalize() -> None:
    assert format_rating(1435) == "14.35"
    assert format_rating(5) == "0.05"
    assert format_rating(2000) == "20.00"
    assert normalize(1000) == 0.0
    assert normalize(0) == -1.0
    assert normalize(2000) == 1.0


def test_round_rating_ties_to_even_and_clamps() -> None:
    assert round_rating(14.345) == 1434  # 1434.5 -> even
    assert round_rating(14.355) == 1436  # 1435.5 -> even
    assert round_rating(-3.0) == RATING_MIN
    assert round_rating(25.0) == RATING_MAX


@given(st.integers(min_value=RATING_MIN, max_value=RATING_MAX))
def test_round_trip_through_text_and_float(hundredths: int) -> None:
    assert parse_rating(format_rating(hundredths)) == hundredths
    assert parse_rating(hundredths / 100) == hundredths
