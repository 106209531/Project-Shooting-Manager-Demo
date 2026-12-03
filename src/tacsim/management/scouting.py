"""What a team can see of a player: ratings as ranges that narrow with knowledge."""

from __future__ import annotations

from tacsim.core.seeds import derive

DEFAULT_WIDTH = 1000  # range width in hundredths at zero knowledge (±5.00 rating points)


def scouted_range(
    true_value: int,
    knowledge: int,
    *,
    seed: int,
    team_id: str,
    player_id: str,
    field: str,
    full_width: int = DEFAULT_WIDTH,
) -> tuple[int, int]:
    """A range that always contains ``true_value``. ``knowledge`` is 0 to 100.

    The position of the true value inside the range is fixed per team, player, and
    field, so repeated looks do not average the noise away.
    """
    knowledge = max(0, min(100, knowledge))
    width = full_width * (100 - knowledge) // 100
    if width == 0:
        return true_value, true_value
    offset = derive(seed, "scout", team_id, player_id, field) % (width + 1)
    low = max(0, true_value - offset)
    high = min(2000, low + width)
    return low, max(high, true_value)
