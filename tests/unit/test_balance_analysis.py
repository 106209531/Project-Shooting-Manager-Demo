from __future__ import annotations

import pytest

from tacsim.analysis.balance import (
    MatchRecord,
    RoundRecord,
    agent_win_rates,
    make_record,
    render_markdown,
    summarize,
)
from tests.conftest import World
from tests.sim_helpers import run_match


def record(
    *,
    home_agents: tuple[str, ...],
    away_agents: tuple[str, ...],
    home_won: bool,
    home_strength: int = 1000,
    away_strength: int = 1000,
    rounds: tuple[RoundRecord, ...] = (),
    total: int = 22,
) -> MatchRecord:
    return MatchRecord(
        map_id="m_a",
        home_strength=home_strength,
        away_strength=away_strength,
        home_agents=home_agents,
        away_agents=away_agents,
        home_won=home_won,
        total_rounds=total,
        overtime=False,
        rounds=rounds or (RoundRecord(True, True, "elimination"),),
    )


def test_mirror_agents_do_not_count_for_win_rate() -> None:
    records = [
        record(home_agents=("a_x", "a_y"), away_agents=("a_x", "a_z"), home_won=True),
        record(home_agents=("a_x",), away_agents=("a_z",), home_won=False),
    ]
    rates = agent_win_rates(records, ["a_x", "a_y", "a_z"])
    assert rates["a_x"] == (1, 0.0)  # only the second map is non-mirror for a_x
    assert rates["a_y"] == (1, 1.0)
    assert rates["a_z"] == (2, 0.5)


def test_favorite_and_pistol_metrics() -> None:
    pistol_won_then_converted = (
        RoundRecord(attacker_is_home=True, attacker_won=True, reason="elimination"),
        RoundRecord(attacker_is_home=True, attacker_won=True, reason="detonation"),
    )
    records = [
        record(
            home_agents=("a_x",),
            away_agents=("a_y",),
            home_won=True,
            home_strength=1200,
            rounds=pistol_won_then_converted,
        ),
        record(home_agents=("a_x",), away_agents=("a_y",), home_won=False, home_strength=1200),
    ]
    report = summarize(records, ["a_x", "a_y"], {"m_a": 0.5})
    assert report.favorite_win_rate == pytest.approx(0.5)
    assert report.pistol_conversion == pytest.approx(1.0)
    assert report.end_reasons["detonation"] == pytest.approx(1 / 3)
    assert "## Checks" in render_markdown(report)


def test_controlled_records_drive_agent_win_rates() -> None:
    real = [record(home_agents=("a_x",), away_agents=("a_y",), home_won=True)]
    controlled = [record(home_agents=("a_x",), away_agents=("a_y",), home_won=False)]
    report = summarize(real, ["a_x", "a_y"], {"m_a": 0.5}, controlled)
    rows = {row.agent_id: row for row in report.agents}
    assert rows["a_x"].win_rate == 0.0
    assert rows["a_x"].pick_rate == pytest.approx(0.5)


def test_make_record_from_a_real_match(world: World) -> None:
    home, away = world.teams["t_0001"], world.teams["t_0013"]
    result = run_match(world.content, home, away)
    made = make_record(result, home, away)
    assert len(made.home_agents) == len(made.away_agents) == 5
    assert made.total_rounds == len(made.rounds)
    assert made.home_won == (result.winner_team == home.id)
