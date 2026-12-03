"""ZPC events: seeding, qualification, stage chaining, Circuit Points, prizes, reputation
(docs/competition.md). Pure logic: matches are played by whoever drives the generators.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from tacsim.competition.formats import (
    Outcome,
    Stage,
    StageResult,
    double_elimination,
    gsl_groups,
    round_robin_groups,
    snake_groups,
    swiss,
)
from tacsim.models.catalog import Region, StageFormat
from tacsim.models.circuit import CIRCUIT_POINTS_SOURCE, Circuit, EventDef, StageDef

INTERNATIONAL = "INTL"


@dataclass(frozen=True, slots=True)
class ExitRecord:
    """A team's last series in an event: how its run ended."""

    label: str
    won: bool
    opponent: str
    winner_maps: int
    loser_maps: int


@dataclass(slots=True)
class SeasonCircuit:
    """Results and Circuit Points of one season."""

    season: int
    placements: dict[str, dict[str, list[str]]] = field(
        default_factory=dict[str, dict[str, list[str]]]
    )
    points: dict[str, int] = field(default_factory=dict[str, int])
    previous_points: dict[str, int] = field(default_factory=dict[str, int])
    #: event id -> team id -> that team's last series in the event
    exits: dict[str, dict[str, ExitRecord]] = field(
        default_factory=dict[str, dict[str, ExitRecord]]
    )

    def place(self, event_id: str, group: str, team_id: str) -> int | None:
        order = self.placements.get(event_id, {}).get(group, [])
        return order.index(team_id) + 1 if team_id in order else None


# ------------------------------------------------------------------ stages


def _stage(stage: StageDef, teams: Sequence[str]) -> Stage:
    if stage.format is StageFormat.DOUBLE_ELIMINATION:
        return double_elimination(
            teams, best_of=stage.best_of, finals_best_of=stage.finals_best_of, byes=stage.byes
        )
    if stage.format is StageFormat.ROUND_ROBIN_GROUPS:
        return round_robin_groups(
            teams, groups=stage.groups, best_of=stage.best_of, advance=stage.advance
        )
    if stage.format is StageFormat.SWISS:
        return swiss(teams, best_of=stage.best_of)
    return gsl_groups(snake_groups(teams, stage.groups), best_of=stage.best_of)


def run_event(event: EventDef, seeded: Sequence[str], regions: Mapping[str, Region]) -> Stage:
    """Chain the event's stages. Returns the full final order (champion first).

    When a stage has fewer teams than are still in the event, the top seeds skip it and
    join the next stage directly (Premiere II: champions wait for the Swiss stage).
    """
    current = list(seeded)
    eliminated: list[str] = []
    for index, stage in enumerate(event.stages):
        direct = current[: len(current) - stage.teams] if stage.teams < len(current) else []
        playing = current[len(direct) :]
        if stage.format is StageFormat.DOUBLE_ELIMINATION and not event.regional:
            playing = avoid_same_region_openers(playing, regions)
        games = _stage(stage, playing)
        if len(event.stages) > 1:
            games = _labelled(games, stage.name)
        result: StageResult = yield from games
        last = index == len(event.stages) - 1
        if last:
            return StageResult(order=result.order + eliminated)
        advancing = result.advancing or result.order[: stage.advance]
        eliminated = [t for t in result.order if t not in advancing] + eliminated
        current = direct + advancing
    return StageResult(order=current + eliminated)


def _labelled(stage: Stage, prefix: str) -> Stage:
    """Prefix every pairing label with the stage name ("Playoffs: Upper")."""
    try:
        request = next(stage)
        while True:
            outcomes: list[Outcome] = yield [
                replace(pairing, label=f"{prefix}: {pairing.label}") for pairing in request
            ]
            request = stage.send(outcomes)
    except StopIteration as stop:
        result: StageResult = stop.value
        return result


def avoid_same_region_openers(teams: Sequence[str], regions: Mapping[str, Region]) -> list[str]:
    """Reorder the bottom half so first-round pairs (1 v N, 2 v N-1, ...) cross regions
    where possible. The top half keeps its seeding."""
    teams = list(teams)
    half = len(teams) // 2
    top, bottom = teams[:half], teams[half:]
    opponents = list(reversed(bottom))  # opponents[i] plays top[i]
    for i in range(len(top)):
        if regions[top[i]] != regions[opponents[i]]:
            continue
        for j in range(len(opponents)):
            if (
                j != i
                and regions[top[i]] != regions[opponents[j]]
                and regions[top[j]] != regions[opponents[i]]
            ):
                opponents[i], opponents[j] = opponents[j], opponents[i]
                break
    return top + list(reversed(opponents))


# ------------------------------------------------------------------ seeding & qualification


def regional_seeding(
    teams: Sequence[str],
    circuit: SeasonCircuit,
    reputation: Mapping[str, int],
    *,
    use_previous: bool,
) -> list[str]:
    points = circuit.previous_points if use_previous else circuit.points
    return sorted(teams, key=lambda t: (-points.get(t, 0), -reputation.get(t, 0), t))


def qualify(
    event: EventDef,
    circuit: SeasonCircuit,
    teams_by_region: Mapping[Region, Sequence[str]],
    reputation: Mapping[str, int],
) -> list[str]:
    """Qualified teams for an international event, in seeding order.

    Teams are grouped by qualification tier (all regional champions first, then
    runners-up, ...). Within a tier, higher Circuit Points seed first.
    """
    tiers: list[list[str]] = []
    for region in Region:
        taken: list[str] = []
        region_tiers: list[str] = []
        for rule in event.qualification:
            for place in rule.places:
                team = _qualifier(
                    rule.source, place, region, circuit, teams_by_region, taken, reputation
                )
                taken.append(team)
                region_tiers.append(team)
        for index, team in enumerate(region_tiers):
            while len(tiers) <= index:
                tiers.append([])
            tiers[index].append(team)
    seeded: list[str] = []
    for tier in tiers:
        seeded += sorted(tier, key=lambda t: (-circuit.points.get(t, 0), -reputation.get(t, 0), t))
    return seeded


def _qualifier(  # noqa: PLR0917 - internal helper, all arguments needed
    source: str,
    place: int,
    region: Region,
    circuit: SeasonCircuit,
    teams_by_region: Mapping[Region, Sequence[str]],
    taken: Sequence[str],
    reputation: Mapping[str, int],
) -> str:
    if source == CIRCUIT_POINTS_SOURCE:
        remaining = [t for t in teams_by_region[region] if t not in taken]

        def key(team: str) -> tuple[int, int, int, int, str]:
            shot_two = circuit.place("tr_shot_2", region.value, team) or 99
            shot_one = circuit.place("tr_shot_1", region.value, team) or 99
            return (
                -circuit.points.get(team, 0),
                shot_two,
                shot_one,
                -reputation.get(team, 0),
                team,
            )

        return sorted(remaining, key=key)[place - 1]
    order = circuit.placements[source][region.value]
    remaining = [t for t in order if t not in taken]
    return order[place - 1] if order[place - 1] not in taken else remaining[0]


# ------------------------------------------------------------------ rewards


@dataclass(frozen=True, slots=True)
class Rewards:
    points: dict[str, int]
    prize: dict[str, int]
    reputation: dict[str, int]


def rewards(event: EventDef, order: Sequence[str], circuit: Circuit) -> Rewards:
    """Circuit Points, prize money, and reputation change for one finished group/event."""
    points: dict[str, int] = {}
    prize: dict[str, int] = {}
    change: dict[str, int] = {}
    rules = circuit.reputation
    for index, team in enumerate(order):
        place = index + 1
        points[team] = event.circuit_points.get(place, 0) + (
            0 if event.regional else event.attended_points
        )
        if index < len(event.prize_split):
            prize[team] = event.prize_pool * event.prize_split[index] // 100
        if event.regional:
            if index < len(rules.regional_by_place):
                change[team] = rules.regional_by_place[index]
            elif place > len(order) - rules.regional_bottom_places:
                change[team] = rules.regional_bottom_change
        else:
            bonus = (
                rules.international_by_place[index]
                if index < len(rules.international_by_place)
                else 0
            )
            change[team] = bonus or rules.international_attended
    return Rewards(points, prize, change)
