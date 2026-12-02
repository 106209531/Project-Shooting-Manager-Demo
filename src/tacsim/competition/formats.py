"""Tournament stage formats (docs/competition.md section 3).

Each format is a generator. It yields one *round* at a time, a list of pairings that
can be played in any order (or in parallel), and receives the list of outcomes in the
same order. When the stage ends it returns a :class:`StageResult`.

Because a format only depends on its inputs and the outcomes it receives, a stage can
be paused between rounds (weekly turns) and rebuilt from saved outcomes.
"""

from __future__ import annotations

from collections.abc import Callable, Generator, Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Pairing:
    a: str  # higher seed (picks first in the veto)
    b: str
    best_of: int
    label: str  # e.g. "UB R1", "Group A", "Grand final"


@dataclass(frozen=True, slots=True)
class Outcome:
    winner: str
    loser: str
    winner_maps: int
    loser_maps: int
    round_diff: int  # rounds won minus rounds lost, from the winner's side


@dataclass(slots=True)
class StageResult:
    """``order`` lists every team, best first. ``advancing`` is the first N of it."""

    order: list[str]
    advancing: list[str] = field(default_factory=list[str])


type Stage = Generator[list[Pairing], list[Outcome], StageResult]


def _pair_seeded(teams: Sequence[str]) -> tuple[list[tuple[str, str]], str | None]:
    """Top vs bottom. With an odd count the top seed gets a bye."""
    teams = list(teams)
    bye = None
    if len(teams) % 2:
        bye = teams.pop(0)
    half = len(teams) // 2
    return [(teams[i], teams[-1 - i]) for i in range(half)], bye


# ------------------------------------------------------------------ double elimination


def double_elimination(
    teams: Sequence[str],
    *,
    best_of: int,
    finals_best_of: int,
    byes: int = 0,
) -> Stage:
    """Seeded double elimination. The top ``byes`` seeds skip upper round 1.

    Each upper round's losers drop to the lower bracket. The lower bracket first plays
    "minor" rounds among itself until it matches the number of drop-downs, then a
    "major" round against them. Upper final, lower final, and grand final use
    ``finals_best_of``. There is no bracket reset.
    """
    seed_order = list(teams)

    def by_seed(items: list[str]) -> list[str]:
        return sorted(items, key=seed_order.index)

    upper = list(seed_order)
    lower: list[str] = []
    eliminated: list[list[str]] = []

    def lower_round(pairs: list[tuple[str, str]], final: bool) -> Stage:
        ordered = [tuple(by_seed([a, b])) for a, b in pairs]
        outcomes = yield [
            Pairing(a, b, finals_best_of if final else best_of, "LB final" if final else "Lower")
            for a, b in ordered
        ]
        eliminated.append(by_seed([o.loser for o in outcomes]))
        return StageResult(order=[o.winner for o in outcomes])

    first = True
    while len(upper) > 1:
        playing = upper[byes:] if first else upper
        resting = upper[:byes] if first else []
        first = False
        pairs, bye = _pair_seeded(playing)
        is_final = len(upper) == 2
        outcomes = yield [
            Pairing(
                a, b, finals_best_of if is_final else best_of, "UB final" if is_final else "Upper"
            )
            for a, b in pairs
        ]
        upper = by_seed(resting + ([bye] if bye else []) + [o.winner for o in outcomes])
        dropped = by_seed([o.loser for o in outcomes])
        if not lower:
            lower = dropped
            continue
        while len(lower) > len(dropped):
            minor, extra = _pair_seeded(lower)
            result = yield from lower_round(minor, final=False)
            lower = by_seed(result.order + ([extra] if extra else []))
        final = len(upper) == 1 and len(lower) == 1 and len(dropped) == 1
        major = list(zip(lower, reversed(dropped), strict=False))
        result = yield from lower_round(major, final=final)
        lower = by_seed(result.order)

    while len(lower) > 1:
        minor, extra = _pair_seeded(lower)
        result = yield from lower_round(minor, final=len(lower) == 2)
        lower = by_seed(result.order + ([extra] if extra else []))

    outcomes = yield [Pairing(upper[0], lower[0], finals_best_of, "Grand final")]
    order = [outcomes[0].winner, outcomes[0].loser]
    order += [team for rnd in reversed(eliminated) for team in rnd]
    return StageResult(order=order)


# ------------------------------------------------------------------ round robin groups


def snake_groups(teams: Sequence[str], groups: int) -> list[list[str]]:
    result: list[list[str]] = [[] for _ in range(groups)]
    for index, team in enumerate(teams):
        row, col = divmod(index, groups)
        result[col if row % 2 == 0 else groups - 1 - col].append(team)
    return result


@dataclass(slots=True)
class _Record:
    wins: int = 0
    map_diff: int = 0
    round_diff: int = 0


def _standings(group: Sequence[str], records: dict[str, _Record]) -> list[str]:
    return sorted(
        group,
        key=lambda t: (
            -records[t].wins,
            -records[t].map_diff,
            -records[t].round_diff,
            list(group).index(t),
        ),
    )


def _record(records: dict[str, _Record], outcome: Outcome) -> None:
    maps = outcome.winner_maps - outcome.loser_maps
    records[outcome.winner].wins += 1
    records[outcome.winner].map_diff += maps
    records[outcome.winner].round_diff += outcome.round_diff
    records[outcome.loser].map_diff -= maps
    records[outcome.loser].round_diff -= outcome.round_diff


def round_robin_groups(teams: Sequence[str], *, groups: int, best_of: int, advance: int) -> Stage:
    """Single round robin inside snake-seeded groups (circle method, one round per yield).

    ``advancing`` interleaves group places: A1, B1, A2, B2, ...
    """
    group_lists = snake_groups(teams, groups)
    records = {team: _Record() for team in teams}
    schedules: list[list[list[tuple[str, str]]]] = []
    for group in group_lists:
        order = list(group) + ([""] if len(group) % 2 else [])
        rounds: list[list[tuple[str, str]]] = []
        for _ in range(len(order) - 1):
            pairs = [(order[i], order[-1 - i]) for i in range(len(order) // 2)]
            rounds.append([(a, b) for a, b in pairs if a and b])
            order = [order[0], order[-1], *order[1:-1]]
        schedules.append(rounds)
    for index in range(max(len(s) for s in schedules)):
        pairings: list[Pairing] = []
        for g, rounds in enumerate(schedules):
            if index < len(rounds):
                for a, b in rounds[index]:
                    first, second = (
                        (a, b) if list(teams).index(a) < list(teams).index(b) else (b, a)
                    )
                    pairings.append(Pairing(first, second, best_of, f"Group {chr(65 + g)}"))
        outcomes = yield pairings
        for outcome in outcomes:
            _record(records, outcome)
    tables = [_standings(group, records) for group in group_lists]
    per_group = advance // groups
    advancing = [table[place] for place in range(per_group) for table in tables]
    rest = [
        table[place]
        for place in range(per_group, max(map(len, tables)))
        for table in tables
        if place < len(table)
    ]
    return StageResult(order=advancing + rest, advancing=advancing)


# ------------------------------------------------------------------ swiss


def swiss(teams: Sequence[str], *, best_of: int, wins: int = 2, losses: int = 2) -> Stage:
    """Teams with equal records meet (avoiding rematches where possible).

    Advance at ``wins``, out at ``losses``. Order: by record, then seed.
    """
    seeds = list(teams)
    won = dict.fromkeys(seeds, 0)
    lost = dict.fromkeys(seeds, 0)
    met: set[tuple[str, str]] = set()
    finished: list[tuple[int, int, str]] = []
    while True:
        alive = [t for t in seeds if won[t] < wins and lost[t] < losses]
        if not alive:
            break
        pairings: list[Pairing] = []
        buckets: dict[tuple[int, int], list[str]] = {}
        for team in alive:
            buckets.setdefault((won[team], lost[team]), []).append(team)
        for record in sorted(buckets, key=lambda r: (-r[0], r[1])):
            pool = buckets[record]
            while len(pool) >= 2:
                a = pool.pop(0)
                partner = next(
                    (b for b in reversed(pool) if (a, b) not in met and (b, a) not in met),
                    pool[-1],
                )
                pool.remove(partner)
                met.add((a, partner))
                pairings.append(Pairing(a, partner, best_of, f"Swiss {record[0]}-{record[1]}"))
        outcomes = yield pairings
        for outcome in outcomes:
            won[outcome.winner] += 1
            lost[outcome.loser] += 1
            for team in (outcome.winner, outcome.loser):
                if won[team] == wins or lost[team] == losses:
                    finished.append((won[team], lost[team], team))
    order = [
        team for _, _, team in sorted(finished, key=lambda r: (-r[0], r[1], seeds.index(r[2])))
    ]
    advancing = [team for team in order if won[team] >= wins]
    return StageResult(order=order, advancing=advancing)


# ------------------------------------------------------------------ GSL groups


def gsl_groups(groups: Sequence[Sequence[str]], *, best_of: int) -> Stage:
    """Four-team double-elimination groups. Top two of each group advance.

    ``advancing`` lists winners first, then runners-up: A1, B1, ..., A2, B2, ...
    """
    opening: list[Pairing] = []
    for g, group in enumerate(groups):
        opening += [
            Pairing(group[0], group[3], best_of, f"Group {chr(65 + g)}"),
            Pairing(group[1], group[2], best_of, f"Group {chr(65 + g)}"),
        ]
    first = yield opening
    second_round: list[Pairing] = []
    for g in range(len(groups)):
        m1, m2 = first[2 * g], first[2 * g + 1]
        second_round += [
            Pairing(m1.winner, m2.winner, best_of, f"Group {chr(65 + g)} winners"),
            Pairing(m1.loser, m2.loser, best_of, f"Group {chr(65 + g)} elimination"),
        ]
    second = yield second_round
    deciders = [
        Pairing(
            second[2 * g].loser, second[2 * g + 1].winner, best_of, f"Group {chr(65 + g)} decider"
        )
        for g in range(len(groups))
    ]
    third = yield deciders
    winners = [second[2 * g].winner for g in range(len(groups))]
    runners = [third[g].winner for g in range(len(groups))]
    thirds = [third[g].loser for g in range(len(groups))]
    fourths = [second[2 * g + 1].loser for g in range(len(groups))]
    advancing = winners + runners
    return StageResult(order=advancing + thirds + fourths, advancing=advancing)


def drain(stage: Stage, play: Callable[[list[Pairing]], list[Outcome]]) -> StageResult:
    """Run a stage to completion with ``play(list[Pairing]) -> list[Outcome]``."""
    try:
        request = next(stage)
        while True:
            request = stage.send(play(request))
    except StopIteration as stop:
        return stop.value
