"""Load and validate the files in ``data/``, including cross-file checks."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, TypeAdapter, ValidationError

from tacsim.schema.circuit import TournamentsSchema
from tacsim.schema.content import AgentSchema, MapSchema, PlayerSchema, TeamSchema
from tacsim.schema.equipment import AgentMatchupsSchema, ShieldSchema, WeaponSchema
from tacsim.schema.rules import RulesSchema
from tacsim.schema.tuning import TuningSchema
from tacsim.schema.world import NamePoolsSchema, RandomEventSchema, SponsorSchema

AGENTS_FILE = "agents.json"
MAPS_FILE = "maps.json"
PLAYERS_FILE = "players.json"
TEAMS_FILE = "teams.json"
TUNING_FILE = "tuning.json"
WEAPONS_FILE = "weapons.json"
SHIELDS_FILE = "shields.json"
MATCHUPS_FILE = "agent_matchups.json"
TOURNAMENTS_FILE = "tournaments.json"
SPONSORS_FILE = "sponsors.json"
EVENTS_FILE = "events.json"
NAMES_FILE = "names/pools.json"
RULES_FILE = "rules.json"

REQUIRED_FILES = (
    TUNING_FILE,
    AGENTS_FILE,
    MAPS_FILE,
    WEAPONS_FILE,
    SHIELDS_FILE,
    MATCHUPS_FILE,
    TOURNAMENTS_FILE,
    SPONSORS_FILE,
    EVENTS_FILE,
    NAMES_FILE,
    RULES_FILE,
    TEAMS_FILE,
    PLAYERS_FILE,
)

_AGENTS = TypeAdapter(list[AgentSchema])
_MAPS = TypeAdapter(list[MapSchema])
_PLAYERS = TypeAdapter(list[PlayerSchema])
_TEAMS = TypeAdapter(list[TeamSchema])
_WEAPONS = TypeAdapter(list[WeaponSchema])
_SHIELDS = TypeAdapter(list[ShieldSchema])
_SPONSORS = TypeAdapter(list[SponsorSchema])
_EVENTS = TypeAdapter(list[RandomEventSchema])


@dataclass(slots=True)
class DataSet:
    tuning: TuningSchema | None = None
    agents: list[AgentSchema] = field(default_factory=list[AgentSchema])
    maps: list[MapSchema] = field(default_factory=list[MapSchema])
    players: list[PlayerSchema] = field(default_factory=list[PlayerSchema])
    teams: list[TeamSchema] = field(default_factory=list[TeamSchema])
    weapons: list[WeaponSchema] = field(default_factory=list[WeaponSchema])
    shields: list[ShieldSchema] = field(default_factory=list[ShieldSchema])
    matchups: AgentMatchupsSchema | None = None
    tournaments: TournamentsSchema | None = None
    sponsors: list[SponsorSchema] = field(default_factory=list[SponsorSchema])
    events: list[RandomEventSchema] = field(default_factory=list[RandomEventSchema])
    names: NamePoolsSchema | None = None
    rules: RulesSchema | None = None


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


def _list_parser[T](adapter: TypeAdapter[list[T]]) -> Callable[[str], list[T]]:
    return lambda text: adapter.validate_json(text, strict=True)


def _model_parser[M: BaseModel](model: type[M]) -> Callable[[str], M]:
    return lambda text: parse_model(model, text)


def validate_data_dir(data_dir: Path, *, require_world: bool = True) -> ValidationReport:
    """Validate every known file in ``data_dir`` and check references between them.

    ``require_world=False`` allows ``teams.json`` and ``players.json`` to be missing,
    which the world generator needs before it has written them.
    """
    report = ValidationReport(data=DataSet())
    data = report.data
    optional = () if require_world else (TEAMS_FILE, PLAYERS_FILE)

    for name in REQUIRED_FILES:
        if not (data_dir / name).is_file():
            if name in optional:
                report.notes.append(f"{name}: not generated yet")
            else:
                report.errors.append(f"{name}: required file is missing")

    def load[T](name: str, parse: Callable[[str], T]) -> T | None:
        path = data_dir / name
        if not path.is_file():
            return None
        try:
            return parse(path.read_text(encoding="utf-8"))
        except ValidationError as error:
            report.errors.extend(_format_error(name, error))
            return None

    data.tuning = load(TUNING_FILE, _model_parser(TuningSchema))
    data.agents = load(AGENTS_FILE, _list_parser(_AGENTS)) or []
    data.maps = load(MAPS_FILE, _list_parser(_MAPS)) or []
    data.players = load(PLAYERS_FILE, _list_parser(_PLAYERS)) or []
    data.teams = load(TEAMS_FILE, _list_parser(_TEAMS)) or []
    data.weapons = load(WEAPONS_FILE, _list_parser(_WEAPONS)) or []
    data.shields = load(SHIELDS_FILE, _list_parser(_SHIELDS)) or []
    data.matchups = load(MATCHUPS_FILE, _model_parser(AgentMatchupsSchema))
    data.tournaments = load(TOURNAMENTS_FILE, _model_parser(TournamentsSchema))
    data.sponsors = load(SPONSORS_FILE, _list_parser(_SPONSORS)) or []
    data.events = load(EVENTS_FILE, _list_parser(_EVENTS)) or []
    data.names = load(NAMES_FILE, _model_parser(NamePoolsSchema))
    data.rules = load(RULES_FILE, _model_parser(RulesSchema))

    report.errors.extend(check_references(data))
    return report


def check_references(data: DataSet) -> list[str]:
    """Return cross-file errors: duplicate IDs and references to unknown IDs."""
    return [
        *_duplicate_errors(data),
        *_agent_reference_errors(data),
        *_team_errors(data),
        *_equipment_errors(data),
        *_circuit_errors(data),
        *_age_errors(data),
    ]


def _duplicate_errors(data: DataSet) -> list[str]:
    collections: list[tuple[str, list[str]]] = [
        (AGENTS_FILE, [agent.id for agent in data.agents]),
        (MAPS_FILE, [game_map.id for game_map in data.maps]),
        (PLAYERS_FILE, [player.id for player in data.players]),
        (TEAMS_FILE, [team.id for team in data.teams]),
        (WEAPONS_FILE, [weapon.id for weapon in data.weapons]),
        (SHIELDS_FILE, [shield.id for shield in data.shields]),
        (SPONSORS_FILE, [sponsor.id for sponsor in data.sponsors]),
        (EVENTS_FILE, [event.id for event in data.events]),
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


def _equipment_errors(data: DataSet) -> list[str]:
    errors: list[str] = []
    if data.weapons:
        defaults = [weapon.id for weapon in data.weapons if weapon.default]
        if len(defaults) != 1:
            errors.append(f"{WEAPONS_FILE}: exactly one default weapon is required, got {defaults}")
    if data.shields and not any(shield.cost == 0 for shield in data.shields):
        errors.append(f"{SHIELDS_FILE}: a free 'no shield' entry is required")
    if data.matchups is not None and data.agents:
        agent_ids = {agent.id for agent in data.agents}
        referenced = [pair.agent for pair in data.matchups.pairs]
        referenced += [pair.opponent for pair in data.matchups.pairs]
        referenced += [agent for synergy in data.matchups.synergies for agent in synergy.agents]
        for agent_id in sorted(set(referenced) - agent_ids):
            errors.append(f"{MATCHUPS_FILE}: unknown agent '{agent_id}'")
    return errors


def _circuit_errors(data: DataSet) -> list[str]:
    errors: list[str] = []
    if data.tournaments is None:
        return errors
    event_ids = {event.id for event in data.tournaments.events}
    for sponsor in data.sponsors:
        for clause in sponsor.clauses:
            if clause.event is not None and clause.event not in event_ids:
                errors.append(f"{SPONSORS_FILE}: {sponsor.id} references unknown event")
    if data.teams:
        per_region = Counter(team.region.value for team in data.teams)
        expected = data.tournaments.teams_per_region
        for region, count in sorted(per_region.items()):
            if count != expected:
                errors.append(
                    f"{TEAMS_FILE}: region {region} has {count} teams, expected {expected}"
                )
    return errors


def _age_errors(data: DataSet) -> list[str]:
    """Contracted players must have reached the minimum professional age."""
    if data.rules is None:
        return []
    minimum = data.rules.ages.pro_min
    return [
        f"{PLAYERS_FILE}: {player.id} is {player.age} but has a pro contract (minimum {minimum})"
        for player in data.players
        if player.contract is not None and player.age < minimum
    ]
