"""Golden matches: fixed teams, map, and seed must give exactly these results.

If an intentional change alters them (tuning, engine rules, data), update the values
and explain why in the commit message. A change on only one OS means the
simulation is not deterministic across platforms, which is a bug.
"""

from __future__ import annotations

from tacsim.sim.match import RoundSummary
from tests.conftest import World
from tests.sim_helpers import run_match


def winners(rounds: tuple[RoundSummary, ...], home_team: str) -> str:
    return "".join("H" if summary.winner_team == home_team else "A" for summary in rounds)


def test_golden_match_glassmere(world: World) -> None:
    result = run_match(
        world.content,
        world.teams["t_0001"],
        world.teams["t_0013"],
        seed=20270101,
        match_id="golden",
    )
    assert (result.home_score, result.away_score, result.overtime_rounds) == (10, 13, 0)
    assert winners(result.rounds, result.home_team) == "HHAAHHAAAHHHAHHHAAAAAAA"
    assert result.mvp == "p_0091"
    assert sum(line.kills for line in result.players) == 163


def test_golden_match_tidewater(world: World) -> None:
    result = run_match(
        world.content,
        world.teams["t_0005"],
        world.teams["t_0006"],
        map_id="m_tidewater",
        seed=4,
        match_id="golden2",
    )
    # This one goes to overtime, so the overtime rules are pinned too.
    assert (result.home_score, result.away_score, result.overtime_rounds) == (12, 14, 2)
    assert winners(result.rounds, result.home_team) == "AAAHAAHHHAHAHHAAHAAHAHHHAA"
