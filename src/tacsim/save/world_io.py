"""World state to and from plain JSON data, with a versioned envelope and migrations.

Every schema change bumps ``SAVE_VERSION`` and registers a migration from the previous
version (CLAUDE.md section 9). Integers stay integers and floats round-trip exactly.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from tacsim.models.catalog import Region, Role, Trait
from tacsim.models.world import (
    Contract,
    ContractType,
    PlayerRecord,
    Stint,
    TeamRecord,
    TrainingFocus,
    WorldState,
)

SAVE_VERSION = 1
FORMAT = "tacsim-save"

#: version -> function that upgrades a save dict from that version to version + 1
MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}


class SaveError(ValueError):
    """The save file is not a tacsim save, or comes from a newer game version."""


def world_to_data(world: WorldState) -> dict[str, Any]:
    data = asdict(world)
    data["players"] = [asdict(world.players[key]) for key in sorted(world.players)]
    data["teams"] = [asdict(world.teams[key]) for key in sorted(world.teams)]
    return data


def _contract(data: dict[str, Any] | None) -> Contract | None:
    if data is None:
        return None
    return Contract(
        type=ContractType(data["type"]),
        team_id=data["team_id"],
        wage=data["wage"],
        start_season=data["start_season"],
        end_season=data["end_season"],
        release_clause=data["release_clause"],
    )


def _player(data: dict[str, Any]) -> PlayerRecord:
    return PlayerRecord(
        id=data["id"],
        handle=data["handle"],
        name=data["name"],
        nationality=data["nationality"],
        region=Region(data["region"]),
        primary_role=Role(data["primary_role"]),
        secondary_role=Role(data["secondary_role"]) if data["secondary_role"] else None,
        age=data["age"],
        ratings=dict(data["ratings"]),
        hidden=dict(data["hidden"]),
        start_potential=data["start_potential"],
        mastery=dict(data["mastery"]),
        traits=tuple(Trait(trait) for trait in data["traits"]),
        form=data["form"],
        morale=data["morale"],
        fatigue=data["fatigue"],
        contract=_contract(data["contract"]),
        retired=data["retired"],
        last_move_window=data["last_move_window"],
        move_seasons=list(data["move_seasons"]),
        history=[Stint(s["season"], s["team_id"], s["age"]) for s in data["history"]],
        potential_change_season=data["potential_change_season"],
        period_maps=data["period_maps"],
        period_rating_total=data["period_rating_total"],
        season_maps=data["season_maps"],
    )


def _team(data: dict[str, Any]) -> TeamRecord:
    return TeamRecord(
        id=data["id"],
        name=data["name"],
        tag=data["tag"],
        region=Region(data["region"]),
        reputation=data["reputation"],
        funds=data["funds"],
        roster=list(data["roster"]),
        bench=list(data["bench"]),
        academy=list(data["academy"]),
        aggression=data["aggression"],
        tempo=data["tempo"],
        utility_reliance=data["utility_reliance"],
        training_focus=TrainingFocus(data["training_focus"]),
    )


def world_from_data(data: dict[str, Any]) -> WorldState:
    return WorldState(
        seed=data["seed"],
        season=data["season"],
        week=data["week"],
        players={item["id"]: _player(item) for item in data["players"]},
        teams={item["id"]: _team(item) for item in data["teams"]},
        starting_pool=data["starting_pool"],
        next_player_number=data["next_player_number"],
        news=list(data["news"]),
    )


def wrap(payload: dict[str, Any]) -> dict[str, Any]:
    return {"format": FORMAT, "version": SAVE_VERSION, **payload}


def unwrap(data: dict[str, Any]) -> dict[str, Any]:
    """Check the envelope and apply migrations up to the current version."""
    if data.get("format") != FORMAT:
        raise SaveError("not a tacsim save file")
    version = data.get("version")
    if not isinstance(version, int) or version < 1:
        raise SaveError(f"invalid save version {version!r}")
    if version > SAVE_VERSION:
        raise SaveError(f"save version {version} is newer than this game ({SAVE_VERSION})")
    while version < SAVE_VERSION:
        data = MIGRATIONS[version](data)
        version += 1
        data["version"] = version
    return data


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8", newline="\n")


def read_json(path: Path) -> dict[str, Any]:
    data: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SaveError("save file must contain a JSON object")
    return data  # pyright: ignore[reportUnknownVariableType]
