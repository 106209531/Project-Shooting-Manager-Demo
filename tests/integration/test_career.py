"""One simulated career season (the 20-season run is tools/career_sim.py)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tacsim.career.season import Career, SeasonSummary
from tacsim.management.contracts import eligible_to_play
from tacsim.models.world import ContractType
from tacsim.schema.loader import validate_data_dir

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def run_one_season(seed: int) -> tuple[Career, SeasonSummary]:
    data = validate_data_dir(DATA_DIR).data
    career = Career(data, seed, maps_per_week=1, workers=1)
    summary = career.run_seasons(1)[-1]
    return career, summary


@pytest.fixture(scope="module")
def season() -> tuple[Career, SeasonSummary]:
    return run_one_season(11)


def test_season_advances(season: tuple[Career, SeasonSummary]) -> None:
    career, summary = season
    assert career.world.season == summary.season + 1
    assert career.world.week == 1
    assert summary.maps > 0
    assert abs(summary.intake - summary.retirements) <= 2 or summary.intake > summary.retirements


def test_rules_hold_after_a_season(season: tuple[Career, SeasonSummary]) -> None:
    career = season[0]
    world, rules = career.world, career.rules
    for team in world.teams.values():
        assert len(team.roster) == rules.roster.starters
        assert len(team.senior) <= rules.roster.senior_max
        assert len(team.academy) <= rules.roster.academy_max
        assert all(eligible_to_play(world.players[pid], rules) for pid in team.roster)
    for player in world.active_players():
        contract = player.contract
        if contract is not None and contract.type is ContractType.PRO:
            assert player.age >= rules.ages.pro_min
        for year in {stint.season for stint in player.history}:
            teams = {s.team_id for s in player.history if s.season == year}
            assert len(teams) <= rules.transfers.max_teams_per_season


def test_same_seed_same_season(season: tuple[Career, SeasonSummary]) -> None:
    career, summary = season
    again, summary_again = run_one_season(11)
    assert summary_again == summary
    assert {p.id: p.ratings for p in again.world.active_players()} == {
        p.id: p.ratings for p in career.world.active_players()
    }
