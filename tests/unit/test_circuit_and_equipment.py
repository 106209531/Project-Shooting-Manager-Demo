from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from tacsim.schema.circuit import TournamentsSchema
from tacsim.schema.equipment import AgentMatchupsSchema, WeaponSchema
from tacsim.schema.loader import parse_model

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture
def circuit() -> dict[str, Any]:
    return json.loads((DATA_DIR / "tournaments.json").read_text(encoding="utf-8"))


def parse_circuit(data: dict[str, Any]) -> TournamentsSchema:
    return parse_model(TournamentsSchema, json.dumps(data))


def test_committed_circuit_is_valid(circuit: dict[str, Any]) -> None:
    parsed = parse_circuit(circuit)
    assert parsed.circuit.code == "ZPC"
    sovereign = parsed.events[-1]
    assert sovereign.name == "ZPC Sovereign"
    assert sovereign.teams == 16


def test_calendar_gap_is_rejected(circuit: dict[str, Any]) -> None:
    data = copy.deepcopy(circuit)
    del data["calendar"][2]  # removes week 8
    with pytest.raises(ValidationError, match="gap or overlap"):
        parse_circuit(data)


def test_qualification_slots_must_match_team_count(circuit: dict[str, Any]) -> None:
    data = copy.deepcopy(circuit)
    data["events"][1]["qualification"][0]["places"] = [1, 2, 3]
    with pytest.raises(ValidationError, match="slots per region"):
        parse_circuit(data)


def test_prize_split_must_sum_to_100(circuit: dict[str, Any]) -> None:
    data = copy.deepcopy(circuit)
    data["events"][0]["prize"]["split_percent"] = [50, 30, 10]
    with pytest.raises(ValidationError, match="sum to 100"):
        parse_circuit(data)


def test_qualifying_from_a_later_event_is_rejected(circuit: dict[str, Any]) -> None:
    data = copy.deepcopy(circuit)
    data["events"][1]["qualification"][0]["source"] = "tr_shot_2"
    with pytest.raises(ValidationError, match="ends later"):
        parse_circuit(data)


def test_weapon_price_must_fit_its_class() -> None:
    weapon = {
        "id": "w_test",
        "name": "Test",
        "weapon_class": "rifle",
        "price": 500,
        "strength": 0.5,
        "range_profile": "mid",
        "armor_penetration": 0.5,
    }
    with pytest.raises(ValidationError, match="costs 2050 to 2900"):
        parse_model(WeaponSchema, json.dumps(weapon))


def test_synergy_cannot_use_multiplier_stats() -> None:
    data = {
        "pairs": [],
        "synergies": [
            {"agents": ["a_x", "a_y"], "stat": "ability_cost", "value": 0.9, "reason": "test"}
        ],
    }
    with pytest.raises(ValidationError, match="additive"):
        parse_model(AgentMatchupsSchema, json.dumps(data))
