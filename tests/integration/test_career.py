"""Career seasons on the real ZPC circuit, and save/load (20 seasons: tools/career_sim.py)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tacsim.career.persistence import career_to_data, load_career, save_career
from tacsim.career.season import Career, SeasonSummary
from tacsim.management.contracts import eligible_to_play
from tacsim.models.world import ContractType
from tacsim.save.world_io import SAVE_VERSION, SaveError, unwrap, world_to_data
from tacsim.schema.loader import DataSet, validate_data_dir

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def data() -> DataSet:
    return validate_data_dir(DATA_DIR).data


@pytest.fixture(scope="module")
def season(data: DataSet) -> tuple[Career, SeasonSummary]:
    career = Career(data, 11, workers=1)
    return career, career.run_seasons(1)[-1]


def test_full_circuit_year(season: tuple[Career, SeasonSummary]) -> None:
    career, summary = season
    assert career.world.season == summary.season + 1
    events = {key.split(":")[0] for key in summary.champions}
    assert events == {event.id for event in career.circuit_rules.events}
    assert len([k for k in summary.champions if k.startswith("tr_shot_1:")]) == 4
    last = career.circuit_history[-1]
    assert len(last.placements["tr_sovereign"]["INTL"]) == 16
    assert sum(last.points.values()) > 0
    assert career.circuit.previous_points == last.points
    assert summary.series > 400


def test_rules_hold_after_a_season(season: tuple[Career, SeasonSummary]) -> None:
    career = season[0]
    world, rules = career.world, career.rules
    for team in world.teams.values():
        assert len(team.roster) == rules.roster.starters
        assert len(team.senior) <= rules.roster.senior_max
        assert len(team.academy) <= rules.roster.academy_max
        assert all(eligible_to_play(world.players[pid], rules) for pid in team.roster)
        assert 0 <= team.reputation <= 100
    for player in world.active_players():
        contract = player.contract
        if contract is not None and contract.type is ContractType.PRO:
            assert player.age >= rules.ages.pro_min
        for year in {stint.season for stint in player.history}:
            teams = {s.team_id for s in player.history if s.season == year}
            assert len(teams) <= rules.transfers.max_teams_per_season


def advance(career: Career, weeks: int) -> None:
    for _ in range(weeks):
        career.advance_week()


def test_save_and_load_mid_event_continues_identically(data: DataSet, tmp_path: Path) -> None:
    original = Career(data, 5, workers=1)
    advance(original, 13)  # week 14 is inside ZPC Shot 1's group stage
    assert original.runners, "an event should be in progress"
    path = tmp_path / "career.json"
    save_career(original, path)
    loaded = load_career(data, path)
    assert career_to_data(loaded) == career_to_data(original)
    advance(original, 4)
    advance(loaded, 4)
    assert world_to_data(loaded.world) == world_to_data(original.world)
    assert career_to_data(loaded) == career_to_data(original)


def test_save_versioning(data: DataSet) -> None:
    saved = career_to_data(Career(data, 1, workers=1))
    assert saved["version"] == SAVE_VERSION
    with pytest.raises(SaveError, match="newer"):
        unwrap({**saved, "version": SAVE_VERSION + 1})
    with pytest.raises(SaveError, match="not a tacsim save"):
        unwrap({"version": 1})
    json.dumps(saved)  # plain JSON
