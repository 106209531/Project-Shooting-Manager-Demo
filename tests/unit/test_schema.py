from __future__ import annotations

import copy
import json
from typing import Any

import pytest
from pydantic import ValidationError

from tacsim.schema.content import AgentSchema, MapSchema, PlayerSchema, TeamSchema
from tacsim.schema.loader import DataSet, check_references, parse_model

EMBER: dict[str, Any] = {
    "id": "a_ember",
    "name": "Ember",
    "role": "vanguard",
    "abilities": [
        {
            "id": "scorch_wall",
            "type": "basic",
            "phase": "execute",
            "target": "enemy",
            "effects": [{"stat": "info", "op": "add", "value": -0.15}],
            "cost": 200,
            "max_charges": 2,
        },
        {
            "id": "flare_dash",
            "type": "signature",
            "phase": "engagement",
            "target": "self",
            "effects": [{"stat": "first_contact_edge", "op": "add", "value": 0.25}],
            "free_charges_per_round": 1,
        },
        {
            "id": "inferno_rush",
            "type": "ultimate",
            "phase": "execute",
            "target": "team",
            "effects": [{"stat": "execute_edge", "op": "add", "value": 0.4}],
            "ult_points": 7,
        },
    ],
}

PLAYER: dict[str, Any] = {
    "id": "p_0001",
    "handle": "Sorrel",
    "name": "Sorrel Vanterra",
    "age": 21,
    "nationality": "VN",
    "region": "EA",
    "primary_role": "vanguard",
    "secondary_role": "seeker",
    "attributes": {
        "aim": 15.6,
        "reflexes": 16.05,
        "game_sense": 14.2,
        "positioning": 13.75,
        "utility": 12.8,
        "clutch": 15,
        "communication": 13.15,
        "mentality": 14,
        "consistency": 12.4,
    },
    "hidden": {
        "potential": 17.5,
        "injury_proneness": 6,
        "professionalism": 14.4,
        "ambition": 16,
        "loyalty": 9,
    },
    "agent_pool": [{"agent_id": "a_ember", "mastery": 16.4}],
    "traits": ["entry_fragger"],
    "contract": {
        "team_id": "t_0003",
        "wage": 4000,
        "start": "2026-01-01",
        "end": "2027-12-31",
        "release_clause": 120000,
    },
}


def agent(data: dict[str, Any]) -> AgentSchema:
    return parse_model(AgentSchema, json.dumps(data))


def test_valid_agent() -> None:
    assert agent(EMBER).id == "a_ember"


def test_agent_needs_two_skills_and_one_ultimate() -> None:
    three_skills = copy.deepcopy(EMBER)
    extra = copy.deepcopy(three_skills["abilities"][0])
    extra["id"] = "extra_skill"
    three_skills["abilities"].insert(0, extra)
    with pytest.raises(ValidationError):
        agent(three_skills)

    two_basics = copy.deepcopy(EMBER)
    two_basics["abilities"][1] = {**two_basics["abilities"][0], "id": "second_basic"}
    with pytest.raises(ValidationError, match="exactly one basic"):
        agent(two_basics)


def test_unknown_stat_is_rejected() -> None:
    data = copy.deepcopy(EMBER)
    data["abilities"][2]["effects"] = [{"stat": "round_win", "op": "add", "value": 0.1}]
    with pytest.raises(ValidationError):
        agent(data)


def test_mul_on_logit_stat_is_rejected() -> None:
    data = copy.deepcopy(EMBER)
    data["abilities"][0]["effects"] = [{"stat": "duel_edge", "op": "mul", "value": 1.1}]
    with pytest.raises(ValidationError, match="only allows op 'add'"):
        agent(data)


def test_basic_skill_needs_cost() -> None:
    data = copy.deepcopy(EMBER)
    del data["abilities"][0]["cost"]
    with pytest.raises(ValidationError, match="needs 'cost'"):
        agent(data)


def test_valid_player_and_rating_rules() -> None:
    assert parse_model(PlayerSchema, json.dumps(PLAYER)).attributes.reflexes == 16.05

    bad = copy.deepcopy(PLAYER)
    bad["attributes"]["aim"] = 15.555
    with pytest.raises(ValidationError, match="at most 2 decimals"):
        parse_model(PlayerSchema, json.dumps(bad))

    bad["attributes"]["aim"] = 21
    with pytest.raises(ValidationError):
        parse_model(PlayerSchema, json.dumps(bad))


def test_unknown_fields_are_rejected() -> None:
    data = {**PLAYER, "favorite_color": "blue"}
    with pytest.raises(ValidationError):
        parse_model(PlayerSchema, json.dumps(data))


def test_map_sites_must_match_profiles() -> None:
    data: dict[str, Any] = {
        "id": "m_test",
        "name": "Test",
        "sites": 3,
        "attacker_bias": 0.5,
        "tags": ["tight"],
        "role_affinity": {"vanguard": 0, "warden": 0, "seeker": 0, "anchor": 0},
        "site_profiles": [
            {"id": "A", "openness": 0.5, "retake_difficulty": 0.5},
            {"id": "B", "openness": 0.5, "retake_difficulty": 0.5},
        ],
    }
    with pytest.raises(ValidationError, match="site_profiles"):
        parse_model(MapSchema, json.dumps(data))


def test_cross_file_references() -> None:
    team = parse_model(
        TeamSchema,
        json.dumps(
            {
                "id": "t_0003",
                "name": "Nightfall Collective",
                "tag": "NFC",
                "region": "EA",
                "reputation": 62,
                "budget": 850000,
                "roster": ["p_0001", "p_0002", "p_0003", "p_0004", "p_0005"],
                "playstyle": {"aggression": 0.6, "tempo": 0.7, "utility_reliance": 0.5},
            }
        ),
    )
    data = DataSet(
        agents=[agent(EMBER)],
        players=[parse_model(PlayerSchema, json.dumps(PLAYER))],
        teams=[team, team],
    )
    errors = check_references(data)
    assert any("duplicate id 't_0003'" in error for error in errors)
    assert any("unknown player 'p_0002'" in error for error in errors)
    assert any("on both" in error for error in errors)
