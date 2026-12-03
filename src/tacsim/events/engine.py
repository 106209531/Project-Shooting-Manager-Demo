"""Random events: each week, something may happen at each club (docs/management.md
section 10).

Every club rolls ``team_chance_percent`` once a week. On a hit, one event is drawn by
weight among those whose conditions hold: a player event for a random qualifying senior
player, or a team event for the club. Effects apply at once:
- ``available`` -1 keeps the player out for ``duration_weeks`` (injury, visa trouble);
- ``morale``, ``form``, ``fatigue`` change the player (or every starter for team events);
  morale and form drift back by themselves, so their duration is how long the event is
  remembered in the message, not a timer;
- ``reputation`` on a player brings the club fans; on a team, it changes its reputation;
- ``chemistry`` moves every starter's morale by ``chemistry_morale_percent`` of it;
- ``funds`` is paid to (or taken from) the club and booked as a sponsor bonus.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from tacsim.core.rng import Rng
from tacsim.management import finance as money
from tacsim.models.events import EventCondition, RandomEvent
from tacsim.models.finance import Category, FinanceState
from tacsim.models.rules import Rules
from tacsim.models.world import PlayerRecord, TeamRecord, WorldState

MORALE_MIN, MORALE_MAX = 0, 100
FATIGUE_MAX = 100


@dataclass(frozen=True, slots=True)
class EventOutcome:
    event: RandomEvent
    team_id: str
    player_id: str | None


def _player_value(player: PlayerRecord, field: str) -> float:
    if field == "available":
        return 1.0 if player.unavailable_weeks == 0 else 0.0
    return float(getattr(player, field, 0))


def _team_value(world: WorldState, finance: FinanceState, team: TeamRecord, field: str) -> float:
    starters = [world.players[pid] for pid in team.roster]
    if field == "reputation":
        return float(team.reputation)
    if field == "funds":
        return float(team.funds)
    if field in ("morale", "fatigue", "form", "chemistry") and starters:
        key = "morale" if field == "chemistry" else field
        return sum(float(getattr(p, key)) for p in starters) / len(starters)
    return 0.0


def _holds(conditions: Sequence[EventCondition], value_of: dict[str, float]) -> bool:
    return all(condition.holds(value_of[condition.field]) for condition in conditions)


def _candidates(
    world: WorldState, finance: FinanceState, team: TeamRecord, events: Sequence[RandomEvent]
) -> list[tuple[RandomEvent, str | None]]:
    """Every (event, player) that could happen at this club right now."""
    found: list[tuple[RandomEvent, str | None]] = []
    for event in events:
        fields = {c.field for c in event.conditions}
        if event.scope == "team":
            values = {f: _team_value(world, finance, team, f) for f in fields}
            if _holds(event.conditions, values):
                found.append((event, None))
            continue
        for player_id in team.senior:
            player = world.players[player_id]
            values = {f: _player_value(player, f) for f in fields}
            if _holds(event.conditions, values):
                found.append((event, player_id))
    return found


def _apply(
    world: WorldState,
    finance: FinanceState,
    team: TeamRecord,
    event: RandomEvent,
    *,
    player_id: str | None,
    rules: Rules,
) -> None:
    settings = rules.events
    targets = [world.players[player_id]] if player_id else [world.players[p] for p in team.roster]
    for effect in event.effects:
        change = effect.change
        if effect.field == "available":
            for player in targets:
                if change < 0:
                    player.unavailable_weeks = max(player.unavailable_weeks, effect.duration_weeks)
        elif effect.field == "morale":
            for player in targets:
                player.morale = max(MORALE_MIN, min(MORALE_MAX, player.morale + round(change)))
        elif effect.field == "form":
            for player in targets:
                player.form = max(-1.0, min(1.0, player.form + change))
        elif effect.field == "fatigue":
            for player in targets:
                player.fatigue = max(0, min(FATIGUE_MAX, player.fatigue + round(change)))
        elif effect.field == "chemistry":
            shift = round(change * settings.chemistry_morale_percent / 100)
            for player in [world.players[p] for p in team.roster]:
                player.morale = max(MORALE_MIN, min(MORALE_MAX, player.morale + shift))
        elif effect.field == "reputation":
            if player_id is not None:
                finance.teams[team.id].fans += round(change * settings.player_reputation_fans)
            else:
                team.reputation = max(
                    settings.team_reputation_min,
                    min(settings.team_reputation_max, team.reputation + round(change)),
                )
        elif effect.field == "funds":
            money.book(team, finance.teams[team.id], Category.SPONSOR_BONUS, round(change))


def weekly_events(
    world: WorldState,
    finance: FinanceState,
    events: Sequence[RandomEvent],
    rng: Rng,
    rules: Rules,
) -> list[EventOutcome]:
    """Roll this week's events for every club, in id order."""
    outcomes: list[EventOutcome] = []
    if not events:
        return outcomes
    for team_id in sorted(world.teams):
        team = world.teams[team_id]
        if not rng.chance(rules.events.team_chance_percent / 100):
            continue
        candidates = _candidates(world, finance, team, events)
        if not candidates:
            continue
        event, player_id = candidates[rng.weighted_index([e.weight for e, _ in candidates])]
        _apply(world, finance, team, event, player_id=player_id, rules=rules)
        outcomes.append(EventOutcome(event, team_id, player_id))
    return outcomes


def heal(world: WorldState) -> list[str]:
    """A week passes for injured players. Returns the ones fit again."""
    healed: list[str] = []
    for player in world.active_players():
        if player.unavailable_weeks > 0:
            player.unavailable_weeks -= 1
            if player.unavailable_weeks == 0:
                healed.append(player.id)
    return healed
