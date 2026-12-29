from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from tacsim.models.catalog import Role
from tacsim.schema.loader import DataSet, validate_data_dir

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def data() -> DataSet:
    report = validate_data_dir(DATA_DIR)
    assert report.errors == []
    return report.data


def test_content_counts(data: DataSet) -> None:
    assert len(data.agents) == 12
    assert len(data.maps) == 7  # the veto format needs a 7-map pool
    assert len(data.weapons) == 18
    assert len(data.shields) == 4
    assert len(data.teams) == 48
    assert data.tournaments is not None
    assert [event.id for event in data.tournaments.events] == [
        "tr_opening",
        "tr_premiere_1",
        "tr_shot_1",
        "tr_premiere_2",
        "tr_shot_2",
        "tr_sovereign",
    ]


def test_three_agents_per_role(data: DataSet) -> None:
    assert Counter(agent.role for agent in data.agents) == dict.fromkeys(Role, 3)


def test_tuning_matches_documented_ruleset(data: DataSet) -> None:
    # docs/formulas.md sections 2-4 (Valorant ruleset values).
    tuning = data.tuning
    assert tuning is not None
    assert tuning.economy.round_win == 3000
    assert tuning.economy.loss_streak == [1900, 2400, 2900]
    assert tuning.economy.cap == 9000
    assert tuning.round.round_clock_s == 100
    assert tuning.round.beacon_timer_s == 45
    assert tuning.match.rounds_to_win == 13


def test_weapon_prices_follow_ruleset(data: DataSet) -> None:
    prices = sorted(weapon.price for weapon in data.weapons)
    assert prices[0] == 0
    assert max(prices) == 4700
    assert {shield.cost for shield in data.shields} == {0, 400, 650, 1000}


def test_rosters_cover_every_role(data: DataSet) -> None:
    players = {player.id: player for player in data.players}
    for team in data.teams:
        roles = {players[player_id].primary_role for player_id in team.roster}
        assert roles == set(Role), team.id


def test_handles_are_unique_and_not_blocked(data: DataSet) -> None:
    assert data.names is not None
    handles = [player.handle.lower() for player in data.players]
    assert len(set(handles)) == len(handles)
    assert not set(handles) & set(data.names.blocked_handles)


def test_exported_schemas_cover_all_data_models() -> None:
    schemas_dir = DATA_DIR.parent / "docs" / "schemas"
    for name in ("rules.schema.json", "tuning.schema.json", "players.schema.json"):
        assert (schemas_dir / name).is_file()
