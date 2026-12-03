from __future__ import annotations

from collections.abc import Callable

import pytest

from tacsim.competition.formats import (
    Outcome,
    Pairing,
    Stage,
    double_elimination,
    drain,
    gsl_groups,
    round_robin_groups,
    snake_groups,
    swiss,
)
from tacsim.competition.progress import SeriesLine, pool_of, stage_of, standings


def seed_wins(pairs: list[Pairing]) -> list[Outcome]:
    """The team with the smaller name (higher seed) always wins 2-0."""
    return [Outcome(min(p.a, p.b), max(p.a, p.b), p.best_of // 2 + 1, 0, 10) for p in pairs]


def underdog_wins(pairs: list[Pairing]) -> list[Outcome]:
    return [Outcome(max(p.a, p.b), min(p.a, p.b), p.best_of // 2 + 1, 1, 3) for p in pairs]


def rounds(stage: Stage, play: Callable[[list[Pairing]], list[Outcome]]) -> list[list[Pairing]]:
    seen: list[list[Pairing]] = []
    try:
        request = next(stage)
        while True:
            seen.append(request)
            request = stage.send(play(request))
    except StopIteration:
        return seen


def teams(count: int) -> list[str]:
    return [f"t{index:02d}" for index in range(1, count + 1)]


@pytest.mark.parametrize(("count", "byes"), [(8, 0), (12, 4)])
def test_double_elimination_ranks_by_seed_when_favorites_win(count: int, byes: int) -> None:
    result = drain(
        double_elimination(teams(count), best_of=3, finals_best_of=5, byes=byes), seed_wins
    )
    assert result.order == teams(count)


def test_double_elimination_finals_are_best_of_five() -> None:
    played = rounds(double_elimination(teams(8), best_of=3, finals_best_of=5), seed_wins)
    labels = {pairing.label: pairing.best_of for round_ in played for pairing in round_}
    assert labels == {"Upper": 3, "Lower": 3, "UB final": 5, "LB final": 5, "Grand final": 5}
    assert sum(len(round_) for round_ in played) == 14  # 2n - 2 series without a reset


def test_double_elimination_with_upsets_still_ranks_everyone_once() -> None:
    result = drain(
        double_elimination(teams(12), best_of=3, finals_best_of=5, byes=4), underdog_wins
    )
    assert sorted(result.order) == teams(12)


def test_twelve_team_bracket_gives_top_four_a_bye() -> None:
    first = rounds(double_elimination(teams(12), best_of=3, finals_best_of=5, byes=4), seed_wins)[0]
    playing = {team for pairing in first for team in (pairing.a, pairing.b)}
    assert playing == set(teams(12)[4:])


def test_round_robin_groups() -> None:
    played = rounds(round_robin_groups(teams(12), groups=2, best_of=3, advance=8), seed_wins)
    assert len(played) == 5  # 6 teams per group: 5 rounds
    assert sum(len(round_) for round_ in played) == 30
    result = drain(round_robin_groups(teams(12), groups=2, best_of=3, advance=8), seed_wins)
    group_a, group_b = snake_groups(teams(12), 2)
    assert result.advancing[:2] == [group_a[0], group_b[0]]  # A1, B1 first
    assert len(result.advancing) == 8
    assert sorted(result.order) == teams(12)


def test_swiss_two_wins_advance() -> None:
    result = drain(swiss(teams(8), best_of=3), seed_wins)
    assert len(result.advancing) == 4
    assert sorted(result.order) == teams(8)
    pairs = [
        frozenset((p.a, p.b))
        for round_ in rounds(swiss(teams(8), best_of=3), seed_wins)
        for p in round_
    ]
    assert len(pairs) == len(set(pairs))  # no rematches


def test_gsl_groups() -> None:
    groups = snake_groups(teams(16), 4)
    result = drain(gsl_groups(groups, best_of=3), seed_wins)
    assert result.advancing[:4] == [group[0] for group in groups]
    assert result.advancing[4:] == [group[1] for group in groups]
    assert sorted(result.order) == teams(16)


def test_snake_groups() -> None:
    assert snake_groups(teams(8), 2) == [["t01", "t04", "t05", "t08"], ["t02", "t03", "t06", "t07"]]


def test_pools_and_standings() -> None:
    assert pool_of("Group stage: Group A") == "Group stage: Group A"
    assert pool_of("Group stage: Group B winners") == "Group stage: Group B"
    assert pool_of("Playoffs: LB final") == "Playoffs"
    assert pool_of("Upper") == ""
    assert stage_of("Swiss stage: Swiss 1-0") == "Swiss stage"
    lines = [
        SeriesLine("Group A", "x", "y", "x", 2, 0),
        SeriesLine("Group A", "y", "z", "z", 2, 1),
        SeriesLine("Group A", "x", "z"),
    ]
    rows = standings(lines)
    assert [(r.team, r.wins, r.losses, r.map_diff) for r in rows] == [
        ("x", 1, 0, 2),
        ("z", 1, 0, 1),
        ("y", 0, 2, -3),
    ]
