from __future__ import annotations

import json
from pathlib import Path

import pytest

from tacsim.core.rng import Rng
from tacsim.schema.loader import DataSet, validate_data_dir
from tacsim.worldgen.generator import DEFAULT_SEED, generate_world, int_normal, prospect_profile

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def inputs() -> DataSet:
    data = validate_data_dir(DATA_DIR, require_world=False).data
    assert data.names is not None
    return data


def render(items: list[dict[str, object]]) -> str:
    # Must match tools/generate_world.py.
    return json.dumps(items, indent=2, ensure_ascii=False) + "\n"


def test_same_seed_same_world(inputs: DataSet) -> None:
    assert inputs.names is not None
    first = generate_world(inputs.names, inputs.agents, seed=99)
    second = generate_world(inputs.names, inputs.agents, seed=99)
    assert render(first.players) == render(second.players)
    assert render(first.teams) == render(second.teams)


def test_different_seed_different_world(inputs: DataSet) -> None:
    assert inputs.names is not None
    first = generate_world(inputs.names, inputs.agents, seed=1)
    second = generate_world(inputs.names, inputs.agents, seed=2)
    assert render(first.players) != render(second.players)


def test_committed_world_is_up_to_date(inputs: DataSet) -> None:
    # Also proves generation is identical on every CI platform.
    assert inputs.names is not None
    assert inputs.rules is not None
    world = generate_world(
        inputs.names, inputs.agents, seed=DEFAULT_SEED, prospects=prospect_profile(inputs.rules)
    )
    assert (DATA_DIR / "teams.json").read_text(encoding="utf-8") == render(world.teams)
    assert (DATA_DIR / "players.json").read_text(encoding="utf-8") == render(world.players)


def test_world_shape(inputs: DataSet) -> None:
    assert inputs.names is not None
    assert inputs.rules is not None
    world = generate_world(
        inputs.names, inputs.agents, seed=7, prospects=prospect_profile(inputs.rules)
    )
    assert len(world.teams) == 48
    assert len(world.players) == 48 * 6 + 4 * 12 + 4 * 6
    for player in world.players:
        if player["contract"] is not None or player["age"] >= 18:
            assert player["age"] >= 18
        else:
            assert 16 <= player["age"] <= 17
    assert len({team["tag"] for team in world.teams}) == 48
    assert len({team["name"] for team in world.teams}) == 48


def test_int_normal_is_centered() -> None:
    rng = Rng(5)
    values = [int_normal(rng, 1000, 100) for _ in range(5000)]
    mean = sum(values) / len(values)
    assert 990 < mean < 1010
    assert min(values) >= 1000 - 600
    assert max(values) <= 1000 + 600
