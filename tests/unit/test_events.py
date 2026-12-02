from __future__ import annotations

from pathlib import Path

import pytest

from tacsim.ai.series import play_series, veto
from tacsim.competition.events import (
    SeasonCircuit,
    avoid_same_region_openers,
    qualify,
    rewards,
    run_event,
)
from tacsim.competition.formats import drain
from tacsim.core.rng import Rng
from tacsim.models.catalog import Region
from tacsim.models.circuit import Circuit
from tacsim.schema.convert import build_circuit
from tacsim.schema.loader import validate_data_dir
from tests.conftest import World
from tests.unit.test_formats import seed_wins

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def circuit() -> Circuit:
    data = validate_data_dir(DATA_DIR).data
    assert data.tournaments is not None
    return build_circuit(data.tournaments)


def regional_teams() -> dict[Region, list[str]]:
    return {region: [f"{region.value}{index:02d}" for index in range(1, 13)] for region in Region}


def region_map() -> dict[str, Region]:
    return {team: region for region, teams in regional_teams().items() for team in teams}


def test_every_event_ranks_all_its_teams(circuit: Circuit) -> None:
    regions = region_map()
    season = SeasonCircuit(2027)
    by_region = regional_teams()
    for event in circuit.events:
        if event.regional:
            for region, teams in by_region.items():
                result = drain(run_event(event, teams, regions), seed_wins)
                assert sorted(result.order) == sorted(teams)
                season.placements.setdefault(event.id, {})[region.value] = result.order
                for team, points in rewards(event, result.order, circuit).points.items():
                    season.points[team] = season.points.get(team, 0) + points
        else:
            seeded = qualify(event, season, by_region, {})
            assert len(seeded) == event.teams == len(set(seeded))
            result = drain(run_event(event, seeded, regions), seed_wins)
            assert sorted(result.order) == sorted(seeded)


def test_sovereign_takes_four_per_region(circuit: Circuit) -> None:
    by_region = regional_teams()
    season = SeasonCircuit(2027)
    for event_id in ("tr_opening", "tr_shot_1", "tr_shot_2"):
        for region, teams in by_region.items():
            season.placements.setdefault(event_id, {})[region.value] = list(teams)
    season.points = {by_region[Region.NORTHERN_REACH][9]: 50}  # a 10th place with most CP
    seeded = qualify(circuit.event("tr_sovereign"), season, by_region, {})
    for teams in by_region.values():
        assert sum(team in teams for team in seeded) == 4
    assert by_region[Region.NORTHERN_REACH][9] in seeded  # qualified on Circuit Points
    assert seeded[:4] == sorted(seeded[:4], key=lambda t: -season.points.get(t, 0))


def test_openers_avoid_same_region() -> None:
    regions = {
        "a1": Region.NORTHERN_REACH,
        "a2": Region.NORTHERN_REACH,
        "b1": Region.EASTERN_ARCHIPELAGO,
        "b2": Region.EASTERN_ARCHIPELAGO,
    }
    order = avoid_same_region_openers(["a1", "b1", "b2", "a2"], regions)
    assert regions[order[0]] != regions[order[3]]
    assert regions[order[1]] != regions[order[2]]


def test_rewards(circuit: Circuit) -> None:
    opening = circuit.event("tr_opening")
    order = [f"t{index:02d}" for index in range(1, 13)]
    result = rewards(opening, order, circuit)
    assert result.points["t01"] == 3 and result.points["t05"] == 0
    assert sum(result.prize.values()) == opening.prize_pool
    assert result.reputation["t01"] == 4 and result.reputation["t12"] == -2
    sovereign = circuit.event("tr_sovereign")
    world = rewards(sovereign, [f"s{index:02d}" for index in range(1, 17)], circuit)
    assert world.points["s01"] == 5 + sovereign.attended_points
    assert world.points["s16"] == sovereign.attended_points


def test_veto_uses_every_map_once() -> None:
    pool = [f"m_{index}" for index in range(7)]
    prefs = {"A": dict.fromkeys(pool, 1000), "B": dict.fromkeys(pool, 1000)}
    for best_of, maps in ((1, 1), (3, 3), (5, 5)):
        order, steps = veto("A", "B", prefs, pool=pool, best_of=best_of, rng=Rng(best_of))
        assert len(steps) == 7 and len({s.map_id for s in steps}) == 7
        assert len(order) == maps
        assert order[-1][1] is None  # decider last


def test_series_winner_takes_majority(world: World) -> None:
    a, b = world.teams["t_0001"], world.teams["t_0002"]
    result = play_series(world.content, a, b, best_of=3, rng=Rng(8))
    assert result.winner_maps == 2 and result.loser_maps <= 1
    assert len(result.maps) == result.winner_maps + result.loser_maps
    again = play_series(world.content, a, b, best_of=3, rng=Rng(8))
    assert again == result
