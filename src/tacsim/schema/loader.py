"""Load and validate the files in ``data/``, including cross-file checks."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, TypeAdapter, ValidationError

from tacsim.schema.content import AgentSchema, MapSchema, PlayerSchema, TeamSchema
from tacsim.schema.tuning import TuningSchema

AGENTS_FILE = "agents.json"
MAPS_FILE = "maps.json"
PLAYERS_FILE = "players.json"
TEAMS_FILE = "teams.json"
TUNING_FILE = "tuning.json"

REQUIRED_FILES = (TUNING_FILE, AGENTS_FILE, MAPS_FILE)
OPTIONAL_FILES = (PLAYERS_FILE, TEAMS_FILE)  # generated or authored in M1

_AGENTS = TypeAdapter(list[AgentSchema])
_MAPS = TypeAdapter(list[MapSchema])
_PLAYERS = TypeAdapter(list[PlayerSchema])
_TEAMS = TypeAdapter(list[TeamSchema])


@dataclass(slots=True)
class DataSet:
    tuning: TuningSchema | None = None
    agents: list[AgentSchema] = field(default_factory=list[AgentSchema])
    maps: list[MapSchema] = field(default_factory=list[MapSchema])
    players: list[PlayerSchema] = field(default_factory=list[PlayerSchema])
    teams: list[TeamSchema] = field(default_factory=list[TeamSchema])


@dataclass(slots=True)
class ValidationReport:
    data: DataSet
    errors: list[str] = field(default_factory=list[str])
    notes: list[str] = field(default_factory=list[str])

    @property
    def ok(self) -> bool:
        return not self.errors


def _format_error(file_name: str, error: ValidationError) -> list[str]:
    lines: list[str] = []
    for item in error.errors():
        location = ".".join(str(part) for part in item["loc"]) or "<root>"
        lines.append(f"{file_name}: {location}: {item['msg']}")
    return lines


def parse_model[M: BaseModel](model: type[M], text: str) -> M:
    """Validate one JSON document against a schema model (strict JSON mode)."""
    return model.model_validate_json(text)


def _duplicates(ids: list[str]) -> list[str]:
    return sorted(identifier for identifier, count in Counter(ids).items() if count > 1)


def validate_data_dir(data_dir: Path) -> ValidationReport:
    """Validate every known file in ``data_dir`` and check references between them."""
    report = ValidationReport(data=DataSet())
    data = report.data

    for name in REQUIRED_FILES:
        if not (data_dir / name).is_file():
            report.errors.append(f"{name}: required file is missing")
    for name in OPTIONAL_FILES:
        if not (data_dir / name).is_file():
            report.notes.append(f"{name}: not present yet (optional in M0)")

    def load[T](name: str, parse: Callable[[str], T]) -> T | None:
        path = data_dir / name
        if not path.is_file():
            return None
        try:
            return parse(path.read_text(encoding="utf-8"))
        except ValidationError as error:
            report.errors.extend(_format_error(name, error))
            return None

    data.tuning = load(TUNING_FILE, lambda text: parse_model(TuningSchema, text))
    data.agents = load(AGENTS_FILE, lambda text: _AGENTS.validate_json(text, strict=True)) or []
    data.maps = load(MAPS_FILE, lambda text: _MAPS.validate_json(text, strict=True)) or []
    data.players = load(PLAYERS_FILE, lambda text: _PLAYERS.validate_json(text, strict=True)) or []
    data.teams = load(TEAMS_FILE, lambda text: _TEAMS.validate_json(text, strict=True)) or []

    report.errors.extend(check_references(data))
    return report


def check_references(data: DataSet) -> list[str]:
    """Return cross-file errors: duplicate IDs and references to unknown IDs."""
    return [*_duplicate_errors(data), *_agent_reference_errors(data), *_team_errors(data)]


def _duplicate_errors(data: DataSet) -> list[str]:
    collections: list[tuple[str, list[str]]] = [
        (AGENTS_FILE, [agent.id for agent in data.agents]),
        (MAPS_FILE, [game_map.id for game_map in data.maps]),
        (PLAYERS_FILE, [player.id for player in data.players]),
        (TEAMS_FILE, [team.id for team in data.teams]),
    ]
    return [
        f"{file_name}: duplicate id '{duplicate}'"
        for file_name, ids in collections
        for duplicate in _duplicates(ids)
    ]


def _agent_reference_errors(data: DataSet) -> list[str]:
    errors: list[str] = []
    agent_ids = {agent.id for agent in data.agents}
    for game_map in data.maps:
        for agent_id in sorted(game_map.agent_affinity):
            if agent_id not in agent_ids:
                errors.append(f"{MAPS_FILE}: {game_map.id} references unknown agent '{agent_id}'")

    for player in data.players:
        for entry in player.agent_pool:
            if data.agents and entry.agent_id not in agent_ids:
                errors.append(
                    f"{PLAYERS_FILE}: {player.id} references unknown agent '{entry.agent_id}'"
                )
    return errors


def _team_errors(data: DataSet) -> list[str]:
    errors: list[str] = []
    player_ids = {player.id for player in data.players}
    membership: dict[str, str] = {}
    for team in data.teams:
        for player_id in [*team.roster, *team.bench]:
            if data.players and player_id not in player_ids:
                errors.append(f"{TEAMS_FILE}: {team.id} references unknown player '{player_id}'")
            if player_id in membership:
                errors.append(
                    f"{TEAMS_FILE}: player '{player_id}' is on both "
                    f"{membership[player_id]} and {team.id}"
                )
            membership[player_id] = team.id

    for player in data.players:
        if player.contract is None or not data.teams:
            continue
        team_id = membership.get(player.id)
        if team_id != player.contract.team_id:
            errors.append(
                f"{PLAYERS_FILE}: {player.id} has a contract with {player.contract.team_id} "
                f"but is listed on {team_id or 'no team'}"
            )
    return errors
