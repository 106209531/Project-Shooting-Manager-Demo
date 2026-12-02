"""Build the mutable career world from validated data files."""

from __future__ import annotations

import json
from typing import Any

from tacsim.core.ratings import parse_rating
from tacsim.models.world import (
    Contract,
    ContractType,
    PlayerRecord,
    Stint,
    TeamRecord,
    WorldState,
)
from tacsim.schema.content import PlayerSchema, TeamSchema
from tacsim.schema.loader import DataSet, parse_model

FIRST_SEASON = 2027


def player_record(schema: PlayerSchema) -> PlayerRecord:
    ratings = {name: parse_rating(value) for name, value in schema.attributes.model_dump().items()}
    hidden = {name: parse_rating(value) for name, value in schema.hidden.model_dump().items()}
    contract = None
    history: list[Stint] = []
    if schema.contract is not None:
        start, end = schema.contract.start.year, schema.contract.end.year
        contract = Contract(
            type=ContractType.PRO,
            team_id=schema.contract.team_id,
            wage=schema.contract.wage,
            start_season=start,
            end_season=end,
            release_clause=schema.contract.release_clause,
        )
        history.append(Stint(start, schema.contract.team_id, schema.age))
    return PlayerRecord(
        id=schema.id,
        handle=schema.handle,
        name=schema.name,
        nationality=schema.nationality,
        region=schema.region,
        primary_role=schema.primary_role,
        secondary_role=schema.secondary_role,
        age=schema.age,
        ratings=ratings,
        hidden=hidden,
        start_potential=hidden["potential"],
        mastery={entry.agent_id: parse_rating(entry.mastery) for entry in schema.agent_pool},
        traits=tuple(schema.traits),
        contract=contract,
        history=history,
    )


def player_record_from_dict(data: dict[str, Any]) -> PlayerRecord:
    """Validate a generated player (as produced by the world generator) and convert it."""
    return player_record(parse_model(PlayerSchema, json.dumps(data)))


def team_record(schema: TeamSchema) -> TeamRecord:
    return TeamRecord(
        id=schema.id,
        name=schema.name,
        tag=schema.tag,
        region=schema.region,
        reputation=schema.reputation,
        funds=schema.budget,
        roster=list(schema.roster),
        bench=list(schema.bench),
        aggression=schema.playstyle.aggression,
        tempo=schema.playstyle.tempo,
        utility_reliance=schema.playstyle.utility_reliance,
    )


def build_world(data: DataSet, seed: int, *, season: int = FIRST_SEASON) -> WorldState:
    players = {player.id: player_record(player) for player in data.players}
    teams = {team.id: team_record(team) for team in data.teams}
    highest = max((int(player_id[2:]) for player_id in players), default=0)
    return WorldState(
        seed=seed,
        season=season,
        week=1,
        players=players,
        teams=teams,
        starting_pool=len(players),
        next_player_number=highest + 1,
    )
