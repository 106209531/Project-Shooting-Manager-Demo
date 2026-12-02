from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tacsim.ai.match_ai import AiController, choose_lineup
from tacsim.models.catalog import BuyStrategy, Side
from tacsim.sim.controller import RoundView
from tacsim.sim.events import Kill, MatchEnded, RoundEnded, RoundStarted
from tacsim.sim.match import MatchResult, _match_over
from tacsim.ui.commentary import render_events, render_scoreboard
from tests.conftest import World
from tests.sim_helpers import run_match


def check_valid(result: MatchResult, world: World) -> None:
    config = world.content.config
    high, low = max(result.home_score, result.away_score), min(result.home_score, result.away_score)
    assert high >= 13
    if result.overtime_rounds == 0:
        assert high == 13 and low <= 11
    else:
        assert high - low == 2 and low >= 12
    assert len(result.rounds) == result.home_score + result.away_score
    kills = [event for event in result.events if isinstance(event, Kill)]
    for kill in kills:
        assert config.clamp_min <= kill.win_probability <= config.clamp_max
    starts = [event for event in result.events if isinstance(event, RoundStarted)]
    ends = [event for event in result.events if isinstance(event, RoundEnded)]
    assert len(starts) == len(ends) == len(result.rounds)
    assert isinstance(result.events[-1], MatchEnded)
    per_round: dict[int, int] = {}
    current = 0
    for event in result.events:
        if isinstance(event, RoundStarted):
            current = event.number
        elif isinstance(event, Kill):
            per_round[current] = per_round.get(current, 0) + 1
    assert all(count <= 9 for count in per_round.values())


@pytest.mark.parametrize(
    ("home", "away", "expected"),
    [
        (13, 11, True),
        (13, 12, False),
        (12, 12, False),
        (14, 12, True),
        (15, 14, False),
        (13, 0, True),
    ],
)
def test_match_end_rule(home: int, away: int, expected: bool) -> None:
    assert _match_over(home, away, 13, 2) is expected


def test_full_match_is_valid(world: World) -> None:
    result = run_match(world.content, world.teams["t_0001"], world.teams["t_0013"])
    check_valid(result, world)


def test_sides_swap_at_half(world: World) -> None:
    result = run_match(world.content, world.teams["t_0001"], world.teams["t_0013"])
    attackers = {summary.number: summary.attack_team for summary in result.rounds}
    assert attackers[1] == result.home_team
    assert attackers[13] == result.away_team


def test_pistol_rounds_use_pistol_buys(world: World) -> None:
    result = run_match(world.content, world.teams["t_0001"], world.teams["t_0013"])
    starts = {event.number: event for event in result.events if isinstance(event, RoundStarted)}
    for number in (1, 13):
        assert starts[number].attack_strategy is BuyStrategy.PISTOL
        assert starts[number].defense_strategy is BuyStrategy.PISTOL


def test_same_seed_same_match(world: World) -> None:
    first = run_match(world.content, world.teams["t_0002"], world.teams["t_0025"], seed=9)
    second = run_match(world.content, world.teams["t_0002"], world.teams["t_0025"], seed=9)
    assert first.events == second.events


def test_different_seed_different_match(world: World) -> None:
    first = run_match(world.content, world.teams["t_0002"], world.teams["t_0025"], seed=1)
    second = run_match(world.content, world.teams["t_0002"], world.teams["t_0025"], seed=2)
    assert first.events != second.events


@settings(max_examples=25)
@given(
    seed=st.integers(min_value=0, max_value=2**32),
    home=st.integers(min_value=1, max_value=48),
    away=st.integers(min_value=1, max_value=48),
    map_index=st.integers(min_value=0, max_value=6),
)
def test_any_match_terminates_validly(
    world: World, seed: int, home: int, away: int, map_index: int
) -> None:
    if home == away:
        away = home % 48 + 1
    maps = sorted(world.content.maps)
    result = run_match(
        world.content,
        world.teams[f"t_{home:04d}"],
        world.teams[f"t_{away:04d}"],
        map_id=maps[map_index],
        seed=seed,
    )
    check_valid(result, world)


def test_lineup_has_five_distinct_agents(world: World) -> None:
    content = world.content
    for team in world.teams.values():
        lineup = choose_lineup(team, content.agents, content.maps["m_cinderfall"])
        assert len(lineup.agents) == 5
        assert len(set(lineup.agents.values())) == 5


def test_ai_buy_policy(world: World) -> None:
    team = world.teams["t_0001"]
    controller = AiController(team, world.content.config)

    def view(**overrides: object) -> RoundView:
        values: dict[str, object] = {
            "round_number": 5,
            "half_round_index": 4,
            "side": Side.ATTACK,
            "own_score": 2,
            "enemy_score": 2,
            "own_average_scrip": 3000,
            "is_overtime": False,
            "is_last_round_of_half": False,
            "rounds_to_win": 13,
        }
        values.update(overrides)
        return RoundView(**values)  # type: ignore[arg-type]

    assert controller.buy_strategy(view(half_round_index=0)) is BuyStrategy.PISTOL
    assert controller.buy_strategy(view(own_average_scrip=4500)) is BuyStrategy.FULL
    assert controller.buy_strategy(view(own_average_scrip=1500)) is BuyStrategy.ECO
    assert controller.buy_strategy(view(own_average_scrip=2500)) is BuyStrategy.HALF
    assert controller.buy_strategy(view(enemy_score=12)) is BuyStrategy.FORCE
    assert controller.buy_strategy(view(is_overtime=True)) is BuyStrategy.FULL


def test_commentary_renders(world: World) -> None:
    result = run_match(world.content, world.teams["t_0001"], world.teams["t_0013"])
    lines = render_events(result.events, {}, show_breakdown=True)
    assert lines[0] == "=== Half 1 ==="
    assert lines[-1].startswith("Final:")
    assert len(render_scoreboard(result, {})) == 13
