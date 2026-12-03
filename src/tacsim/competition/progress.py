"""Where a team stands in an event: its matches so far, whether it is still in, and how
its run ended. Pure functions over the pairings and outcomes a bracket has produced."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from tacsim.competition.events import ExitRecord, run_event
from tacsim.competition.formats import Outcome, Pairing
from tacsim.models.catalog import Region
from tacsim.models.circuit import EventDef


@dataclass(frozen=True, slots=True)
class SeriesLine:
    """One played (or upcoming) series of an event, for display."""

    label: str
    a: str
    b: str
    winner: str | None = None  # None while not played
    winner_maps: int = 0
    loser_maps: int = 0

    @property
    def played(self) -> bool:
        return self.winner is not None


def series_lines(
    rounds: Sequence[Sequence[Pairing]],
    history: Sequence[Sequence[Outcome]],
    pending: Sequence[Pairing] | None,
) -> list[SeriesLine]:
    """Played series in order, then the pending round (not yet played)."""
    lines: list[SeriesLine] = []
    for pairings, outcomes in zip(rounds, history, strict=False):
        for pairing, outcome in zip(pairings, outcomes, strict=True):
            lines.append(
                SeriesLine(
                    pairing.label,
                    pairing.a,
                    pairing.b,
                    outcome.winner,
                    outcome.winner_maps,
                    outcome.loser_maps,
                )
            )
    lines += [SeriesLine(p.label, p.a, p.b) for p in pending or ()]
    return lines


def last_series(
    rounds: Sequence[Sequence[Pairing]], history: Sequence[Sequence[Outcome]], team: str
) -> ExitRecord | None:
    for pairings, outcomes in reversed(list(zip(rounds, history, strict=False))):
        for pairing, outcome in zip(pairings, outcomes, strict=True):
            if team in (outcome.winner, outcome.loser):
                won = outcome.winner == team
                return ExitRecord(
                    pairing.label,
                    won,
                    outcome.loser if won else outcome.winner,
                    outcome.winner_maps,
                    outcome.loser_maps,
                )
    return None


def still_in(
    event: EventDef,
    seeded: Sequence[str],
    regions: Mapping[str, Region],
    history: Sequence[Sequence[Outcome]],
    team: str,
) -> bool:
    """True while ``team`` can still play another series in this event.

    Replays the event, then projects the rest with ``team`` losing every series it plays
    (others: higher seed wins). A team that is still in always appears again.
    """
    if team not in seeded:
        return False
    stage = run_event(event, seeded, regions)
    try:
        request = next(stage)
        for outcomes in history:
            request = stage.send(list(outcomes))
        while True:
            if any(team in (p.a, p.b) for p in request):
                return True
            request = stage.send([_projected(p, seeded) for p in request])
    except StopIteration:
        return False


def _projected(pairing: Pairing, seeded: Sequence[str]) -> Outcome:
    a_first = seeded.index(pairing.a) < seeded.index(pairing.b)
    winner, loser = (pairing.a, pairing.b) if a_first else (pairing.b, pairing.a)
    return Outcome(winner, loser, pairing.best_of // 2 + 1, 0, 0)


@dataclass(slots=True)
class StandingRow:
    """A team's record inside one pool (a group, or a whole bracket stage)."""

    pool: str
    team: str
    wins: int = 0
    losses: int = 0
    map_diff: int = 0


def stage_of(label: str) -> str:
    """The stage part of a pairing label ("Playoffs: Upper" -> "Playoffs")."""
    return label.split(": ", 1)[0] if ": " in label else ""


def pool_of(label: str) -> str:
    """Where a series counts for standings: its group ("Group stage: Group A") or, for
    brackets and Swiss, the stage name."""
    stage, _, rest = label.rpartition(": ")
    if rest.startswith("Group "):
        group = " ".join(rest.split(" ")[:2])
        return f"{stage}: {group}" if stage else group
    return stage


def standings(lines: Sequence[SeriesLine]) -> list[StandingRow]:
    """Win-loss tables per pool, in the order pools first appear; best record first."""
    pools: dict[str, dict[str, StandingRow]] = {}
    for line in lines:
        pool = pools.setdefault(pool_of(line.label), {})
        for team in (line.a, line.b):
            pool.setdefault(team, StandingRow(pool_of(line.label), team))
        winner = line.winner
        if winner is None:
            continue
        loser = line.b if winner == line.a else line.a
        diff = line.winner_maps - line.loser_maps
        pool[winner].wins += 1
        pool[winner].map_diff += diff
        pool[loser].losses += 1
        pool[loser].map_diff -= diff
    rows: list[StandingRow] = []
    for pool in pools.values():
        rows += sorted(pool.values(), key=lambda r: (-r.wins, r.losses, -r.map_diff, r.team))
    return rows
