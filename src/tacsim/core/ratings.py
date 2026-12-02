"""Player ratings on the 0.00 to 20.00 scale.

Files store ratings as numbers with at most 2 decimals. Inside the game they are
integers in hundredths (0 to 2000), so arithmetic and saves stay exact.
See ``docs/formulas.md`` section 1.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

RATING_MIN = 0
RATING_MAX = 2000
RATING_SCALE = 100
RATING_AVERAGE = 1000

type Rating = int
"""A rating in integer hundredths, 0 to 2000."""


class RatingError(ValueError):
    """Raised when a value is not a valid 0.00 to 20.00 rating."""


def parse_rating(value: object) -> Rating:
    """Convert a file value such as ``14.35`` into hundredths (``1435``).

    Rejects booleans, non-numbers, more than 2 decimals, and values outside 0 to 20.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise RatingError(f"rating must be a number, got {value!r}")
    try:
        decimal_value = Decimal(str(value))
    except InvalidOperation as error:
        raise RatingError(f"rating must be a number, got {value!r}") from error
    if not decimal_value.is_finite():
        raise RatingError(f"rating must be finite, got {value!r}")
    scaled = decimal_value * RATING_SCALE
    if scaled != scaled.to_integral_value():
        raise RatingError(f"rating may have at most 2 decimals, got {value!r}")
    hundredths = int(scaled)
    if not RATING_MIN <= hundredths <= RATING_MAX:
        raise RatingError(f"rating must be within 0.00 to 20.00, got {value!r}")
    return hundredths


def to_float(rating: Rating) -> float:
    """Return the rating as a float on the 0 to 20 scale (for display or export)."""
    return rating / RATING_SCALE


def format_rating(rating: Rating) -> str:
    """Return the rating as text with exactly 2 decimals, for example ``"14.35"``."""
    return f"{rating // RATING_SCALE}.{rating % RATING_SCALE:02d}"


def normalize(rating: Rating) -> float:
    """Return ``n(x) = (x - 10) / 10``, in the range -1 to +1."""
    return (rating - RATING_AVERAGE) / RATING_AVERAGE


def round_rating(value: float) -> Rating:
    """Round a 0 to 20 float to hundredths (ties to even) and clamp it to the scale.

    Used for training and aging updates.
    """
    hundredths = int(
        (Decimal(repr(value)) * RATING_SCALE).quantize(Decimal(1), rounding=ROUND_HALF_EVEN)
    )
    return max(RATING_MIN, min(RATING_MAX, hundredths))
